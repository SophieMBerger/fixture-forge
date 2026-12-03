import pytest

from fixture_gen.params import PARAM_SPECS, ParameterError, resolve_params


def test_defaults():
    p, adjustments = resolve_params({})
    assert (p.tube_diameter, p.rows, p.columns) == (17.0, 4, 6)
    assert (p.hole_clearance, p.wall_thickness, p.base_thickness, p.rack_height) == (0.5, 3.0, 3.0, 40.0)
    assert p.handle is False and p.drip_tray is False
    assert adjustments == []


@pytest.mark.parametrize(
    "name",
    [n for n, s in PARAM_SPECS.items() if s.minimum is not None],
)
def test_below_range_rejected(name):
    spec = PARAM_SPECS[name]
    value = spec.minimum - (1 if spec.kind is int else 0.1)
    with pytest.raises(ParameterError) as exc:
        resolve_params({name: value})
    assert name in str(exc.value) and "outside the allowed range" in str(exc.value)


@pytest.mark.parametrize(
    "name",
    [n for n, s in PARAM_SPECS.items() if s.maximum is not None],
)
def test_above_range_rejected(name):
    spec = PARAM_SPECS[name]
    value = spec.maximum + (1 if spec.kind is int else 0.1)
    with pytest.raises(ParameterError) as exc:
        resolve_params({name: value})
    assert name in str(exc.value)


@pytest.mark.parametrize("name", [n for n, s in PARAM_SPECS.items() if s.minimum is not None])
def test_range_bounds_accepted(name):
    spec = PARAM_SPECS[name]
    resolve_params({name: spec.minimum})
    resolve_params({name: spec.maximum})


@pytest.mark.parametrize(
    "raw, fragment",
    [
        ({"rows": 4.5}, "whole number"),
        ({"rows": "4"}, "must be a number"),
        ({"tube_diameter": True}, "must be a number"),
        ({"tube_diameter": float("nan")}, "finite"),
        ({"handle": "yes"}, "true or false"),
        ({"handle": 1}, "true or false"),
        ({"colour": "red"}, "unknown parameter 'colour'"),
        ({"fixture_type": "vial_rack"}, "not supported"),
    ],
)
def test_bad_types_rejected(raw, fragment):
    with pytest.raises(ParameterError) as exc:
        resolve_params(raw)
    assert fragment in str(exc.value)


def test_all_problems_reported_together():
    with pytest.raises(ParameterError) as exc:
        resolve_params({"tube_diameter": 5, "rows": 13, "wall_thickness": 1})
    assert len(exc.value.problems) == 3


def test_integral_float_accepted_for_int():
    p, _ = resolve_params({"rows": 4.0})
    assert p.rows == 4 and isinstance(p.rows, int)


def test_hole_diameter_is_tube_plus_clearance():
    p, _ = resolve_params({"tube_diameter": 11.3, "hole_clearance": 0.4})
    assert p.hole_diameter == pytest.approx(11.7)
