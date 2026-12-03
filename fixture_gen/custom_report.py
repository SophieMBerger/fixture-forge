"""Validation, checklist, and print/manufacturing settings for custom fixtures."""

from __future__ import annotations

import math
from typing import Any

from .custom import CustomModel, run_script_checks
from .mesh import Mesh, mesh_from_shape
from .print_settings import TYPICAL_BED_SIZE
from .validate import Check, ValidationReport, check_brep_valid, check_manifold, check_single_solid

TYPICAL_BUILD_HEIGHT = 250.0
OVERHANG_ANGLE_DEG = 45.0  # from vertical; steeper downward faces need support


def validate_custom(model: CustomModel) -> tuple[ValidationReport, dict[str, Mesh]]:
    report = ValidationReport()
    meshes: dict[str, Mesh] = {}
    multi = len(model.parts) > 1
    for label, shape in model.parts.items():
        prefix = f"[{label}] " if multi else ""
        mesh = mesh_from_shape(shape)
        meshes[label] = mesh
        for check in (check_single_solid(shape), check_brep_valid(shape),
                      check_manifold(mesh, expected_volume=shape.Volume() if shape.Solids() else None)):
            check.name = prefix + check.name
            report.checks.append(check)

    script_checks = run_script_checks(model)
    if not script_checks:
        report.checks.append(Check(
            "Fixture dimensions checked", False,
            "the fixture script's checks() returned nothing; every custom fixture must measure "
            "its critical dimensions (fit to the held object, wall thickness, clearances)"))
    for name, passed, detail in script_checks:
        report.checks.append(Check(name, passed, detail))

    if model.is_fdm:
        for label, shape in model.parts.items():
            bb = shape.BoundingBox()
            if max(bb.xlen, bb.ylen) > TYPICAL_BED_SIZE or bb.zlen > TYPICAL_BUILD_HEIGHT:
                report.checks.append(Check(
                    f"Fits a typical printer ({label})", False,
                    f"{bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm exceeds "
                    f"{TYPICAL_BED_SIZE:g} x {TYPICAL_BED_SIZE:g} x {TYPICAL_BUILD_HEIGHT:g} mm; "
                    "check your printer's build volume or split the part", warning=True))
    else:
        report.checks.append(Check(
            "Material-specific checks", False,
            f"Not performed for {model.material}. Geometry is validated; strength, tolerances and "
            "manufacturability for this material need review by the fabricator or an engineer.",
            warning=True))
    return report, meshes


def overhang_area(mesh: Mesh) -> float:
    """Area (mm^2) of downward-facing triangles steeper than OVERHANG_ANGLE_DEG
    that are not resting on the build plate (the part's lowest z)."""
    if not mesh.vertices:
        return 0.0
    v = mesh.vertices
    zmin = min(p[2] for p in v)
    limit = -math.cos(math.radians(OVERHANG_ANGLE_DEG))
    area = 0.0
    for a, b, c in mesh.triangles:
        ax, ay, az = v[a]; bx, by, bz = v[b]; cx, cy, cz = v[c]
        ux, uy, uz = bx - ax, by - ay, bz - az
        wx, wy, wz = cx - ax, cy - ay, cz - az
        nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length == 0:
            continue
        if nz / length < limit and max(az, bz, cz) > zmin + 0.05:
            area += length / 2
    return area


def custom_settings(model: CustomModel, report: ValidationReport, meshes: dict[str, Mesh]) -> dict[str, Any]:
    bx, by, bz = model.bounding_box
    base = {
        "fixture_type": "custom",
        "fixture_name": model.name,
        "material": model.material,
        "overall_size_mm": {"x": bx, "y": by, "z": bz},
        "parts": list(model.parts),
    }
    if not model.is_fdm:
        return base | {
            "process": "not FDM",
            "fdm_settings_applicable": False,
            "files_for_fabrication": "Send the .step file (exact geometry) to the fabricator; the STL is "
                                     "for preview and mesh-based processes only.",
            "notes": [
                f"{model.material} is not an FDM printing material, so no print settings are given.",
                "Geometry checks passed (closed, valid solids; scripted dimension checks). Strength, "
                "tolerances, surface finish, heat treatment and manufacturability were NOT checked.",
                "Ask the fabricator to confirm tolerances on every fit-critical dimension listed in the "
                "validation checklist.",
            ],
        }

    supports = {}
    for label, mesh in meshes.items():
        area = overhang_area(mesh)
        supports[label] = {"overhang_area_mm2": round(area, 1), "supports_recommended": area > 25.0}
    any_support = any(s["supports_recommended"] for s in supports.values())
    return base | {
        "process": "FDM",
        "assumptions": {"nozzle_diameter_mm": 0.4},
        "orientation": "as modelled (Z up, lowest face on the plate)",
        "layer_height_mm": 0.2,
        "first_layer_height_mm": 0.2,
        "infill_percent": 30,
        "infill_pattern": "gyroid",
        "wall_count": 4,
        "top_layers": 5,
        "bottom_layers": 4,
        "supports": any_support,
        "support_analysis": supports,
        "adhesion": "brim" if any(c.warning and "printer" in c.name for c in report.checks) else "none",
        "notes": [
            "Functional fixture defaults: 4 walls and 30% infill. Raise both for load-bearing parts.",
            f"Supports are recommended for faces overhanging more than {OVERHANG_ANGLE_DEG:g} degrees "
            "from vertical; confirm in your slicer's preview.",
            "Print one test piece of any fit-critical feature before the full part.",
        ],
    }


def custom_checklist(model: CustomModel, report: ValidationReport) -> str:
    bx, by, bz = model.bounding_box
    lines = [
        f"# Validation checklist: {model.name}",
        "",
        f"Overall result: **{'PASS' if report.passed else 'FAIL'}**",
        "",
        f"Material: {model.material}",
        f"Overall size: {bx:g} x {by:g} x {bz:g} mm (X x Y x Z)",
        f"Parts: {', '.join(model.parts)}",
        f"Fixture script: `{model.script_path.name}` (sha256 {model.script_sha256[:12]})",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    for c in report.checks:
        lines.append(f"| {c.name} | {c.status} | {c.detail} |")
    lines += ["", "## Parameters used", "", "| Parameter | Value | Unit |", "| --- | --- | --- |"]
    for k, v in model.parameters.items():
        unit = model.parameter_specs.get(k, {}).get("unit", "")
        lines.append(f"| {k} | {_fmt(v)} | {unit} |")
    lines += [
        "",
        "## Not checked automatically",
        "",
        "- Strength under load, and fit to the real object (only the scripted dimension checks above).",
        "- Moving behaviour of multi-part assemblies (no motion or collision simulation).",
        "",
    ]
    return "\n".join(lines)


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
