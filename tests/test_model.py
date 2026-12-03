import itertools

import cadquery as cq
import pytest

from fixture_gen.mesh import Mesh, mesh_from_shape
from fixture_gen.params import resolve_params
from fixture_gen.rack import RackModel, build_rack
from fixture_gen.validate import (
    check_holes,
    check_manifold,
    check_single_solid,
    check_spacing,
    check_stability,
    check_wall_thickness,
    measure_holes,
    validate,
)


def make(**raw) -> RackModel:
    params, _ = resolve_params(raw)
    return build_rack(params)


@pytest.fixture(scope="module")
def rack_24():
    return make(rows=4, columns=6, tube_diameter=17, handle=True)


# --- acceptance example: 24 x 15 mL tubes, 4 by 6, with a handle ---------------

def test_24_tube_rack_layout(rack_24):
    holes = measure_holes(rack_24)
    assert len(holes) == 24
    assert len({round(y, 3) for _, y, _ in holes}) == 4   # rows
    assert len({round(x, 3) for x, _, _ in holes}) == 6   # columns
    assert {d for _, _, d in holes} == {17.5}


def test_24_tube_rack_passes_validation(rack_24):
    report = validate(rack_24, mesh_from_shape(rack_24.shape))
    assert report.passed, [c.detail for c in report.failed]
    assert report.warnings == []


def test_overall_dimensions(rack_24):
    # body 5*20.5 + 17.5 + 2*3 = 126, plus two 5 mm handle tabs
    assert rack_24.bounding_box == (136.0, 85.0, 43.0 + 15.0)


# --- validity across feature combinations --------------------------------------

@pytest.mark.parametrize("handle, drip_tray", list(itertools.product([False, True], repeat=2)))
def test_single_manifold_solid_all_options(handle, drip_tray):
    m = make(rows=2, columns=3, handle=handle, drip_tray=drip_tray)
    assert check_single_solid(m.shape).passed
    assert m.shape.isValid()
    assert check_manifold(mesh_from_shape(m.shape), m.shape.Volume()).passed
    assert check_holes(m).passed


@pytest.mark.parametrize(
    "raw",
    [
        dict(rows=1, columns=1, tube_diameter=10, wall_thickness=2, handle=True, drip_tray=True),
        dict(rows=12, columns=12, tube_diameter=10, hole_clearance=0.2, wall_thickness=2, base_thickness=2),
        dict(rows=3, columns=2, tube_diameter=50, hole_clearance=2, wall_thickness=6, rack_height=120,
             base_thickness=8, handle=True, drip_tray=True),
    ],
)
def test_extremes_pass_validation(raw):
    m = make(**raw)
    assert validate(m, mesh_from_shape(m.shape)).passed


def test_drip_tray_footprint_adds_rim():
    plain = make(rows=2, columns=2)
    tray = make(rows=2, columns=2, drip_tray=True)
    px, py, _ = plain.bounding_box
    tx, ty, _ = tray.bounding_box
    assert (tx - px, ty - py) == (10.0, 10.0)


def test_handle_rises_above_top():
    m = make(rows=2, columns=2, handle=True)
    assert m.bounding_box[2] == pytest.approx(m.top_z + 15)


def test_narrow_rack_shrinks_handle_and_reports():
    m = make(rows=1, columns=2, tube_diameter=10, wall_thickness=2, handle=True)
    assert m.handle_grip_width == pytest.approx(14.5)
    assert any("handle grip width reduced" in a for a in m.adjustments)


def test_build_is_deterministic():
    a = mesh_from_shape(make(rows=2, columns=3, handle=True).shape)
    b = mesh_from_shape(make(rows=2, columns=3, handle=True).shape)
    assert a.vertices == b.vertices and a.triangles == b.triangles


# --- each validation rule detects a failure -----------------------------------

def test_single_solid_check_fails_on_two_solids():
    two = cq.Workplane("XY").box(10, 10, 10).union(
        cq.Workplane("XY").box(10, 10, 10).translate((30, 0, 0))
    ).val()
    assert len(two.Solids()) == 2
    assert not check_single_solid(two).passed


def test_manifold_check_fails_on_open_mesh():
    m = make(rows=1, columns=1)
    mesh = mesh_from_shape(m.shape)
    holed = Mesh(mesh.vertices, mesh.triangles[1:])
    check = check_manifold(holed)
    assert not check.passed and "open edge" in check.detail


def test_manifold_check_fails_on_flipped_face():
    m = make(rows=1, columns=1)
    mesh = mesh_from_shape(m.shape)
    a, b, c = mesh.triangles[0]
    flipped = Mesh(mesh.vertices, [(a, c, b)] + mesh.triangles[1:])
    assert not check_manifold(flipped).passed


def test_hole_check_fails_when_hole_count_wrong():
    m = make(rows=2, columns=2)
    params_3x2, _ = resolve_params({"rows": 3, "columns": 2})
    m.params = params_3x2  # geometry has 4 holes, params claim 6
    assert not check_holes(m).passed


def test_hole_check_fails_when_diameter_wrong():
    m = make(rows=2, columns=2, hole_clearance=0.5)
    params_tight, _ = resolve_params({"rows": 2, "columns": 2, "hole_clearance": 1.0})
    m.params = params_tight
    check = check_holes(m)
    assert not check.passed and "17.5" in check.detail


def test_spacing_check_fails_when_geometry_too_tight():
    m = make(rows=2, columns=2, wall_thickness=2)  # built at spacing 19.5
    params_wide, _ = resolve_params({"rows": 2, "columns": 2, "wall_thickness": 4})
    m.params = params_wide  # minimum is now 21.5
    check = check_spacing(m)
    assert not check.passed and "19.5" in check.detail


def test_wall_check_reports_actual_thickness():
    m = make(rows=2, columns=2, wall_thickness=2.5)
    check = check_wall_thickness(m)
    assert check.passed and "2.5 mm" in check.detail


def test_stability_warns_when_top_heavy():
    m = make(rows=1, columns=2, rack_height=60)  # 63 mm tall, 23.5 mm wide
    check = check_stability(m)
    assert check.warning and "TOP-HEAVY" in check.detail
    report = validate(m, mesh_from_shape(m.shape))
    assert report.passed  # a warning does not fail the build


def test_stability_ok_for_squat_rack():
    assert not check_stability(make(rows=4, columns=6)).warning
