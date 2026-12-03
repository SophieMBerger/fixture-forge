# Fixture Forge

A conversational fixture designer for laboratory work. Describe a fixture to Claude Code, see a live 3D model, ask for changes, and export a printable STL with print settings and a validation checklist. No CAD, no code, no account; everything runs locally.

Version 1 supports one fixture type: the **tube rack**.

![Example 4 x 6 rack for 15 mL tubes with handles](examples/rack-24.png)

## How to run

### 1. Install (once)

Needs Python 3.11–3.13 (or [uv](https://docs.astral.sh/uv/)) and git.

```bash
git clone https://github.com/SophieMBerger/fixture-forge.git
cd fixture-forge
./install.sh            # creates .venv, installs CadQuery, installs the skill
```

`install.sh` links the skill (`skills/fixture-designer/SKILL.md`) into `~/.claude/skills`. Use `./install.sh --no-skill` to set up only the generator.

### 2a. Design with Claude Code

```bash
claude
```

```
> Make a rack for 24 fifteen-millilitre tubes, 4 by 6, with a handle.
```

The agent confirms the parameters, generates the model, and gives you a viewer link that refreshes after every change. Ask for changes ("make the walls thicker", "add a drip tray"), then say when it is right to export. Files go to `output/`.

### 2b. Or run the generator yourself

Write a parameter file (any parameter you leave out uses its default), then build:

```bash
echo '{"rows": 4, "columns": 6, "tube_diameter": 17, "handle": true}' > my-rack.json
.venv/bin/python -m fixture_gen --params my-rack.json --out output/rack.stl
.venv/bin/python -m fixture_gen --list-params    # show every parameter, range and default
```

Each build writes four files: `rack.stl`, `rack.params.json`, `rack.print-settings.json` and `rack.validation.md`. If a check fails, no STL is written and the command exits non-zero (2 = invalid parameter, 3 = validation failed).

### 3. View the model

Open `viewer/index.html` in a browser, click **Open files…**, and select the `.stl` and its `.params.json`. Drag to rotate, scroll to zoom, right-drag to pan.

For a view that reloads whenever you regenerate, start the local preview server and open the link it prints:

```bash
.venv/bin/python -m fixture_gen.preview --dir output
# Open: http://127.0.0.1:8765/viewer/index.html?stl=/files/rack.stl&watch=1
```

### 4. Print

Slice `rack.stl` with the settings in `rack.print-settings.json` (base down, no supports). Print one row first to check the tube fit.

## Example

Reproduce the example (a 4 × 6 rack for 17 mm tubes with handles, 136 × 85 × 58 mm, shown above):

```bash
.venv/bin/python -m fixture_gen --params examples/rack-24.json --out output/rack.stl
```

## Parameters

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

Ranges and defaults are version 1 design decisions, not measured values.

## Test

```bash
.venv/bin/python -m pytest tests/
```

MIT licensed. See [CONTRIBUTING.md](CONTRIBUTING.md).
