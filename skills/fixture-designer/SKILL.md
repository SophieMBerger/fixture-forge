---
name: fixture-designer
description: Design printable laboratory fixtures from a plain-language description, preview them in a live 3D viewer, and export a validated STL with print settings. Version 1 supports tube racks only. Use when the user asks for a tube rack, test-tube holder, or a 3D-printable lab rack or fixture.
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

## Fixture types (version 1)

Only `tube_rack`: a block with a grid of blind holes that holds tubes upright.
If the user asks for any other fixture (vial rack, SPE holder, gripper fingers,
anything else), say it is not supported in version 1 and offer a tube rack if it
fits their need. Do not approximate another fixture with the tube rack without
saying so.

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

## Interaction rules

1. **Missing required value with no default → ask.** The only value with no
   usable default is the tube's diameter when the user names a tube that is not
   in the tube table, or names no tube at all and gives no diameter. Ask; do not invent it.
   Everything else has a default. Never invent a value outside the table above.
2. **Confirm before the first generation.** Show a short table of every
   parameter you will use, marking which came from the user and which are
   defaults, and ask "Generate this?" One message, one question. If the user
   already said "just make it" or similar, generate without asking.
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
   the params file, regenerate, and report as in rule 4. Vague amounts ("thicker",
   "taller") → change by a sensible step (walls +1 mm, height +10 mm) and say so.
   Recompute nothing yourself; let the generator derive spacing (remove a
   user-forced `spacing` only if the user asks).
6. **On failure**, show the generator's error message verbatim, explain it in
   one sentence, and propose a fix. Exit 2 = invalid parameter, exit 3 =
   validation failed.

## Files and workflow

Work in `output/` under the user's current directory unless they name another
directory.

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

No other fixture types, no printer or robot control, no cloud upload. Everything
runs locally.
