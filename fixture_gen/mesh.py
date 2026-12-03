"""Triangle mesh extraction and deterministic binary STL I/O.

The STL is written by this module (not by OCC's StlAPI) so the output is
byte-for-byte deterministic and so the exact triangles that are written are
the ones the manifold check inspects.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

# Linear and angular tessellation tolerances (mm, radians).
LINEAR_TOLERANCE = 0.01
ANGULAR_TOLERANCE = 0.1

# Vertices closer than this grid are merged (mm). Coordinates are snapped to
# it before being stored, so merged vertices are bit-identical in the STL.
_VERTEX_DECIMALS = 4

_HEADER = b"fixture_gen binary STL".ljust(80, b" ")


@dataclass
class Mesh:
    vertices: list[tuple[float, float, float]]
    triangles: list[tuple[int, int, int]]

    def signed_volume(self) -> float:
        v = self.vertices
        total = 0.0
        for a, b, c in self.triangles:
            ax, ay, az = v[a]
            bx, by, bz = v[b]
            cx, cy, cz = v[c]
            total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return total / 6.0


def mesh_from_shape(shape: cq.Shape) -> Mesh:
    raw_vertices, raw_triangles = shape.tessellate(LINEAR_TOLERANCE, ANGULAR_TOLERANCE)
    index: dict[tuple[float, float, float], int] = {}
    vertices: list[tuple[float, float, float]] = []
    remap: list[int] = []
    for vec in raw_vertices:
        key = (_snap(vec.x), _snap(vec.y), _snap(vec.z))
        idx = index.get(key)
        if idx is None:
            idx = len(vertices)
            index[key] = idx
            vertices.append(key)
        remap.append(idx)

    triangles = []
    for a, b, c in raw_triangles:
        tri = (remap[a], remap[b], remap[c])
        if len(set(tri)) == 3:  # drop triangles collapsed by snapping
            triangles.append(tri)
    return Mesh(vertices, triangles)


def _snap(x: float) -> float:
    # float32 round-trip so the in-memory mesh equals what the STL stores.
    v = round(x, _VERTEX_DECIMALS) + 0.0  # +0.0 turns -0.0 into 0.0
    return struct.unpack("<f", struct.pack("<f", v))[0]


def write_stl(mesh: Mesh, path: Path) -> None:
    v = mesh.vertices
    with open(path, "wb") as fh:
        fh.write(_HEADER)
        fh.write(struct.pack("<I", len(mesh.triangles)))
        for a, b, c in mesh.triangles:
            n = _normal(v[a], v[b], v[c])
            fh.write(struct.pack("<12fH", *n, *v[a], *v[b], *v[c], 0))


def read_stl(path: Path) -> Mesh:
    """Read a binary STL and merge identical vertices."""
    data = Path(path).read_bytes()
    (count,) = struct.unpack_from("<I", data, 80)
    index: dict[tuple[float, float, float], int] = {}
    vertices: list[tuple[float, float, float]] = []
    triangles = []
    for i in range(count):
        vals = struct.unpack_from("<12f", data, 84 + i * 50)
        tri = []
        for k in range(3):
            key = tuple(vals[3 + 3 * k: 6 + 3 * k])
            idx = index.setdefault(key, len(vertices))
            if idx == len(vertices):
                vertices.append(key)
            tri.append(idx)
        triangles.append(tuple(tri))
    return Mesh(vertices, triangles)


def _normal(a, b, c) -> tuple[float, float, float]:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = (nx * nx + ny * ny + nz * nz) ** 0.5
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)
