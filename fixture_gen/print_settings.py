"""Recommended FDM print settings for a generated rack.

Values assume a 0.4 mm nozzle and PLA or PETG. They are version 1 design
decisions, not measured values; adjust them after a print test.
"""

from __future__ import annotations

import math
from typing import Any

from .rack import RackModel
from .validate import ValidationReport

NOZZLE_DIAMETER = 0.4
EXTRUSION_WIDTH = 0.45
TYPICAL_BED_SIZE = 220.0  # mm, common desktop printer bed


def recommend(model: RackModel, report: ValidationReport) -> dict[str, Any]:
    p = model.params
    bx, by, bz = model.bounding_box

    # The web between two holes is printed as perimeters from both sides;
    # enough perimeters to fill it solid makes the thinnest walls strongest.
    wall_count = max(2, min(5, math.ceil(p.wall_thickness / (2 * EXTRUSION_WIDTH))))

    layer_height = 0.2
    top_heavy = any(c.name == "Stability" and c.warning for c in report.checks)
    notes = [
        "Print with the base flat on the build plate and the tube openings facing up.",
        "No supports are needed: holes are vertical and blind, handle tabs are vertical, "
        "and the drip tray is open at the top.",
        f"Holes are {p.hole_diameter:g} mm for {p.tube_diameter:g} mm tubes. Print one row first "
        "as a fit test; if tubes bind, raise hole_clearance by 0.2 mm and regenerate.",
    ]
    if top_heavy:
        notes.append("Rack is top-heavy: a brim helps bed adhesion during the print.")
    if max(bx, by) > TYPICAL_BED_SIZE:
        notes.append(
            f"Footprint {bx:g} x {by:g} mm is larger than a typical {TYPICAL_BED_SIZE:g} mm bed. "
            "Check your printer's build volume or reduce rows/columns."
        )

    return {
        "fixture_type": "tube_rack",
        "assumptions": {"nozzle_diameter_mm": NOZZLE_DIAMETER, "materials": ["PLA", "PETG"]},
        "orientation": "base down, openings up",
        "layer_height_mm": layer_height,
        "first_layer_height_mm": 0.2,
        "infill_percent": 20,
        "infill_pattern": "gyroid",
        "wall_count": wall_count,
        "top_layers": 4,
        "bottom_layers": max(4, math.ceil(p.base_thickness / layer_height / 2)),
        "supports": False,
        "adhesion": "brim" if top_heavy else "none",
        "overall_size_mm": {"x": bx, "y": by, "z": bz},
        "material_notes": "PETG has better chemical and heat resistance than PLA. "
                          "Neither standard PLA nor PETG is autoclavable.",
        "notes": notes,
    }
