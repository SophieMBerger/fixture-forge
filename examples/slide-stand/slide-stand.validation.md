# Validation checklist: microscope slide drying stand

Overall result: **PASS**

Material: PETG
Overall size: 82.4 x 47 x 11 mm (X x Y x Z)
Parts: part
Fixture script: `slide_stand.py` (sha256 e10941c2a589)

| Check | Result | Detail |
| --- | --- | --- |
| Model is a single solid | PASS | 1 solid(s) found |
| Model has no self-intersections | PASS | OpenCascade BRepCheck: no self-intersections or invalid faces |
| Model is manifold (watertight) | PASS | 172 triangles, every edge shared by exactly two faces, volume 34.0 cm^3 |
| Slot count | PASS | 10 slots, expected 10 |
| Slots fit the slide (width) | PASS | slot width [1.4] mm for a 1 mm slide + 0.4 mm |
| Slots fit the slide (length) | PASS | slot length [76.4] mm for a 76 mm slide + 0.4 mm |
| Walls and ribs >= 2 mm | PASS | thinnest wall 3 mm |
| Solid floor under slots | PASS | floor 3 mm |

## Parameters used

| Parameter | Value | Unit |
| --- | --- | --- |
| slide_count | 10 |  |
| slide_length | 76 | mm |
| slide_thickness | 1 | mm |
| clearance | 0.4 | mm |
| slot_depth | 8 | mm |
| rib | 3 | mm |
| wall | 3 | mm |
| base | 3 | mm |

## Not checked automatically

- Strength under load, and fit to the real object (only the scripted dimension checks above).
- Moving behaviour of multi-part assemblies (no motion or collision simulation).
