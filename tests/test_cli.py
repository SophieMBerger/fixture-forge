import json
from pathlib import Path

import pytest

from fixture_gen.cli import EXIT_INPUT, EXIT_OK, EXIT_PARAMS, EXIT_VALIDATION, main
from fixture_gen.generate import build
from fixture_gen.mesh import read_stl
from fixture_gen.validate import check_manifold

ROOT = Path(__file__).resolve().parent.parent


def write_params(tmp_path, data) -> Path:
    path = tmp_path / "params.json"
    path.write_text(json.dumps(data))
    return path


def test_example_builds_all_outputs(tmp_path):
    out = tmp_path / "rack.stl"
    assert main(["--params", str(ROOT / "examples" / "rack-24.json"), "--out", str(out)]) == EXIT_OK
    for name in ("rack.stl", "rack.params.json", "rack.print-settings.json", "rack.validation.md"):
        assert (tmp_path / name).exists(), name

    # The STL on disk (not just the in-memory mesh) is watertight.
    assert check_manifold(read_stl(out)).passed

    settings = json.loads((tmp_path / "rack.print-settings.json").read_text())
    for key in ("layer_height_mm", "infill_percent", "wall_count", "supports"):
        assert key in settings

    checklist = (tmp_path / "rack.validation.md").read_text()
    for line in ("Model is a single solid | PASS", "Model is manifold (watertight) | PASS",
                 "Tube holes fit", "Spacing meets the minimum | PASS",
                 "Wall thickness meets the minimum | PASS", "Stability"):
        assert line in checklist

    summary = json.loads((tmp_path / "rack.params.json").read_text())
    assert summary["derived"]["tube_count"] == 24
    assert summary["parameters"]["handle"] is True


def test_committed_example_stl_matches_generator(tmp_path):
    out = tmp_path / "rack-24.stl"
    main(["--params", str(ROOT / "examples" / "rack-24.json"), "--out", str(out)])
    assert out.read_bytes() == (ROOT / "examples" / "rack-24.stl").read_bytes()


def test_same_params_same_bytes(tmp_path):
    params = write_params(tmp_path, {"rows": 2, "columns": 3, "drip_tray": True})
    main(["--params", str(params), "--out", str(tmp_path / "a.stl")])
    main(["--params", str(params), "--out", str(tmp_path / "b.stl")])
    assert (tmp_path / "a.stl").read_bytes() == (tmp_path / "b.stl").read_bytes()


def test_invalid_params_exit_code_and_message(tmp_path, capsys):
    params = write_params(tmp_path, {"tube_diameter": 60, "rows": 0})
    assert main(["--params", str(params), "--out", str(tmp_path / "r.stl")]) == EXIT_PARAMS
    err = capsys.readouterr().err
    assert "tube_diameter = 60 is outside the allowed range 10 to 50" in err
    assert "rows = 0" in err
    assert not (tmp_path / "r.stl").exists()


def test_spacing_adjustment_reported(tmp_path, capsys):
    params = write_params(tmp_path, {"rows": 2, "columns": 2, "spacing": 10})
    assert main(["--params", str(params), "--out", str(tmp_path / "r.stl")]) == EXIT_OK
    assert "ADJUSTED: spacing increased from 10 mm" in capsys.readouterr().out


def test_missing_and_malformed_files(tmp_path):
    assert main(["--params", str(tmp_path / "nope.json"), "--out", str(tmp_path / "r.stl")]) == EXIT_INPUT
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert main(["--params", str(bad), "--out", str(tmp_path / "r.stl")]) == EXIT_INPUT


def test_validation_failure_exits_nonzero_and_names_check(tmp_path, monkeypatch, capsys):
    import fixture_gen.generate as gen
    from fixture_gen.validate import Check, ValidationReport

    def failing_validate(model, mesh):
        return ValidationReport([Check("Model is manifold (watertight)", False, "3 open edge(s)")])

    monkeypatch.setattr(gen, "validate", failing_validate)
    params = write_params(tmp_path, {"rows": 1, "columns": 1})
    assert main(["--params", str(params), "--out", str(tmp_path / "r.stl")]) == EXIT_VALIDATION
    err = capsys.readouterr().err
    assert "Model is manifold (watertight)" in err and "3 open edge(s)" in err
    assert not (tmp_path / "r.stl").exists()
    assert (tmp_path / "r.validation.md").exists()


def test_build_api_returns_summary(tmp_path):
    result = build({"rows": 3, "columns": 4}, tmp_path / "x.stl")
    assert result.summary["derived"]["tube_count"] == 12
    assert result.summary["validation"]["passed"] is True
