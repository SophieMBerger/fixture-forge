"""Microscope slide drying stand: a base with parallel slots that hold slides
upright on their long edge. Example of a custom fixture script."""

import cadquery as cq

from fixture_gen.measure import approx, bbox, section, thinnest_wall

NAME = "microscope slide drying stand"

PARAMETERS = {
    "slide_count": {"value": 10, "min": 1, "max": 25, "unit": "", "description": "Number of slots"},
    "slide_length": {"value": 76.0, "min": 70, "max": 80, "unit": "mm", "description": "Long edge of the slide (ISO 8037: 76)"},
    "slide_thickness": {"value": 1.0, "min": 0.8, "max": 1.5, "unit": "mm", "description": "Slide thickness"},
    "clearance": {"value": 0.4, "min": 0.2, "max": 1.0, "unit": "mm", "description": "Added to slot width and length"},
    "slot_depth": {"value": 8.0, "min": 5, "max": 15, "unit": "mm", "description": "How deep the slide edge sits"},
    "rib": {"value": 3.0, "min": 2, "max": 6, "unit": "mm", "description": "Material between slots"},
    "wall": {"value": 3.0, "min": 2, "max": 6, "unit": "mm", "description": "Outer wall"},
    "base": {"value": 3.0, "min": 2, "max": 8, "unit": "mm", "description": "Floor under the slots"},
}


def _slot_width(p):
    return p.slide_thickness + p.clearance


def _slot_length(p):
    return p.slide_length + p.clearance


def build(p):
    sw, sl = _slot_width(p), _slot_length(p)
    pitch = sw + p.rib
    length = sl + 2 * p.wall
    width = p.slide_count * sw + (p.slide_count - 1) * p.rib + 2 * p.wall
    height = p.base + p.slot_depth
    block = cq.Workplane("XY").box(length, width, height, centered=(True, True, False))
    ys = [(i - (p.slide_count - 1) / 2) * pitch for i in range(p.slide_count)]
    slots = (cq.Workplane("XY").workplane(offset=p.base)
             .pushPoints([(0, y) for y in ys]).rect(sl, sw).extrude(p.slot_depth + 1))
    return block.cut(slots)


def checks(parts, p):
    shape = parts["part"]
    _, _, h = bbox(shape)
    mid = section(shape, p.base + p.slot_depth / 2)
    floor = section(shape, p.base / 2)
    results = []
    slots = mid[0].openings if len(mid) == 1 else []
    results.append(("Slot count", len(slots) == p.slide_count,
                    f"{len(slots)} slots, expected {p.slide_count}"))
    widths = sorted({o.width_y for o in slots})
    lengths = sorted({o.width_x for o in slots})
    results.append(("Slots fit the slide (width)", bool(widths) and all(approx(w, _slot_width(p)) for w in widths),
                    f"slot width {widths} mm for a {p.slide_thickness:g} mm slide + {p.clearance:g} mm"))
    results.append(("Slots fit the slide (length)", bool(lengths) and all(approx(x, _slot_length(p)) for x in lengths),
                    f"slot length {lengths} mm for a {p.slide_length:g} mm slide + {p.clearance:g} mm"))
    wall = thinnest_wall(mid[0]) if mid else 0
    results.append(("Walls and ribs >= 2 mm", wall >= 2 - 0.01, f"thinnest wall {wall:g} mm"))
    results.append(("Solid floor under slots", len(floor) == 1 and not floor[0].openings and approx(h - p.slot_depth, p.base),
                    f"floor {h - p.slot_depth:g} mm"))
    return results
