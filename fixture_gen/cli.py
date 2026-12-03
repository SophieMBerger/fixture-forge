"""Command line interface.

    python -m fixture_gen --params params.json --out output/rack.stl

Exit status: 0 success, 1 unreadable input, 2 invalid parameters,
3 validation failed, 4 custom fixture script error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .custom import FixtureScriptError
from .generate import ValidationFailed, build
from .params import PARAM_SPECS, ParameterError

EXIT_OK, EXIT_INPUT, EXIT_PARAMS, EXIT_VALIDATION, EXIT_SCRIPT = 0, 1, 2, 3, 4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fixture_gen",
        description="Generate a validated fixture STL (tube rack or custom fixture script) from a JSON parameter file.",
    )
    parser.add_argument("--params", type=Path, help="JSON parameter file")
    parser.add_argument("--out", type=Path, default=Path("output/rack.stl"), help="STL output path")
    parser.add_argument("--json", action="store_true", help="print the build summary as JSON")
    parser.add_argument("--list-params", action="store_true", help="list parameters, ranges and defaults")
    args = parser.parse_args(argv)

    if args.list_params:
        for s in PARAM_SPECS.values():
            rng = "" if s.minimum is None and s.maximum is None else \
                f" range {'' if s.minimum is None else f'{s.minimum:g}'}..{s.maximum:g}"
            print(f"{s.name:15} {s.kind.__name__:5} default {s.default!s:5}{rng}  {s.description}")
        return EXIT_OK

    if args.params is None:
        parser.error("--params is required")

    try:
        raw = json.loads(args.params.read_text())
    except FileNotFoundError:
        print(f"error: parameter file not found: {args.params}", file=sys.stderr)
        return EXIT_INPUT
    except json.JSONDecodeError as exc:
        print(f"error: {args.params} is not valid JSON: {exc}", file=sys.stderr)
        return EXIT_INPUT

    try:
        result = build(raw, args.out, base_dir=args.params.resolve().parent)
    except FixtureScriptError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_SCRIPT
    except ParameterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_PARAMS
    except ValidationFailed as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(f"No STL written. Checklist: {exc.checklist_path}", file=sys.stderr)
        return EXIT_VALIDATION

    s = result.summary
    if args.json:
        print(json.dumps(s, indent=2))
        return EXIT_OK

    p, d, size = s["parameters"], s["derived"], s["overall_size_mm"]
    if s["fixture_type"] == "custom":
        print(f"Built custom fixture: {s['fixture_name']} ({d['parts']} part(s), material {s['material']})")
        print(f"  overall size  {size['x']:g} x {size['y']:g} x {size['z']:g} mm")
        print("  parameters    " + ", ".join(f"{k}={v}" for k, v in p.items()))
    else:
        print(f"Built tube rack: {p['rows']} x {p['columns']} = {d['tube_count']} tubes "
              f"of {p['tube_diameter']:g} mm")
        print(f"  overall size  {size['x']:g} x {size['y']:g} x {size['z']:g} mm")
        print(f"  hole diameter {d['hole_diameter']:g} mm, spacing {p['spacing']:g} mm")
    for a in s["adjustments"]:
        print(f"  ADJUSTED: {a}")
    print("Validation: PASS")
    for c in s["validation"]["checks"]:
        print(f"  [{c['status']}] {c['name']}: {c['detail']}")
    print("Files:")
    for label, path in s["files"].items():
        print(f"  {label:15} {path}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
