# Fixture Forge

Describe a lab fixture to Claude Code, see a live 3D model, ask for changes, and export a validated STL with print settings. No CAD, no code; everything runs locally.

Tube racks are built in. Any other static fixture (holder, jig, clamp, adapter) is built from a CadQuery script Claude writes, then validated. Not supported: powered machines, strength or motion checks.

![Example 4 x 6 rack for 15 mL tubes with handles](examples/rack-24.png)

## How to run

### 1. Install (once)

Needs Python 3.11–3.13 (or [uv](https://docs.astral.sh/uv/)) and git.

```bash
git clone https://github.com/SophieMBerger/fixture-forge.git
cd fixture-forge
./install.sh            # creates .venv, installs CadQuery, installs the skill
```

The skill is `skills/fixture-designer/SKILL.md`. `--no-skill` skips linking it.

### 2a. Design with Claude Code

```bash
claude
```

```
> Make a rack for 24 fifteen-millilitre tubes, 4 by 6, with a handle.
```

For other fixtures, give the held object's sizes. Claude confirms the design, generates it, and opens a live viewer. Ask for changes, then say when to export. Files go to `output/`.

### 2b. Or run the generator yourself

Omitted parameters use defaults:

```bash
echo '{"rows": 4, "columns": 6, "tube_diameter": 17, "handle": true}' > my-rack.json
.venv/bin/python -m fixture_gen --params my-rack.json --out output/rack.stl
.venv/bin/python -m fixture_gen --list-params    # show every parameter, range and default
```

Each build writes the STL, `.params.json`, `.print-settings.json` and `.validation.md`. A failed check writes no STL and exits non-zero (2 bad parameter, 3 validation, 4 script error). Multi-part fixtures get one STL per part; non-printing materials (steel) get a `.step` file instead of print settings.

### 3. View the model

Open `viewer/index.html`, click **Open files…**, and pick the `.stl` and `.params.json`. For a view that reloads on every rebuild:

```bash
.venv/bin/python -m fixture_gen.preview --dir output
# Open: http://127.0.0.1:8765/viewer/index.html?stl=/files/rack.stl&watch=1
```

### 4. Print

Slice the STL with the settings in `.print-settings.json`. Print a small test of the fit first.

## Example

The rack shown above, and a custom slide drying stand:

```bash
.venv/bin/python -m fixture_gen --params examples/rack-24.json --out output/rack.stl
.venv/bin/python -m fixture_gen --params examples/slide-stand/slide-stand.json --out output/slide-stand.stl
```

## Tube rack parameters

| Parameter | Range (mm) | Default |
| --- | --- | --- |
| `tube_diameter` | 10 – 50 | 17 (15 mL conical) |
| `rows`, `columns` | 1 – 12 | 4, 6 |
| `hole_clearance` | 0.2 – 2.0 | 0.5 |
| `wall_thickness` | 2 – 6 | 3 |
| `base_thickness` | 2 – 8 | 3 |
| `rack_height` | 10 – 120 | 40 |
| `spacing` | ≥ tube + clearance + wall | the minimum |
| `handle`, `drip_tray` | true / false | false |

Ranges and defaults are design decisions, not measured values.

## Test

```bash
.venv/bin/python -m pytest tests/
```

MIT licensed. See [CONTRIBUTING.md](CONTRIBUTING.md).
