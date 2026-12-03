import json
import textwrap
from pathlib import Path

import pytest

from fixture_gen.cli import EXIT_OK, EXIT_PARAMS, EXIT_SCRIPT, EXIT_VALIDATION, main
from fixture_gen.custom_report import overhang_area
from fixture_gen.measure import section, thinnest_wall
from fixture_gen.mesh import mesh_from_shape, read_stl
from fixture_gen.params import resolve_params
from fixture_gen.rack import build_rack
from fixture_gen.validate import check_manifold

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "slide-stand"

BLOCK_SCRIPT = """
import cadquery as cq
NAME = "test block"
PARAMETERS = {
    "size": {"value": 20.0, "min": 10, "max": 50, "unit": "mm"},
    "count": {"value": 1, "min": 1, "max": 3, "unit": ""},
    "label": {"value": "a", "choices": ["a", "b"]},
}
def build(p):
    return cq.Workplane("XY").box(p.size, p.size, p.size, centered=(True, True, False))
def checks(parts, p):
    bb = parts["part"].BoundingBox()
    return [("Edge length", abs(bb.xlen - p.size) < 0.01, f"{bb.xlen:g} mm")]
"""


def make_fixture(tmp_path, script: str, params: dict | None = None, material: str | None = None) -> Path:
    (tmp_path / "fx.py").write_text(textwrap.dedent(script))
    raw = {"fixture_type": "custom", "script": "fx.py", "parameters": params or {}}
    if material:
        raw["material"] = material
    path = tmp_path / "fx.json"
    path.write_text(json.dumps(raw))
    return path


def run(params_path: Path, out: Path) -> int:
    return main(["--params", str(params_path), "--out", str(out)])


# --- the committed example ----------------------------------------------------

def test_slide_stand_example_builds_and_matches_committed(tmp_path):
    out = tmp_path / "slide-stand.stl"
    assert run(EXAMPLE / "slide-stand.json", out) == EXIT_OK
    assert out.read_bytes() == (EXAMPLE / "slide-stand.stl").read_bytes()
    summary = json.loads((tmp_path / "slide-stand.params.json").read_text())
    names = [c["name"] for c in summary["validation"]["checks"]]
    assert "Slot count" in names and "Slots fit the slide (width)" in names
    assert check_manifold(read_stl(out)).passed


def test_slide_stand_parameter_override(tmp_path):
    raw = json.loads((EXAMPLE / "slide-stand.json").read_text())
    raw["parameters"]["slide_count"] = 4
    raw["script"] = str(EXAMPLE / "slide_stand.py")
    p = tmp_path / "p.json"
    p.write_text(json.dumps(raw))
    assert run(p, tmp_path / "s.stl") == EXIT_OK
    assert "4 slots, expected 4" in (tmp_path / "s.validation.md").read_text()


# --- generic validation and outputs ---------------------------------------------

def test_simple_custom_fixture(tmp_path):
    assert run(make_fixture(tmp_path, BLOCK_SCRIPT, {"size": 30}), tmp_path / "o.stl") == EXIT_OK
    settings = json.loads((tmp_path / "o.print-settings.json").read_text())
    assert settings["process"] == "FDM" and settings["supports"] is False
    assert not (tmp_path / "o.step").exists()


def test_custom_is_deterministic(tmp_path):
    p = make_fixture(tmp_path, BLOCK_SCRIPT)
    run(p, tmp_path / "a.stl")
    run(p, tmp_path / "b.stl")
    assert (tmp_path / "a.stl").read_bytes() == (tmp_path / "b.stl").read_bytes()


def test_multi_part_writes_each_part(tmp_path):
    script = """
    import cadquery as cq
    PARAMETERS = {"gap": {"value": 10.0, "min": 5, "max": 20}}
    def build(p):
        a = cq.Workplane("XY").box(20, 20, 10, centered=(True, True, False))
        return {"jaw_left": a, "jaw_right": a.translate((20 + p.gap, 0, 0))}
    def checks(parts, p):
        gap = parts["jaw_right"].BoundingBox().xmin - parts["jaw_left"].BoundingBox().xmax
        return [("Gap between jaws", abs(gap - p.gap) < 0.01, f"{gap:g} mm")]
    """
    assert run(make_fixture(tmp_path, script), tmp_path / "g.stl") == EXIT_OK
    for name in ("g.stl", "g.jaw_left.stl", "g.jaw_right.stl"):
        assert (tmp_path / name).exists()
    assert check_manifold(read_stl(tmp_path / "g.jaw_left.stl")).passed
    left = read_stl(tmp_path / "g.jaw_left.stl")
    combined = read_stl(tmp_path / "g.stl")
    assert len(combined.triangles) == 2 * len(left.triangles)
    checklist = (tmp_path / "g.validation.md").read_text()
    assert "[jaw_left] Model is a single solid | PASS" in checklist


