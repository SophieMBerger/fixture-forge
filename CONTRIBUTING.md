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
| `fixture_gen/custom.py`, `custom_report.py` | Custom fixture scripts: loading, validation, settings |
| `fixture_gen/measure.py` | Geometry helpers for custom fixture checks |
| `fixture_gen/preview.py` | Optional local server for the live viewer |
| `viewer/index.html` | Single-file Three.js viewer |
| `skills/fixture-designer/` | Claude Code skill |

## Fixture types

Most new fixtures need no code change: the agent writes a custom fixture
script (see `examples/slide-stand/slide_stand.py` and the **Custom fixtures**
section of `skills/fixture-designer/SKILL.md`). `fixture_gen/custom.py` loads
it, `fixture_gen/custom_report.py` validates it, and `fixture_gen/measure.py`
provides geometry helpers for its checks.

Promote a fixture to a built-in type, as the tube rack is, when it is used
often enough to deserve fixed ranges and fully automatic checks:

1. Add a parameter spec module (ranges, defaults, units in mm) like `params.py`.
2. Add a CadQuery builder like `rack.py` that returns one solid.
3. Add checks to `validate.py` that **measure** the geometry. Keep the generic
   checks (single solid, valid geometry, watertight) for every type.
4. Dispatch on `fixture_type` in `generate.py`.
5. Document it in `skills/fixture-designer/SKILL.md`.
6. Add tests: out-of-range parameters rejected, every adjustment reported,
   every validation rule shown to detect a failure, and an example in `examples/`.

Keep the generator deterministic and offline.
