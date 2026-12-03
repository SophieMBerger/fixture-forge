"""Validation checks for a built rack.

Every check measures the built geometry (B-rep or the exported mesh). None of
them simply echoes the input parameters back.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

import cadquery as cq

from .mesh import Mesh
from .params import MIN_BASE_THICKNESS, MIN_WALL_THICKNESS
from .rack import RackModel

_TOL = 0.01  # mm, geometric comparison tolerance


@dataclass
class Check:
    name: str
    passed: bool
    detail: str
    warning: bool = False  # warnings never fail the build

    @property
    def status(self) -> str:
        if self.warning:
            return "WARNING"
        return "PASS" if self.passed else "FAIL"


@dataclass
class ValidationReport:
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks if not c.warning)

    @property
    def failed(self) -> list[Check]:
        return [c for c in self.checks if not c.passed and not c.warning]

    @property
    def warnings(self) -> list[Check]:
        return [c for c in self.checks if c.warning]


# --- individual checks -----------------------------------------------------

def check_single_solid(shape: cq.Shape) -> Check:
    n = len(shape.Solids())
    return Check("Model is a single solid", n == 1, f"{n} solid(s) found")


def check_brep_valid(shape: cq.Shape) -> Check:
    ok = shape.isValid()
    detail = "OpenCascade BRepCheck: no self-intersections or invalid faces" if ok else \
        "OpenCascade BRepCheck reported invalid geometry (self-intersection or bad topology)"
    return Check("Model has no self-intersections", ok, detail)


def check_manifold(mesh: Mesh, expected_volume: float | None = None) -> Check:
    """Watertight and consistently oriented: every edge is used exactly twice,
    once in each direction, and the enclosed volume is positive."""
    if not mesh.triangles:
        return Check("Model is manifold (watertight)", False, "mesh has no triangles")
    directed = Counter()
    for a, b, c in mesh.triangles:
        for e in ((a, b), (b, c), (c, a)):
            directed[e] += 1
    problems = []
    open_edges = sum(1 for (a, b) in directed if (b, a) not in directed)
    over_used = sum(1 for n in directed.values() if n > 1)
    if open_edges:
        problems.append(f"{open_edges} open edge(s)")
    if over_used:
        problems.append(f"{over_used} edge(s) shared by more than two faces or flipped faces")
    volume = mesh.signed_volume()
    if volume <= 0:
        problems.append(f"non-positive enclosed volume ({volume:.1f} mm^3)")
    if expected_volume and not problems:
        rel = abs(volume - expected_volume) / expected_volume
        if rel > 0.01:
            problems.append(f"mesh volume {volume:.0f} mm^3 differs from solid volume "
                            f"{expected_volume:.0f} mm^3 by {rel:.1%}")
    if problems:
        return Check("Model is manifold (watertight)", False, "; ".join(problems))
    return Check(
        "Model is manifold (watertight)", True,
        f"{len(mesh.triangles)} triangles, every edge shared by exactly two faces, "
        f"volume {volume / 1000:.1f} cm^3",
    )


def _top_face(model: RackModel) -> cq.Face | None:
    best = None
    for f in model.shape.Faces():
        if f.geomType() != "PLANE":
            continue
        bb = f.BoundingBox()
        if abs(bb.zmin - model.top_z) > _TOL or abs(bb.zmax - model.top_z) > _TOL:
            continue
        if f.normalAt().z <= 0:
            continue
        if best is None or f.Area() > best.Area():
            best = f
    return best


def measure_holes(model: RackModel) -> list[tuple[float, float, float]]:
    """(x, y, diameter) of every hole opening in the rack top face."""
    face = _top_face(model)
    if face is None:
        return []
    holes = []
    for wire in face.innerWires():
        edges = wire.Edges()
        if not edges or any(e.geomType() != "CIRCLE" for e in edges):
            continue
        bb = wire.BoundingBox()
        holes.append((round(bb.center.x, 4), round(bb.center.y, 4), round(2 * edges[0].radius(), 4)))
    return sorted(holes, key=lambda h: (h[1], h[0]))


def check_holes(model: RackModel) -> Check:
    p = model.params
    expected_n = p.rows * p.columns
    holes = measure_holes(model)
    target = p.hole_diameter
    diameters = sorted({h[2] for h in holes})
    problems = []
    if len(holes) != expected_n:
        problems.append(f"found {len(holes)} hole(s), expected {expected_n} ({p.rows} x {p.columns})")
    bad = [d for d in diameters if abs(d - target) > _TOL]
    if bad:
        problems.append(f"hole diameter(s) {', '.join(f'{d:g}' for d in bad)} mm != {target:g} mm")
    floor_t = _measure_base(model)
    if floor_t is None or abs(floor_t - p.base_thickness) > _TOL:
        problems.append(f"hole floor not found at base_thickness {p.base_thickness:g} mm")
    actual = ", ".join(f"{d:g}" for d in diameters) or "none"
    detail = (f"{len(holes)} holes, actual diameter {actual} mm = tube {p.tube_diameter:g} mm "
              f"+ clearance {p.hole_clearance:g} mm; depth {p.rack_height:g} mm")
    if problems:
        return Check("Tube holes fit tube diameter plus clearance", False, "; ".join(problems))
    return Check("Tube holes fit tube diameter plus clearance", True, detail)


def _measure_base(model: RackModel) -> float | None:
    """Thickness of material under the hole floors (rack body only)."""
    r = model.params.hole_diameter / 2
    floors = []
    for f in model.shape.Faces():
        if f.geomType() != "PLANE" or f.normalAt().z <= 0:
            continue
        bb = f.BoundingBox()
        if abs(bb.zmax - bb.zmin) > _TOL or abs(bb.xlen - 2 * r) > 2 * _TOL:
            continue
        if abs(f.Area() - math.pi * r * r) / (math.pi * r * r) < 0.01:
            floors.append(bb.zmin)
    if not floors:
        return None
    return round(min(floors) - model.body_bottom_z, 4)


def check_spacing(model: RackModel) -> Check:
    p = model.params
    holes = measure_holes(model)
    name = "Spacing meets the minimum"
    if len(holes) < 2:
        return Check(name, True, f"single hole, spacing not applicable (minimum {p.min_spacing:g} mm)")
    nearest = min(
        math.hypot(a[0] - b[0], a[1] - b[1])
        for i, a in enumerate(holes) for b in holes[i + 1:]
    )
    ok = nearest >= p.min_spacing - _TOL
    return Check(name, ok, f"actual spacing {nearest:g} mm, minimum {p.min_spacing:g} mm")


def check_wall_thickness(model: RackModel) -> Check:
    holes = measure_holes(model)
    name = "Wall thickness meets the minimum"
    if not holes:
        return Check(name, False, "no holes measured")
    face = _top_face(model)
    outer = face.outerWire().BoundingBox()
    candidates = []
    for x, y, d in holes:
        r = d / 2
        candidates += [outer.xmax - x - r, x - outer.xmin - r, outer.ymax - y - r, y - outer.ymin - r]
    for i, a in enumerate(holes):
        for b in holes[i + 1:]:
            candidates.append(math.hypot(a[0] - b[0], a[1] - b[1]) - (a[2] + b[2]) / 2)
    thinnest = round(min(candidates), 3)
    ok = thinnest >= MIN_WALL_THICKNESS - _TOL
    return Check(name, ok, f"thinnest wall {thinnest:g} mm, minimum {MIN_WALL_THICKNESS:g} mm")


def check_base_thickness(model: RackModel) -> Check:
    t = _measure_base(model)
    name = "Base thickness meets the minimum"
    if t is None:
        return Check(name, False, "hole floors not found")
    return Check(name, t >= MIN_BASE_THICKNESS - _TOL,
                 f"actual base {t:g} mm, minimum {MIN_BASE_THICKNESS:g} mm")


def check_stability(model: RackModel) -> Check:
    bb = model.shape.BoundingBox()
    footprint_min = min(bb.xlen, bb.ylen)
    height = model.top_z  # rack top; handle tabs are excluded
    if height > footprint_min:
        return Check(
            "Stability", False,
            f"TOP-HEAVY: height {height:g} mm exceeds the smaller base dimension "
            f"{footprint_min:g} mm. Add rows/columns, add a drip tray, lower rack_height, "
            f"or print with a brim and use it on a flat, stable surface.",
            warning=True,
        )
    return Check("Stability", True,
                 f"height {height:g} mm <= smaller base dimension {footprint_min:g} mm")


def validate(model: RackModel, mesh: Mesh) -> ValidationReport:
    shape = model.shape
    report = ValidationReport()
    report.checks.append(check_single_solid(shape))
    report.checks.append(check_brep_valid(shape))
    report.checks.append(check_manifold(mesh, expected_volume=shape.Volume()))
    report.checks.append(check_holes(model))
    report.checks.append(check_spacing(model))
    report.checks.append(check_wall_thickness(model))
    report.checks.append(check_base_thickness(model))
    report.checks.append(check_stability(model))
    return report


def checklist_markdown(model: RackModel, report: ValidationReport, adjustments: list[str]) -> str:
    p = model.params
    bx, by, bz = model.bounding_box
    lines = [
        "# Validation checklist: tube rack",
        "",
        f"Overall result: **{'PASS' if report.passed else 'FAIL'}**",
        "",
        f"Overall size: {bx:g} x {by:g} x {bz:g} mm (X x Y x Z)",
        f"Layout: {p.rows} rows x {p.columns} columns = {p.rows * p.columns} tubes",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    for c in report.checks:
        lines.append(f"| {c.name} | {c.status} | {c.detail} |")
    lines += ["", "## Adjustments made by the generator", ""]
    lines += [f"- {a}" for a in adjustments] or ["- None"]
    lines += ["", "## Parameters used", "", "| Parameter | Value |", "| --- | --- |"]
    for k, v in p.to_dict().items():
        lines.append(f"| {k} | {_fmt(v)} |")
    lines.append("")
    return "\n".join(lines)


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
