"""Tests for altitude decoding.

The barometric example is the documented one from "The 1090 MHz Riddle"; the
GNSS-height frame is built by re-typing that message and recomputing parity, so
the test exercises the TC 20-22 branch instead of relying on a hard-coded blob.
"""

import pytest
from conftest import retype_position

from adsb_decoder.crc import crc_remainder
from adsb_decoder.decoders import decode_ac12, decode_altitude, type_code
from adsb_decoder.message import parse

POSITION_MSG = "8D40621D58C382D690C8AC2863A7"


def test_barometric_altitude_uses_the_q_bit_and_25_ft_steps():
    msg = parse(POSITION_MSG)
    assert type_code(msg) == 11
    assert decode_altitude(msg)["value"] == 38000


def test_altitude_payload_reports_units_and_source():
    assert decode_altitude(parse(POSITION_MSG)) == {
        "value": 38000,
        "unit": "ft",
        "source": "barometric",
        "type_code": 11,
        "note": None,
    }


def test_zero_altitude_field_means_no_information():
    value, note = decode_ac12(0)
    assert value is None
    assert "no altitude" in note


def test_gillham_encoded_altitude_is_reported_as_unsupported():
    value, note = decode_ac12(0xC38 & ~0x10)
    assert value is None
    assert "Gillham" in note


def test_gnss_height_is_read_as_metres_for_type_codes_20_to_22():
    frame = retype_position(POSITION_MSG, 20, 1234)
    assert crc_remainder(frame) == 0
    result = decode_altitude(parse(frame))
    assert result["value"] == 1234
    assert result["unit"] == "m"
    assert result["source"] == "GNSS"


def test_altitude_is_rejected_for_non_position_messages():
    with pytest.raises(ValueError, match="airborne position"):
        decode_altitude(parse("8D4840D6202CC371C32CE0576098"))
