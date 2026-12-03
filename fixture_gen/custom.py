"""Custom fixtures: any fixture described by a small CadQuery script.

A fixture script is a Python file with this interface (see
examples/slide-stand/slide_stand.py and skills/fixture-designer/SKILL.md):

    NAME = "microscope slide drying stand"
    DESCRIPTION = "..."                       # optional
    PARAMETERS = {
        "slide_count": {"value": 10, "min": 1, "max": 25, "unit": "",
                        "description": "slots"},
        ...
    }
    def build(p) -> cq.Workplane | cq.Shape | dict[str, cq.Workplane | cq.Shape]
    def checks(parts, p) -> list[tuple[str, bool, str]]   # at least one check

`p` is a SimpleNamespace of resolved parameter values. `parts` is a dict of
part name -> cq.Shape. Every part must be one closed solid. checks() must
measure the built geometry, not echo the parameters.

The parameter file selects the script and overrides parameter values:

    {"fixture_type": "custom", "script": "slide_stand.py",
     "parameters": {"slide_count": 12}, "material": "PETG"}

`script` is resolved relative to the parameter file.
"""

from __future__ import annotations

import hashlib
import importlib.util
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import cadquery as cq

from .params import ParameterError

# Materials the FDM print-settings recommendation applies to.
FDM_MATERIALS = {"PLA", "PETG", "ABS", "ASA", "TPU", "NYLON", "PA", "PC"}
DEFAULT_MATERIAL = "PLA"

_ALLOWED_KEYS = {"fixture_type", "script", "parameters", "material"}


class FixtureScriptError(RuntimeError):
    """The fixture script is missing, malformed, or raised while building."""


@dataclass
class CustomModel:
    name: str
    description: str
    script_path: Path
    script_sha256: str
    parameters: dict[str, Any]
    parameter_specs: dict[str, dict[str, Any]]
    material: str
    parts: dict[str, cq.Shape]
    module: Any = None
    adjustments: list[str] = field(default_factory=list)

    @property
    def is_fdm(self) -> bool:
        return self.material.upper() in FDM_MATERIALS

    @property
    def combined(self) -> cq.Shape:
        shapes = list(self.parts.values())
        return shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)

    @property
    def bounding_box(self) -> tuple[float, float, float]:
        bb = self.combined.BoundingBox()
        return (round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2))


def load_script(path: Path):
    if not path.is_file():
        raise FixtureScriptError(f"fixture script not found: {path}")
    # Unique module name per path so repeated builds never share state.
    mod_name = "fixture_script_" + hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:12]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules.pop(mod_name, None)
    # Don't leave __pycache__ folders in the user's output directory.
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # report the script's own error to the agent
        raise FixtureScriptError(f"{path.name} failed to load: {type(exc).__name__}: {exc}") from exc
    finally:
        sys.dont_write_bytecode = previous
    for attr in ("PARAMETERS", "build", "checks"):
        if not hasattr(module, attr):
            raise FixtureScriptError(f"{path.name} must define {attr}")
    if not isinstance(module.PARAMETERS, dict):
        raise FixtureScriptError(f"{path.name}: PARAMETERS must be a dict")
    return module


