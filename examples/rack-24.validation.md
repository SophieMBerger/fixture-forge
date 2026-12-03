# Validation checklist: tube rack

Overall result: **PASS**

Overall size: 136 x 85 x 58 mm (X x Y x Z)
Layout: 4 rows x 6 columns = 24 tubes

| Check | Result | Detail |
| --- | --- | --- |
| Model is a single solid | PASS | 1 solid(s) found |
| Model has no self-intersections | PASS | OpenCascade BRepCheck: no self-intersections or invalid faces |
| Model is manifold (watertight) | PASS | 12660 triangles, every edge shared by exactly two faces, volume 241.3 cm^3 |
| Tube holes fit tube diameter plus clearance | PASS | 24 holes, actual diameter 17.5 mm = tube 17 mm + clearance 0.5 mm; depth 40 mm |
| Spacing meets the minimum | PASS | actual spacing 20.5 mm, minimum 20.5 mm |
| Wall thickness meets the minimum | PASS | thinnest wall 3 mm, minimum 2 mm |
| Base thickness meets the minimum | PASS | actual base 3 mm, minimum 2 mm |
| Stability | PASS | height 43 mm <= smaller base dimension 85 mm |

## Adjustments made by the generator

- None

## Parameters used

| Parameter | Value |
| --- | --- |
| tube_diameter | 17 |
| rows | 4 |
| columns | 6 |
| hole_clearance | 0.5 |
| wall_thickness | 3 |
| base_thickness | 3 |
| rack_height | 40 |
| spacing | 20.5 |
| handle | true |
| drip_tray | false |
