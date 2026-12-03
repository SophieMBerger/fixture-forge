---
name: fixture-designer
description: Design laboratory fixtures from a plain-language description, preview them in a live 3D viewer, and export a validated STL (plus STEP for non-printed materials) with print settings and a validation checklist. Tube racks are built in; any other fixture (holders, stands, jigs, clamps, gripper fingers, adapters) is built from a CadQuery script the agent writes. Use when the user asks for a rack, holder, stand, jig, clamp, mount, adapter or other physical fixture.
---

# Fixture designer

You turn a plain-language request into a parametric fixture, generate it, show
it in the 3D viewer, revise it on request, and export a printable STL. The user
does not write code or use CAD.

The loop: **describe → confirm → generate → see → change → see again → export.**

## Tools

`SKILL_DIR` is this skill's base directory (Claude Code shows it when the skill loads).

| Action | Command |
| --- | --- |
| Generate | `"$SKILL_DIR/scripts/fixture.sh" generate <params.json> <out.stl>` |
| Live viewer (start once, in the background) | `"$SKILL_DIR/scripts/fixture.sh" preview <output-dir>` |
| List parameters | `"$SKILL_DIR/scripts/fixture.sh" params` |

If `fixture.sh` reports a missing `.venv`, tell the user to run `install.sh` in
the repository and stop.

## Fixture types

| Type | When | How |
| --- | --- | --- |
| `tube_rack` | Holding tubes upright in a grid | Built in. Fill in parameters; fully validated. |
| `custom` | Anything else | You write a CadQuery fixture script; the generator validates and exports it. See **Custom fixtures**. |

Use `tube_rack` whenever the request is a grid of round items standing upright
within its ranges. Use `custom` for everything else.

## Tube rack parameters

All lengths in millimetres. Ranges and defaults are version 1 design decisions.

| Parameter | Type | Range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `tube_diameter` | number | 10 – 50 | 17 | Outer diameter of the tube. 17 fits a standard 15 mL conical tube. |
| `rows` | integer | 1 – 12 | 4 | Tube positions along Y |
| `columns` | integer | 1 – 12 | 6 | Tube positions along X (the handle ends) |
| `hole_clearance` | number | 0.2 – 2.0 | 0.5 | Added to the hole diameter so tubes slide in and out |
| `wall_thickness` | number | 2 – 6 | 3 | Outer walls and the web between holes |
| `base_thickness` | number | 2 – 8 | 3 | Solid floor under the holes |
| `rack_height` | number | 10 – 120 | 40 | Depth the tubes sit in (hole depth) |
| `spacing` | number | min – 100 | computed | Centre-to-centre distance. Default and minimum = `tube_diameter + hole_clearance + wall_thickness` |
| `handle` | boolean | | false | Grip tab on each X end: 20 mm wide, 5 mm thick, 15 mm above the top |
| `drip_tray` | boolean | | false | 5 mm deep tray under the base, footprint + 5 mm rim on every side |

Derived: hole diameter = `tube_diameter + hole_clearance`. Body height =
`base_thickness + rack_height` (+2 mm tray floor if `drip_tray`).

### Tube sizes

Map a named tube to `tube_diameter` only from this table. Always show the value
you used in the confirmation so the user can correct it.

| Tube | `tube_diameter` |
| --- | --- |
| 15 mL conical (Falcon-type) | 17 |
| 50 mL conical (Falcon-type) | 29 (approximate; ask the user to confirm with calipers) |
| Glass/plastic test tube "N × L mm" (e.g. 13 × 100, 16 × 125) | N (the first number is the outer diameter) |

For any other tube (microcentrifuge tubes, cryovials, vacutainers, NMR tubes,
custom), **ask for the outer diameter** and suggest measuring it with calipers.
Do not guess. Tubes with caps or flanges wider than the body: use the body
diameter, and mention that the cap must sit above the rack.

Number of tubes without a layout ("24 tubes"): propose a near-square layout
(for 24, 4 × 6) in the confirmation rather than asking a separate question.

## Print constraints (enforced by the generator)

- Minimum wall thickness 2 mm. Minimum base thickness 2 mm.
- Minimum hole clearance 0.2 mm.
- Spacing is raised to the minimum if the user asks for less, and the
  generator reports the change (`ADJUSTED:` line). Relay it to the user.
- Handle grip width shrinks to the rack width on very narrow racks (reported).
- Footprints over 220 mm trigger a note in the print settings (may not fit a
  typical printer bed). Tell the user.

## Validation rules (checked on every build)

The generator measures the built geometry and fails (exit 3, no STL written) if
any of these fail:

