"""Tests for human-readable rendering."""

from adsb_decoder.inputfile import parse_records
from adsb_decoder.render import render_report
from adsb_decoder.resolve import resolve_positions

SAMPLE = """\
1457996400.0 8D4840D6202CC371C32CE0576098
1457996404.0 8D40621D58C382D690C8AC2863A7
1457996402.0 8D40621D58C386435CC412692AD6
2000171806A983
oops
"""


def test_report_has_one_block_per_frame_plus_a_summary():
    records = parse_records(SAMPLE)
    report = render_report(records, resolve_positions(records), source="unit test")
    assert "DF 17" in report
    assert "callsign KLM1023" in report
    assert "38000 ft" in report
    assert "52.2572" in report
    assert "Summary:" in report
    assert "1 line(s) rejected" in report


def test_report_marks_corrupted_frames():
    records = parse_records("8D4CA251204994B1C36E60A5343D\n")
    report = render_report(records, [], source="unit test")
    assert "parity FAILED" in report


def test_report_marks_frames_whose_parity_cannot_be_checked():
    records = parse_records("2000171806A983\n")
    report = render_report(records, [], source="unit test")
    assert "parity not verifiable" in report


def test_report_without_frames_still_prints_a_summary():
    report = render_report([], [], source="empty")
    assert "0 frame(s)" in report


def test_airborne_position_without_altitude_still_renders_cpr():
    from conftest import make_airborne_position

    frame = make_airborne_position(alt_field=0, odd=False, lat_cpr=12345, lon_cpr=54321)
    records = parse_records(f"{frame}\n")
    report = render_report(records, [], source="unit test")
    assert "no altitude information" in report
    assert "CPR even (lat 12345, lon 54321)" in report