def test_non_fdm_material_writes_step_and_no_print_settings(tmp_path):
    assert run(make_fixture(tmp_path, BLOCK_SCRIPT, material="steel"), tmp_path / "s.stl") == EXIT_OK
    assert (tmp_path / "s.step").read_text().startswith("ISO-10303-21")
    settings = json.loads((tmp_path / "s.print-settings.json").read_text())
    assert settings["fdm_settings_applicable"] is False
    assert "Material-specific checks | WARNING" in (tmp_path / "s.validation.md").read_text()


# --- failures ---------------------------------------------------------------------

def test_failing_script_check_blocks_stl(tmp_path, capsys):
    script = BLOCK_SCRIPT.replace('abs(bb.xlen - p.size) < 0.01', 'False')
    assert run(make_fixture(tmp_path, script), tmp_path / "f.stl") == EXIT_VALIDATION
    assert "Edge length" in capsys.readouterr().err
    assert not (tmp_path / "f.stl").exists()


def test_no_checks_fails_validation(tmp_path):
    script = BLOCK_SCRIPT.split("def checks")[0] + "def checks(parts, p):\n    return []\n"
    assert run(make_fixture(tmp_path, script), tmp_path / "n.stl") == EXIT_VALIDATION
    assert "Fixture dimensions checked | FAIL" in (tmp_path / "n.validation.md").read_text()


def test_two_solids_in_one_part_fails(tmp_path):
    script = """
    import cadquery as cq
    PARAMETERS = {}
    def build(p):
        a = cq.Workplane("XY").box(10, 10, 10)
        return a.union(cq.Workplane("XY").box(10, 10, 10).translate((30, 0, 0)))
    def checks(parts, p):
        return [("ok", True, "")]
    """
    assert run(make_fixture(tmp_path, script), tmp_path / "t.stl") == EXIT_VALIDATION
    assert "Model is a single solid | FAIL" in (tmp_path / "t.validation.md").read_text()


@pytest.mark.parametrize("script, fragment", [
    ("raise ImportError('boom')", "failed to load"),
    ("PARAMETERS = {}\ndef checks(parts, p): return []", "must define build"),
    ("PARAMETERS = {}\ndef build(p): raise ValueError('bad')\ndef checks(parts, p): return []", "build() failed"),
    ("PARAMETERS = {}\ndef build(p): return 42\ndef checks(parts, p): return []", "expected a CadQuery"),
])
def test_script_errors_exit_4(tmp_path, capsys, script, fragment):
    assert run(make_fixture(tmp_path, script), tmp_path / "e.stl") == EXIT_SCRIPT
    assert fragment in capsys.readouterr().err


def test_missing_script_exit_4(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"fixture_type": "custom", "script": "nope.py"}))
    assert run(p, tmp_path / "x.stl") == EXIT_SCRIPT


@pytest.mark.parametrize("params, fragment", [
    ({"size": 5}, "outside the allowed range 10 to 50"),
    ({"count": 1.5}, "whole number"),
    ({"label": "z"}, "must be one of"),
    ({"colour": 1}, "unknown parameter 'colour'"),
])
def test_custom_parameter_errors_exit_2(tmp_path, capsys, params, fragment):
    assert run(make_fixture(tmp_path, BLOCK_SCRIPT, params), tmp_path / "x.stl") == EXIT_PARAMS
    assert fragment in capsys.readouterr().err


def test_unknown_fixture_type_rejected():
    from fixture_gen.params import ParameterError
    with pytest.raises(ParameterError, match="'tube_rack' and 'custom'"):
        resolve_params({"fixture_type": "juggler"})


# --- measurement helpers and support analysis ---------------------------------------

def test_measure_helpers_on_tube_rack():
    params, _ = resolve_params({"rows": 2, "columns": 3, "wall_thickness": 2.5})
    shape = build_rack(params).shape
    (sec,) = section(shape, 20)
    assert len(sec.openings) == 6
    assert {o.diameter for o in sec.openings} == {17.5}
    assert thinnest_wall(sec) == pytest.approx(2.5)


def test_overhang_detection():
    import cadquery as cq
    block = cq.Workplane("XY").box(20, 20, 20, centered=(True, True, False)).val()
    tee = (cq.Workplane("XY").box(10, 10, 20, centered=(True, True, False))
           .union(cq.Workplane("XY").box(40, 10, 5, centered=(True, True, False)).translate((0, 0, 20)))).val()
    assert overhang_area(mesh_from_shape(block)) == 0
    assert overhang_area(mesh_from_shape(tee)) == pytest.approx(300, rel=0.01)