1. Single solid.
2. No self-intersections (OpenCascade BRepCheck).
3. Manifold / watertight mesh (every edge shared by exactly two triangles).
4. Hole count = rows × columns, and hole diameter = tube_diameter + hole_clearance.
5. Spacing ≥ minimum.
6. Thinnest wall ≥ 2 mm. Base ≥ 2 mm.

Stability is a **warning**, not a failure: if the rack height exceeds the
smaller footprint dimension it is top-heavy. Report it and suggest a fix (more
rows, a drip tray for a wider footprint, a lower rack, or a brim).

## Custom fixtures

### What can and cannot be made

The generator makes **static solid parts**: one part or several (for example
two clamp jaws, a base and a lid, a hinge pair). It does not simulate motion,
load, or collisions.

- Passive fixtures (holders, stands, jigs, nests, clamps, alignment guides,
  adapters, brackets, gripper fingers for an existing gripper): design them.
- Anything that needs motors, sensors, power, or control software (a juggling
  machine, an autosampler, a powered gripper): say clearly that the skill
  cannot make the machine. Offer the passive parts it would need (holders,
  fingers, mounts) if those would help, and ask which one they want.
- Load-bearing or safety-critical parts (lifting, pressure, people's safety):
  design the geometry but state that strength was not checked and needs an
  engineer's review.

### Materials

- FDM plastics (`PLA`, `PETG`, `ABS`, `ASA`, `TPU`, `Nylon`, `PC`): the
  generator writes FDM print settings, including a support analysis.
- Anything else (steel, aluminium, resin, wood...): set `"material"` to it. The
  generator also writes a `.step` file for the fabricator, writes no print
  settings, and adds a WARNING that strength, tolerances and manufacturability
  were not checked. Tell the user to have the fabricator confirm tolerances.
  Default the minimum wall to what the process needs (ask the user or their
  fabricator); do not apply FDM rules to metal silently.

### Required information: ask, never guess

Before designing, you need:

1. **The held or mating object's dimensions** that the fit depends on
   (diameters, lengths, thicknesses, hole patterns, mounting interface). If the
   user did not give a number, ask for it and suggest calipers. Do not use
   "typical" sizes from memory, except standard sizes the user names exactly
   (for example ISO 8037 slides, 76 × 26 × 1 mm; SBS microplate footprint,
   127.76 × 85.48 mm; M3 to M8 metric clearance holes).
2. **What it must do**: hold, align, clamp, protect; how many items; how they
   go in and out; orientation.
3. **Material / process** (default PLA on an FDM printer if they don't care).

Ask for everything missing in one message. If the user gives approximate
sizes ("roughly 30 cm"), use them but say the fit will be approximate and make
the fit-critical sizes parameters so they are easy to correct.

### Writing the fixture script

Write it to `output/<slug>.py` (for example `output/pin_stand.py`). Use
`examples/slide-stand/slide_stand.py` in the repository as the pattern.

```python
"""One-paragraph description of the fixture and how it is used."""
import cadquery as cq
from fixture_gen.measure import approx, bbox, section, openings_at, thinnest_wall

NAME = "pin holder"
PARAMETERS = {  # every fit-critical size is a parameter with a range and unit
    "neck_diameter": {"value": 45.0, "min": 20, "max": 80, "unit": "mm",
                      "description": "Measured pin neck diameter"},
    "count": {"value": 4, "min": 1, "max": 8, "unit": ""},
}

def build(p):
    # return a Workplane/Shape, or {"part_name": Workplane, ...} for several parts
    ...

def checks(parts, p):
    # measure the BUILT geometry; return [(name, passed, detail), ...]
    ...
```

Rules:

- Units mm, Z up, the largest flat face on z = 0 (print orientation). Lay out
  multiple parts side by side with a gap so they print together.
- Each part must be **one solid**. Fuse features with `.union()`; let pockets
  and holes cut through or stop short of faces, never touch them exactly
  (overshoot cuts by 1 mm to avoid zero-thickness faces).
- Deterministic and local: only `cadquery`, `math` and `fixture_gen.measure`.
  No randomness, time, files or network.
- Fit clearances for FDM: 0.3–0.5 mm on a diameter for a slip fit,
  0.1–0.2 mm for a press fit. Minimum wall 2 mm, minimum floor 2 mm.
- Avoid overhangs steeper than 45° from vertical where you can (chamfer
  instead of fillet on downward edges). The print settings report remaining
  overhang area.
- `checks()` must **measure** the geometry, at least one check per
  fit-critical dimension plus the thinnest wall and the feature count. Use
  `section(shape, z)` to get openings (holes/slots, with diameters for circles)
  and `thinnest_wall(...)` at the heights that matter. A check that only
  compares a parameter to itself is not a check. With no checks, the build fails.

### Parameter file

```json
{"fixture_type": "custom", "script": "pin_stand.py",
 "parameters": {"neck_diameter": 44.5, "count": 4}, "material": "PLA"}
```

`script` is relative to the parameter file. Save it as `output/<slug>.input.json`,
generate to `output/<slug>.stl`. Multi-part fixtures also get
`<slug>.<part>.stl` for each part; the main STL contains all parts for the viewer.
Non-FDM materials also get `<slug>.step`.

Exit codes: 2 invalid parameter, 3 validation failed, 4 script error (load,
syntax, or exception in `build()`). On exit 4, fix the script yourself and
regenerate; tell the user only if it needs their input.

## Interaction rules

1. **Missing required value with no default → ask.** Tube racks: the tube's
   diameter when the tube is not in the tube table or not named. Custom
   fixtures: any dimension of the held or mating object the fit depends on.
   Ask; do not invent it. Never invent a value outside the tables above.
2. **Confirm before the first generation.** For a tube rack, show a short table
   of every parameter, marking which came from the user and which are defaults.
   For a custom fixture, also describe the concept in two or three sentences
   (how the object sits, how it goes in and out, number of parts), the
   material, and anything that cannot be done. Ask "Generate this?" One
   message, one question. If the user already said "just make it" or similar,
   generate without asking.
3. **Out-of-range requests.** Do not silently clamp. Tell the user the
   allowed range and propose the nearest valid value.
4. **After each generation, report:**
   - file path of the STL (and the viewer link),
   - parameters used (only the ones that differ from defaults, plus tube count and layout),
   - overall dimensions X × Y × Z mm,
   - any `ADJUSTED:` line from the generator,
   - validation result: PASS/FAIL, plus any WARNING.
5. **On a change request** ("make the walls thicker", "fit 24 tubes instead of
   12", "add a handle"): state what changes, as `parameter: old → new`, update
   the params file, regenerate, and report as in rule 4. For a custom fixture,
   a change that is not a parameter means editing the script: say what you
   changed in the geometry, keep the checks in step, and regenerate. Vague amounts ("thicker",
   "taller") → change by a sensible step (walls +1 mm, height +10 mm) and say so.
   Recompute nothing yourself; let the generator derive spacing (remove a
   user-forced `spacing` only if the user asks).
6. **On failure**, show the generator's error message verbatim, explain it in
   one sentence, and propose a fix. Exit 2 = invalid parameter, exit 3 =
   validation failed, exit 4 = custom script error (fix it yourself first).

## Files and workflow

Work in `output/` under the user's current directory unless they name another
directory. The workflow below uses the tube rack names; for a custom fixture use
`output/<slug>.input.json`, `output/<slug>.py` and `output/<slug>.stl` the same way.

1. Write the parameters to `output/rack.input.json`, e.g.

   ```json
   {"fixture_type": "tube_rack", "tube_diameter": 17, "rows": 4, "columns": 6, "handle": true}
   ```

   Include only values the user gave or confirmed; the generator fills defaults.

2. Generate: `"$SKILL_DIR/scripts/fixture.sh" generate output/rack.input.json output/rack.stl`.
   Every build writes four files next to the STL:
   `rack.stl`, `rack.params.json` (resolved parameters + validation, read by the viewer),
   `rack.print-settings.json`, `rack.validation.md`.

3. First generation only: start the live viewer in the background with
   `"$SKILL_DIR/scripts/fixture.sh" preview output` and give the user the URL it
   prints (`http://127.0.0.1:8765/viewer/index.html?stl=/files/rack.stl&watch=1`).
   On macOS you may `open` the URL. The viewer reloads by itself after each
   regeneration, so keep overwriting `output/rack.stl` during the session. If port
   8765 is taken, pass another port as the second argument. Without the server,
   the user can open `viewer/index.html` from the repository and pick
   `rack.stl` and `rack.params.json` with **Open files…**.

4. Changes: edit `output/rack.input.json`, regenerate to the same `output/rack.stl`.

5. Export (user says it is right): regenerate to a descriptive name, e.g.
   `output/rack-4x6-15ml-handle.stl`. The generator is deterministic, so this is
   the same model. Then report the four file paths, summarise the print settings
   (layer height, infill, wall count, supports, adhesion), and point to the
   validation checklist. Suggest printing one row as a fit test first.

## Out of scope

No powered mechanisms, electronics, or printer and robot control. No strength
or motion simulation. No cloud upload. Everything runs locally.
