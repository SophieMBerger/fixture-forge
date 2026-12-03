# Contributing

## Run the tests

```bash
./install.sh --no-skill        # once
.venv/bin/python -m pytest tests/
```

All tests must pass. If you change the geometry, regenerate the example and its
screenshot so `test_committed_example_stl_matches_generator` passes:

```bash
.venv/bin/python -m fixture_gen --params examples/rack-24.json --out examples/rack-24.stl
```

## Layout

| Path | Purpose |
| --- | --- |
| `fixture_gen/params.py` | Parameter specs, ranges, defaults, spacing rule |
| `fixture_gen/rack.py` | CadQuery tube rack model |
| `fixture_gen/validate.py` | Validation checks (measure the built geometry) |
| `fixture_gen/mesh.py` | Tessellation and deterministic binary STL |
| `fixture_gen/print_settings.py` | Print-settings recommendation |
| `fixture_gen/generate.py`, `cli.py` | Build pipeline and command line |
| `fixture_gen/preview.py` | Optional local server for the live viewer |
| `viewer/index.html` | Single-file Three.js viewer |
| `skills/fixture-designer/` | Claude Code skill |

## Add a fixture type

Version 1 ships only the tube rack. To add a type in a later version:

1. Add a parameter spec module (ranges, defaults, units in mm) like `params.py`.
2. Add a CadQuery builder like `rack.py` that returns one solid and the
   information the checks need.
3. Add checks to `validate.py` that **measure** the geometry. Keep the generic
   checks (single solid, BRep valid, manifold) for every type.
4. Dispatch on `fixture_type` in `generate.py`.
5. Document the type, parameters, constraints, and validation rules in
   `skills/fixture-designer/SKILL.md`.
6. Add tests: out-of-range parameters rejected, every adjustment reported,
   every validation rule shown to detect a failure, and an example in `examples/`.

Keep the generator deterministic and offline.
