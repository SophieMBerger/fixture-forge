"""Geometry measurement helpers for custom fixture checks().

Checks must measure the built shape, not echo parameters. These helpers cover
the common cases: openings (holes, slots, pockets) in a horizontal cross
section, and the thinnest material between openings and the outer edge.

All results are in mm, in the part's own coordinates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cadquery as cq


@dataclass(frozen=True)
class Opening:
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    circular: bool
    diameter: float | None  # only for circular openings

    @property
    def width_x(self) -> float:
        return round(self.xmax - self.xmin, 4)

    @property
    def width_y(self) -> float:
        return round(self.ymax - self.ymin, 4)

    @property
    def center(self) -> tuple[float, float]:
        return ((self.xmin + self.xmax) / 2, (self.ymin + self.ymax) / 2)


@dataclass(frozen=True)
class Section:
    outline: tuple[float, float, float, float]  # xmin, xmax, ymin, ymax of the outer boundary
    openings: list[Opening]
    area: float


def bbox(shape: cq.Shape) -> tuple[float, float, float]:
    bb = shape.BoundingBox()
    return (round(bb.xlen, 3), round(bb.ylen, 3), round(bb.zlen, 3))


def section(shape: cq.Shape, z: float) -> list[Section]:
    """Horizontal cross section at height z: one Section per separate region."""
    faces = cq.Workplane("XY").add(shape).section(z).faces().vals()
    out = []
    for face in faces:
        ob = face.outerWire().BoundingBox()
        openings = []
        for wire in face.innerWires():
            wb = wire.BoundingBox()
            edges = wire.Edges()
            circular = all(e.geomType() == "CIRCLE" for e in edges)
            diameter = round(2 * edges[0].radius(), 4) if circular else None
            openings.append(Opening(round(wb.xmin, 4), round(wb.xmax, 4), round(wb.ymin, 4),
                                    round(wb.ymax, 4), circular, diameter))
        openings.sort(key=lambda o: (round(o.center[1], 3), round(o.center[0], 3)))
        out.append(Section((ob.xmin, ob.xmax, ob.ymin, ob.ymax), openings, face.Area()))
    out.sort(key=lambda s: (s.outline[0], s.outline[2]))
    return out


def openings_at(shape: cq.Shape, z: float) -> list[Opening]:
    """All openings in the cross section at height z."""
    return [o for s in section(shape, z) for o in s.openings]


def thinnest_wall(sec: Section) -> float:
    """Thinnest material in a cross section: between neighbouring openings and
    between each opening and the outer boundary. Circular openings use true
    centre distances; others use their bounding rectangles."""
    xmin, xmax, ymin, ymax = sec.outline
    cands = []
    for o in sec.openings:
        cands += [o.xmin - xmin, xmax - o.xmax, o.ymin - ymin, ymax - o.ymax]
    ops = sec.openings
    for i, a in enumerate(ops):
        for b in ops[i + 1:]:
            if a.circular and b.circular:
                (ax, ay), (bx, by) = a.center, b.center
                cands.append(math.hypot(ax - bx, ay - by) - (a.diameter + b.diameter) / 2)
            else:
                dx = max(b.xmin - a.xmax, a.xmin - b.xmax)
                dy = max(b.ymin - a.ymax, a.ymin - b.ymax)
                if dx >= 0 and dy >= 0:
                    cands.append(math.hypot(dx, dy))
                else:
                    cands.append(max(dx, dy))
    if not cands:
        return round(min(xmax - xmin, ymax - ymin), 3)
    return round(min(cands), 3)


def approx(actual: float, expected: float, tol: float = 0.01) -> bool:
    return abs(actual - expected) <= tol
