"""Parametric tube rack model built with CadQuery.

Coordinate system: X runs along the columns, Y along the rows, Z is up.
The rack footprint is centred on the XY origin and sits on z = 0.

Geometry (all mm):
  * Body: a solid block of (base_thickness + rack_height) with one blind,
    flat-bottomed hole per tube. The web between holes and the outer wall
    are both wall_thickness wide when spacing is at its minimum.
  * Handle (optional): a grip tab on each X end, HANDLE_GRIP_WIDTH wide,
    HANDLE_THICKNESS thick, rising HANDLE_GRIP_HEIGHT above the rack top.
  * Drip tray (optional): a tray under the body whose outline is the rack
    footprint plus DRIP_TRAY_RIM on every side, DRIP_TRAY_DEPTH deep.

Handle and tray dimensions are version 1 design decisions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cadquery as cq

from .params import RackParams

HANDLE_GRIP_WIDTH = 20.0
HANDLE_GRIP_HEIGHT = 15.0
HANDLE_THICKNESS = 5.0
HANDLE_FILLET = 2.0

DRIP_TRAY_DEPTH = 5.0
DRIP_TRAY_RIM = 5.0
DRIP_TRAY_FLOOR = 2.0
DRIP_TRAY_WALL = 2.0

# Holes are cut slightly taller than needed so the cut never shares a face
# with the top of the block (avoids coplanar boolean artefacts).
_CUT_OVERSHOOT = 1.0


@dataclass
class RackModel:
    params: RackParams
    shape: cq.Shape
    body_length: float          # X extent of the rack body (excludes handles/tray)
    body_width: float           # Y extent of the rack body
    body_bottom_z: float        # z of the body underside (above the tray floor if any)
    top_z: float                # z of the rack top surface (tube openings)
    hole_centers: list[tuple[float, float]]
    handle_grip_width: float | None = None
    adjustments: list[str] = field(default_factory=list)

    @property
    def bounding_box(self) -> tuple[float, float, float]:
        bb = self.shape.BoundingBox()
        return (round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2))


def hole_centers(p: RackParams) -> list[tuple[float, float]]:
    """Hole centres, row-major from -X/-Y, centred on the origin."""
    pts = []
    for r in range(p.rows):
        for c in range(p.columns):
            x = (c - (p.columns - 1) / 2) * p.spacing
            y = (r - (p.rows - 1) / 2) * p.spacing
            pts.append((round(x, 6), round(y, 6)))
    return pts


def body_footprint(p: RackParams) -> tuple[float, float]:
    """(length along X, width along Y) of the rack body."""
    length = (p.columns - 1) * p.spacing + p.hole_diameter + 2 * p.wall_thickness
    width = (p.rows - 1) * p.spacing + p.hole_diameter + 2 * p.wall_thickness
    return round(length, 6), round(width, 6)


def build_rack(p: RackParams) -> RackModel:
    adjustments: list[str] = []
    length, width = body_footprint(p)
    body_h = p.base_thickness + p.rack_height
    z0 = DRIP_TRAY_FLOOR if p.drip_tray else 0.0
    top_z = z0 + body_h
    centers = hole_centers(p)

    body = cq.Workplane("XY").box(length, width, body_h, centered=(True, True, False)).translate((0, 0, z0))

    holes = (
        cq.Workplane("XY")
        .workplane(offset=z0 + p.base_thickness)
        .pushPoints(centers)
        .circle(p.hole_diameter / 2)
        .extrude(p.rack_height + _CUT_OVERSHOOT)
    )
    rack = body.cut(holes)

    if p.drip_tray:
        tray_l = length + 2 * DRIP_TRAY_RIM
        tray_w = width + 2 * DRIP_TRAY_RIM
        tray_h = DRIP_TRAY_FLOOR + DRIP_TRAY_DEPTH
        tray = cq.Workplane("XY").box(tray_l, tray_w, tray_h, centered=(True, True, False))
        pocket = (
            cq.Workplane("XY")
            .workplane(offset=DRIP_TRAY_FLOOR)
            .rect(tray_l - 2 * DRIP_TRAY_WALL, tray_w - 2 * DRIP_TRAY_WALL)
            .extrude(DRIP_TRAY_DEPTH + _CUT_OVERSHOOT)
        )
        rack = rack.union(tray.cut(pocket))

    grip_width = None
    if p.handle:
        grip_width = HANDLE_GRIP_WIDTH
        if width < HANDLE_GRIP_WIDTH:
            grip_width = round(width, 3)
            adjustments.append(
                f"handle grip width reduced from {HANDLE_GRIP_WIDTH:g} mm to {grip_width:g} mm "
                f"to match the rack width"
            )
        tab_h = top_z + HANDLE_GRIP_HEIGHT
        for sign in (1, -1):
            tab = (
                cq.Workplane("XY")
                .box(HANDLE_THICKNESS, grip_width, tab_h, centered=(True, True, False))
                .edges("|X and >Z")
                .fillet(min(HANDLE_FILLET, grip_width / 4))
                .translate((sign * (length / 2 + HANDLE_THICKNESS / 2), 0, 0))
            )
            rack = rack.union(tab)

    solid = rack.val()
    # .val() of a single-solid workplane is a Solid; after booleans it may be
    # a Compound wrapping one solid. Unwrap so callers get the solid itself.
    if isinstance(solid, cq.Compound) and len(solid.Solids()) == 1:
        solid = solid.Solids()[0]

    return RackModel(
        params=p,
        shape=solid,
        body_length=length,
        body_width=width,
        body_bottom_z=z0,
        top_z=top_z,
        hole_centers=centers,
        handle_grip_width=grip_width,
        adjustments=adjustments,
    )
