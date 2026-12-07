"""Tests for the message-list input format."""

import pytest

from adsb_decoder.inputfile import parse_records, read_records

SAMPLE = """\
# documented examples
1457996402.0 8D40621D58C382D690C8AC2863A7
1457996404.0 8D40621D58C386435CC412692AD6   # odd frame

8D4840D6202CC371C32CE0576098
2000171806A983
*8D485020994409940838175B284F;
"""


def test_records_keep_line_numbers_and_timestamps():
    records = parse_records(SAMPLE)
    assert [r.line_no for r in records] == [2, 3, 5, 6, 7]
    assert records[0].timestamp == pytest.approx(1457996402.0)
    assert records[2].timestamp is None


def test_records_are_decoded_during_parsing():
    records = parse_records(SAMPLE)
    assert records[0].decoded.kind == "airborne_position"
    assert records[2].decoded.kind == "identification"


def test_trailing_comments_and_dump1090_markers_are_accepted():
    records = parse_records(SAMPLE)
    assert records[1].decoded.raw == "8D40621D58C386435CC412692AD6"
    assert records[4].decoded.raw == "8D485020994409940838175B284F"


def test_malformed_lines_become_error_records_instead_of_raising():
    records = parse_records("8D4840D6202CC371C32CE0576098\nxyz\n8D4840D6\n")
    assert len(records) == 3
    assert records[0].decoded is not None
    assert records[1].decoded is None
    assert "hexadecimal" in records[1].error
    assert records[2].decoded is None


def test_blank_and_comment_only_input_yields_no_records():
    assert parse_records("\n# nothing here\n   \n") == []


def test_read_records_reads_a_file(tmp_path):
    path = tmp_path / "messages.txt"
    path.write_text("8D4840D6202CC371C32CE0576098\n", encoding="utf-8")
    records = read_records(path)
    assert len(records) == 1
    assert records[0].decoded.icao == "4840D6"


@pytest.mark.parametrize("token", ["nan", "NaN", "inf", "-inf", "Infinity", "1e999"])
def test_nonfinite_timestamps_are_rejected(token):
    (record,) = parse_records(f"{token} 8D4840D6202CC371C32CE0576098\n")
    assert record.timestamp is None
    assert record.decoded is None
    assert "finite" in record.error
