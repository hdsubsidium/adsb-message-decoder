"""Unit tests for the bit/hex helpers."""

import pytest

from adsb_decoder.bits import field, normalize_hex, to_bits


def test_normalize_hex_strips_dump1090_wrappers_and_whitespace():
    assert normalize_hex("  *8d4840d6202cc371c32ce0576098;  ") == "8D4840D6202CC371C32CE0576098"


def test_normalize_hex_rejects_non_hex_characters():
    with pytest.raises(ValueError, match="not hexadecimal"):
        normalize_hex("8D4840D6202CC371C32CE057609Z")


def test_normalize_hex_rejects_empty_input():
    with pytest.raises(ValueError, match="empty"):
        normalize_hex("   ")


def test_to_bits_keeps_leading_zero_bits():
    assert to_bits("8D", 8) == "10001101"
    assert to_bits("20", 8) == "00100000"


def test_to_bits_rejects_too_wide_values():
    with pytest.raises(ValueError, match="does not fit"):
        to_bits("1FF", 8)


def test_field_reads_one_indexed_bit_ranges():
    bits = "10001" + "000" + "0000" * 4
    assert field(bits, 1, 5) == 17
    assert field(bits, 6, 3) == 0
