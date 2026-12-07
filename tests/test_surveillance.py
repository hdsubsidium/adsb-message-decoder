"""Tests for the Mode S surveillance replies (DF 4 altitude, DF 5 identity).

Reference values come from the worked examples in "The 1090 MHz Riddle",
chapter 12 (surveillance replies).
"""

import pytest
from conftest import make_surveillance, metric_altitude_code

from adsb_decoder.decoders import (
    decode_altitude_code,
    decode_squawk,
    decode_surveillance,
)
from adsb_decoder.message import parse

ALTITUDE_REPLY = "2000171806A983"
IDENTITY_REPLY = "2A00516D492B80"


def test_df4_altitude_code_matches_the_documented_value():
    result = decode_altitude_code(0b1011100011000)
    assert result["value"] == 36000
    assert result["unit"] == "ft"


def test_surveillance_altitude_reply_is_decoded_end_to_end():
    result = decode_surveillance(parse(ALTITUDE_REPLY))
    assert result["downlink_format"] == 4
    assert result["flight_status"] == "airborne, no alert"
    assert result["altitude"]["value"] == 36000
    assert "squawk" not in result


def test_df5_identity_reply_yields_the_squawk_code():
    assert decode_squawk(0b1000101101101) == "0356"


def test_surveillance_identity_reply_is_decoded_end_to_end():
    result = decode_surveillance(parse(IDENTITY_REPLY))
    assert result["downlink_format"] == 5
    assert result["squawk"] == "0356"
    assert "altitude" not in result


@pytest.mark.parametrize(
    ("bit", "squawk"),
    [
        (7, "4000"),  # A4
        (9, "2000"),  # A2
        (11, "1000"),  # A1
        (8, "0040"),  # C4
        (10, "0020"),  # C2
        (12, "0010"),  # C1
        (1, "0400"),  # B4
        (3, "0200"),  # B2
        (5, "0100"),  # B1
        (0, "0004"),  # D4
        (2, "0002"),  # D2
        (4, "0001"),  # D1
    ],
)
def test_squawk_single_bit_uses_the_standard_digit_weight(bit, squawk):
    # One-hot input makes any swapped 4/2/1 weight in a triplet visible; the
    # published example happens to be symmetric in A and C and hides the bug.
    assert decode_squawk(1 << bit) == squawk


def test_squawk_1200_uses_the_standard_a_and_c_bit_weights():
    # A = 1 (A1), B = 2 (B2), C = 0, D = 0.
    assert decode_squawk((1 << 11) | (1 << 3)) == "1200"


def test_zero_altitude_code_means_no_information():
    result = decode_altitude_code(0)
    assert result["value"] is None
    assert "no altitude" in result["note"]


def test_metric_altitude_code_is_read_in_metres():
    result = decode_altitude_code(metric_altitude_code(300))
    assert result["value"] == 300
    assert result["unit"] == "m"


def test_gillham_altitude_code_is_reported_as_unsupported():
    result = decode_altitude_code(0b0000000101111)
    assert result["value"] is None
    assert "Gillham" in result["note"]


def test_surveillance_decoder_rejects_extended_squitter():
    with pytest.raises(ValueError, match="surveillance"):
        decode_surveillance(parse("8D4840D6202CC371C32CE0576098"))


def test_crafted_metric_altitude_reply_round_trips():
    frame = make_surveillance(4, metric_altitude_code(2500))
    result = decode_surveillance(parse(frame))
    assert result["altitude"]["value"] == 2500
    assert result["altitude"]["unit"] == "m"
