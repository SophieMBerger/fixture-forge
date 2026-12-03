"""End-to-end build: parameters -> model -> validation -> output files."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import __version__
from .mesh import mesh_from_shape, write_stl
from .params import resolve_params
from .print_settings import recommend
from .rack import build_rack
from .validate import ValidationReport, checklist_markdown, validate


class ValidationFailed(RuntimeError):
    def __init__(self, report: ValidationReport, checklist_path: Path):
        self.report = report
        self.checklist_path = checklist_path
        names = ", ".join(f"'{c.name}' ({c.detail})" for c in report.failed)
        super().__init__(f"Validation failed: {names}")


@dataclass
class BuildResult:
    stl_path: Path
    params_path: Path
    print_settings_path: Path
    checklist_path: Path
    summary: dict[str, Any] = field(default_factory=dict)


def output_paths(out: Path) -> dict[str, Path]:
    stem = out.with_suffix("")
    return {
        "stl": out,
        "params": Path(f"{stem}.params.json"),
        "print_settings": Path(f"{stem}.print-settings.json"),
        "checklist": Path(f"{stem}.validation.md"),
    }


def build(raw_params: dict[str, Any], out: Path) -> BuildResult:
    """Build, validate, and write all outputs. Raises ParameterError or
    ValidationFailed. The STL is written only if validation passes."""
    params, adjustments = resolve_params(raw_params)
    model = build_rack(params)
    adjustments = adjustments + model.adjustments
    mesh = mesh_from_shape(model.shape)
    report = validate(model, mesh)

    paths = output_paths(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    paths["checklist"].write_text(checklist_markdown(model, report, adjustments))
    if not report.passed:
        paths["stl"].unlink(missing_ok=True)
        raise ValidationFailed(report, paths["checklist"])

    write_stl(mesh, paths["stl"])
    settings = recommend(model, report)
    _write_json(paths["print_settings"], settings)

    bx, by, bz = model.bounding_box
    summary = {
        "generator": f"fixture_gen {__version__}",
        "fixture_type": "tube_rack",
        "parameters": params.to_dict(),
        "derived": {
            "hole_diameter": params.hole_diameter,
            "min_spacing": params.min_spacing,
            "tube_count": params.rows * params.columns,
            "body_length_x": model.body_length,
            "body_width_y": model.body_width,
            "rack_top_z": round(model.top_z, 4),
            "handle_grip_width": model.handle_grip_width,
        },
        "overall_size_mm": {"x": bx, "y": by, "z": bz},
        "adjustments": adjustments,
        "validation": {
            "passed": report.passed,
            "checks": [{"name": c.name, "status": c.status, "detail": c.detail} for c in report.checks],
        },
        "files": {k: str(v) for k, v in paths.items()},
    }
    _write_json(paths["params"], summary)
    return BuildResult(paths["stl"], paths["params"], paths["print_settings"], paths["checklist"], summary)


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n")
