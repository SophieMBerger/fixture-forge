# Fixture Forge

A conversational fixture designer for laboratory work. Describe a fixture in plain language to Claude Code, see a live 3D model in your browser, ask for changes, and export a printable STL with print settings and a validation checklist. No CAD experience, no code, no account. Everything runs locally.

Version 1 supports one fixture type: the **tube rack**.

![Example 4 x 6 rack for 15 mL tubes with handles](examples/rack-24.png)

## Install

Needs Python 3.11–3.13 (or [uv](https://docs.astral.sh/uv/)). One command sets up the generator and installs the skill into `~/.claude/skills`:

```bash
./install.sh
```

The skill lives at `skills/fixture-designer/SKILL.md`. Inside this repo, Claude Code also finds it through `.claude/skills/`.

## Use

Start Claude Code and describe the rack:

```
> Make a rack for 24 fifteen-millilitre tubes, 4 by 6, with a handle.
```

The agent confirms the parameters, generates the model, and gives you a viewer link that refreshes on every change. Then ask for changes ("make the walls thicker", "add a drip tray") and say when it is right to export.

Without the agent, run the generator directly:

```bash
.venv/bin/python -m fixture_gen --params examples/rack-24.json --out output/rack.stl
```

Each build writes `rack.stl`, `rack.params.json`, `rack.print-settings.json` and `rack.validation.md`. If a validation check fails, no STL is written and the command exits with a non-zero status.

To view a model, open `viewer/index.html` in a browser, click **Open files…**, and select the `.stl` and its `.params.json`. Drag to rotate, scroll to zoom, right-drag to pan.

## Example

`examples/rack-24.json` produces `examples/rack-24.stl`, a 4 × 6 rack for 17 mm tubes with handles (136 × 85 × 58 mm). The screenshot above shows it in the viewer.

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
