import pytest

from fixture_gen.params import ParameterError, resolve_params


def test_default_spacing_is_minimum():
    p, adjustments = resolve_params({"tube_diameter": 17, "hole_clearance": 0.5, "wall_thickness": 3})
    assert p.spacing == pytest.approx(20.5)
    assert adjustments == []


def test_spacing_below_minimum_is_raised_and_reported():
    p, adjustments = resolve_params({"spacing": 12})
    assert p.spacing == pytest.approx(20.5)
    assert len(adjustments) == 1
    assert "spacing increased from 12 mm to the minimum 20.5 mm" in adjustments[0]


def test_spacing_at_or_above_minimum_kept():
    for value in (20.5, 25):
        p, adjustments = resolve_params({"spacing": value})
        assert p.spacing == value
        assert adjustments == []


def test_spacing_minimum_tracks_other_parameters():
    p, _ = resolve_params({"tube_diameter": 30, "hole_clearance": 1, "wall_thickness": 5})
    assert p.spacing == pytest.approx(36)


def test_spacing_above_maximum_rejected():
    with pytest.raises(ParameterError):
        resolve_params({"spacing": 150})
