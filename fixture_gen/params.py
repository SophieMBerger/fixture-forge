"""Tube rack parameters: specification, defaults, range checks, and spacing rule.

All lengths are millimetres. Ranges and defaults are version 1 design
decisions, not measured values. Change them if a laboratory operator or a
print test shows they are wrong.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

# Hard printability floors (Section 7 constraints).
MIN_WALL_THICKNESS = 2.0
MIN_BASE_THICKNESS = 2.0

# Upper bound for a user-supplied spacing. Design decision for v1: wider
# spacing than this is almost certainly a typo (e.g. cm instead of mm).
MAX_SPACING = 100.0


@dataclass(frozen=True)
class ParamSpec:
    name: str
    kind: type
    default: Any
    minimum: float | None = None
    maximum: float | None = None
    description: str = ""


PARAM_SPECS: dict[str, ParamSpec] = {
    s.name: s
    for s in [
        ParamSpec("tube_diameter", float, 17.0, 10, 50,
                  "Outer diameter of the tubes (17 fits a standard 15 mL conical tube)"),
        ParamSpec("rows", int, 4, 1, 12, "Tube positions along the Y axis"),
        ParamSpec("columns", int, 6, 1, 12, "Tube positions along the X axis"),
        ParamSpec("hole_clearance", float, 0.5, 0.2, 2.0,
                  "Extra diameter added to each hole so tubes slide in and out"),
        ParamSpec("wall_thickness", float, 3.0, MIN_WALL_THICKNESS, 6,
                  "Thickness of the outer walls and of the web between holes"),
        ParamSpec("base_thickness", float, 3.0, MIN_BASE_THICKNESS, 8,
                  "Solid floor under the holes"),
        ParamSpec("rack_height", float, 40.0, 10, 120, "Depth the tubes sit in"),
        ParamSpec("spacing", float, None, None, MAX_SPACING,
                  "Centre-to-centre hole distance; default and minimum is "
                  "tube_diameter + hole_clearance + wall_thickness"),
        ParamSpec("handle", bool, False, None, None,
                  "Add a grip tab on the two short ends"),
        ParamSpec("drip_tray", bool, False, None, None,
                  "Add a 5 mm deep tray under the base"),
    ]
}


class ParameterError(ValueError):
    """Raised when one or more parameters are invalid. Lists every problem."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("Invalid parameters:\n" + "\n".join(f"  - {p}" for p in problems))


@dataclass(frozen=True)
class RackParams:
    tube_diameter: float
    rows: int
    columns: int
    hole_clearance: float
    wall_thickness: float
    base_thickness: float
    rack_height: float
    spacing: float
    handle: bool
    drip_tray: bool

    @property
    def hole_diameter(self) -> float:
        return round(self.tube_diameter + self.hole_clearance, 4)

    @property
    def min_spacing(self) -> float:
        return minimum_spacing(self.tube_diameter, self.hole_clearance, self.wall_thickness)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def minimum_spacing(tube_diameter: float, hole_clearance: float, wall_thickness: float) -> float:
    return round(tube_diameter + hole_clearance + wall_thickness, 4)


def _coerce(spec: ParamSpec, value: Any) -> tuple[Any, str | None]:
    """Return (coerced value, error message or None)."""
    if spec.kind is bool:
        if isinstance(value, bool):
            return value, None
        return None, f"{spec.name} must be true or false, got {value!r}"
    # bool is a subclass of int; reject it for numeric parameters.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{spec.name} must be a number, got {value!r}"
    if isinstance(value, float) and not math.isfinite(value):
        return None, f"{spec.name} must be a finite number, got {value!r}"
    if spec.kind is int:
        if isinstance(value, float) and not value.is_integer():
            return None, f"{spec.name} must be a whole number, got {value!r}"
        return int(value), None
    return float(value), None


def resolve_params(raw: dict[str, Any]) -> tuple[RackParams, list[str]]:
    """Validate raw user parameters, fill defaults, and apply the spacing rule.

    Returns the resolved parameters and a list of human-readable adjustments
    (for example, spacing raised to the minimum). Raises ParameterError
    listing every invalid value.
    """
    if not isinstance(raw, dict):
        raise ParameterError(["parameters must be a JSON object"])

    problems: list[str] = []
    adjustments: list[str] = []

    raw = dict(raw)
    fixture_type = raw.pop("fixture_type", "tube_rack")
    if fixture_type != "tube_rack":
        problems.append(f"fixture_type {fixture_type!r} is not supported; supported types are 'tube_rack' and 'custom'")

    unknown = sorted(set(raw) - set(PARAM_SPECS))
    for key in unknown:
        problems.append(f"unknown parameter {key!r}; allowed: {', '.join(PARAM_SPECS)}")

    values: dict[str, Any] = {}
    for name, spec in PARAM_SPECS.items():
        if name not in raw or raw[name] is None:
            values[name] = spec.default
            continue
        value, err = _coerce(spec, raw[name])
        if err:
            problems.append(err)
            continue
        too_low = spec.minimum is not None and value < spec.minimum
        too_high = spec.maximum is not None and value > spec.maximum
        if too_low or too_high:
            problems.append(f"{name} = {value:g} is outside the allowed range {_range(spec)}")
        values[name] = value

    if problems:
        raise ParameterError(problems)

    min_sp = minimum_spacing(values["tube_diameter"], values["hole_clearance"], values["wall_thickness"])
    if values["spacing"] is None:
        values["spacing"] = min_sp
    elif values["spacing"] < min_sp:
        adjustments.append(
            f"spacing increased from {values['spacing']:g} mm to the minimum {min_sp:g} mm "
            f"(tube_diameter + hole_clearance + wall_thickness)"
        )
        values["spacing"] = min_sp
    if values["spacing"] > MAX_SPACING:
        raise ParameterError([
            f"minimum spacing {values['spacing']:g} mm exceeds the maximum {MAX_SPACING:g} mm"
        ])

    return RackParams(**values), adjustments


def _range(spec: ParamSpec) -> str:
    if spec.minimum is None:
        return f"(at most {spec.maximum:g})"
    return f"{spec.minimum:g} to {spec.maximum:g}"
