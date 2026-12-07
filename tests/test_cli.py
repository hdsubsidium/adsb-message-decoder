"""Tests for the command line interface."""

import json

import pytest

from adsb_decoder.cli import main


def test_default_run_decodes_the_bundled_sample(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "resolved-before" not in out
    assert "KLM1023" in out
    assert "38000 ft" in out
    assert out.rstrip().endswith("0 problem(s)")


def test_json_output_is_machine_readable(capsys):
    assert main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["source"].startswith("bundled")
    kinds = {message["kind"] for message in payload["messages"]}
    assert {"identification", "airborne_position", "airborne_velocity"} <= kinds
    assert payload["fixes"]


def test_reference_position_enables_local_and_surface_fixes(capsys):
    assert main(["--ref", "51.990,4.375", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    methods = {fix["method"] for fix in payload["fixes"]}
    assert {"global", "local"} <= methods
    assert any(fix["surface"] for fix in payload["fixes"])


def test_strict_mode_fails_on_a_broken_frame(tmp_path, capsys):
    broken = tmp_path / "broken.txt"
    broken.write_text("8D4840D6202CC371C32CE0576098\n8D4CA251204994B1C36E60A5343D\n", encoding="utf-8")
    assert main([str(broken), "--strict"]) == 1
    assert "parity FAILED" in capsys.readouterr().out


def test_non_strict_mode_accepts_a_broken_frame(tmp_path, capsys):
    broken = tmp_path / "broken.txt"
    broken.write_text("8D4CA251204994B1C36E60A5343D\n", encoding="utf-8")
    assert main([str(broken)]) == 0
    capsys.readouterr()


def test_missing_input_file_is_a_usage_error(tmp_path, capsys):
    assert main([str(tmp_path / "nope.txt")]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_malformed_reference_is_rejected(capsys):
    assert main(["--ref", "north,4.3"]) == 2
    assert "--ref" in capsys.readouterr().err


def test_empty_reference_is_rejected(capsys):
    assert main(["--ref", ""]) == 2
    assert "--ref" in capsys.readouterr().err


def test_binary_input_file_is_a_usage_error(tmp_path, capsys):
    bad = tmp_path / "binary.dat"
    bad.write_bytes(b"\xff\xfe\x00\x01")
    assert main([str(bad)]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_quiet_mode_prints_only_the_summary(capsys):
    assert main(["--quiet"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1
    assert out[0].startswith("Summary:")


def test_nonfinite_timestamp_never_reaches_json(tmp_path, capsys):
    path = tmp_path / "nan.txt"
    path.write_text("nan 8D4840D6202CC371C32CE0576098\n", encoding="utf-8")
    assert main([str(path), "--json"]) == 0
    output = capsys.readouterr().out
    assert "NaN" not in output and "Infinity" not in output
    payload = json.loads(output)
    assert payload["messages"][0]["timestamp"] is None
    assert "df" not in payload["messages"][0]
    assert "finite" in payload["messages"][0]["error"]


@pytest.mark.parametrize("argv", [["--help"]])
def test_help_exits_cleanly(argv, capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(argv)
    assert excinfo.value.code == 0
    assert "usage:" in capsys.readouterr().out