def resolve_custom_params(specs: dict[str, dict[str, Any]], overrides: dict[str, Any]) -> dict[str, Any]:
    problems = []
    if not isinstance(overrides, dict):
        raise ParameterError(["'parameters' must be a JSON object"])
    for key in sorted(set(overrides) - set(specs)):
        problems.append(f"unknown parameter {key!r}; allowed: {', '.join(specs)}")
    values = {}
    for name, spec in specs.items():
        if not isinstance(spec, dict) or "value" not in spec:
            problems.append(f"script parameter {name!r} must be a dict with a 'value'")
            continue
        default = spec["value"]
        value = overrides.get(name, default)
        if isinstance(default, bool):
            if not isinstance(value, bool):
                problems.append(f"{name} must be true or false, got {value!r}")
                continue
        elif isinstance(default, (int, float)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or \
                    (isinstance(value, float) and not math.isfinite(value)):
                problems.append(f"{name} must be a number, got {value!r}")
                continue
            if isinstance(default, int):
                if isinstance(value, float) and not value.is_integer():
                    problems.append(f"{name} must be a whole number, got {value!r}")
                    continue
                value = int(value)
            lo, hi = spec.get("min"), spec.get("max")
            if (lo is not None and value < lo) or (hi is not None and value > hi):
                rng = f"{'' if lo is None else f'{lo:g}'} to {'' if hi is None else f'{hi:g}'}".strip()
                problems.append(f"{name} = {value:g} is outside the allowed range {rng}")
                continue
        elif isinstance(default, str):
            choices = spec.get("choices")
            if not isinstance(value, str) or (choices and value not in choices):
                problems.append(f"{name} must be one of {choices}, got {value!r}" if choices
                                else f"{name} must be text, got {value!r}")
                continue
        values[name] = value
    if problems:
        raise ParameterError(problems)
    return values


def _to_shape(obj: Any, label: str) -> cq.Shape:
    if isinstance(obj, cq.Workplane):
        vals = [v for v in obj.vals() if isinstance(v, cq.Shape)]
        if not vals:
            raise FixtureScriptError(f"part {label!r} is an empty Workplane")
        obj = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    if not isinstance(obj, cq.Shape):
        raise FixtureScriptError(f"part {label!r} is {type(obj).__name__}, expected a CadQuery Workplane or Shape")
    if isinstance(obj, cq.Compound) and len(obj.Solids()) == 1:
        obj = obj.Solids()[0]
    return obj


def build_custom(raw: dict[str, Any], base_dir: Path) -> CustomModel:
    unknown = sorted(set(raw) - _ALLOWED_KEYS)
    if unknown:
        raise ParameterError([f"unknown key {k!r} for a custom fixture; allowed: {', '.join(sorted(_ALLOWED_KEYS))}"
                              for k in unknown])
    if not raw.get("script"):
        raise ParameterError(["a custom fixture needs 'script': the path to its CadQuery fixture script"])
    material = raw.get("material", DEFAULT_MATERIAL)
    if not isinstance(material, str) or not material.strip():
        raise ParameterError(["material must be a non-empty string, e.g. \"PLA\" or \"steel\""])

    path = (base_dir / raw["script"]).resolve()
    module = load_script(path)
    values = resolve_custom_params(module.PARAMETERS, raw.get("parameters", {}))

    try:
        built = module.build(SimpleNamespace(**values))
    except Exception as exc:
        raise FixtureScriptError(f"{path.name} build() failed: {type(exc).__name__}: {exc}") from exc
    raw_parts = built if isinstance(built, dict) else {"part": built}
    if not raw_parts:
        raise FixtureScriptError(f"{path.name} build() returned no parts")
    parts = {}
    for label, obj in raw_parts.items():
        if not isinstance(label, str) or not label.replace("-", "_").isidentifier():
            raise FixtureScriptError(f"part name {label!r} must be a short identifier like 'base' or 'jaw_left'")
        parts[label] = _to_shape(obj, label)

    return CustomModel(
        name=str(getattr(module, "NAME", path.stem)),
        description=str(getattr(module, "DESCRIPTION", "") or (module.__doc__ or "")).strip(),
        script_path=path,
        script_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        parameters=values,
        parameter_specs=module.PARAMETERS,
        material=material.strip(),
        parts=parts,
        module=module,
    )


def run_script_checks(model: CustomModel) -> list[tuple[str, bool, str]]:
    try:
        results = model.module.checks(model.parts, SimpleNamespace(**model.parameters))
    except Exception as exc:
        return [("Fixture script checks ran", False, f"checks() raised {type(exc).__name__}: {exc}")]
    out = []
    for item in results or []:
        try:
            name, passed, detail = item
        except (TypeError, ValueError):
            return [("Fixture script checks ran", False, f"checks() must return (name, passed, detail) tuples, got {item!r}")]
        out.append((str(name), bool(passed), str(detail)))
    return out
