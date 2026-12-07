"""Unit tests for Mode S frame parsing."""

import pytest

from adsb_decoder.message import MessageFormatError, parse

ADSB = "8D4840D6202CC371C32CE0576098"
SHORT_DF4 = "2000171806A983"


def test_parse_extended_squitter_exposes_header_and_payload():
    msg = parse(ADSB)
    assert msg.df == 17
    assert msg.ca == 5
    assert msg.icao == "4840D6"
    assert msg.me == 0x202CC371C32CE0
    assert msg.parity_field == 0x576098
    assert msg.length_bits == 112


def test_parse_short_frame_has_no_payload_or_address():
    msg = parse(SHORT_DF4)
    assert msg.df == 4
    assert msg.length_bits == 56
    assert msg.me is None
    assert msg.icao is None


def test_parse_rejects_wrong_hex_length():
    with pytest.raises(MessageFormatError, match="14 or 28"):
        parse("8D4840D6202CC371C32CE05760")


def test_parse_rejects_long_format_in_short_frame():
    with pytest.raises(MessageFormatError, match="requires a 112-bit"):
        parse("8D4840D6202CC3")


def test_parse_rejects_short_format_in_long_frame():
    with pytest.raises(MessageFormatError, match="requires a 56-bit"):
        parse("2000171806A98300000000000000")


def test_parse_rejects_non_hex_payload():
    with pytest.raises(MessageFormatError, match="not hexadecimal"):
        parse("ZZ4840D6202CC371C32CE0576098")


def test_parse_reports_unknown_downlink_format_without_raising():
    # DF 1 (0b00001) is unassigned but still a well-formed 56-bit frame.
    msg = parse("0800171806A983")
    assert msg.df == 1
