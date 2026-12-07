"""Tests for the Mode S CRC-24 parity and address recovery."""

from adsb_decoder.crc import check_parity, crc_remainder, recover_address
from adsb_decoder.message import parse

VALID_ADSB = "8D406B902015A678D4D220AA4BDA"
CORRUPT_ADSB = "8D4CA251204994B1C36E60A5343D"
DF20 = "A0001838CA380031440000F24177"


def test_crc_remainder_is_zero_for_a_valid_extended_squitter():
    assert crc_remainder(VALID_ADSB) == 0


def test_crc_remainder_matches_the_documented_non_zero_example():
    assert crc_remainder(CORRUPT_ADSB) == 16


def test_crc_remainder_changes_when_one_bit_flips():
    flipped = VALID_ADSB[:-1] + ("0" if VALID_ADSB[-1] != "0" else "1")
    assert crc_remainder(flipped) != 0


def test_address_recovery_matches_the_documented_df20_example():
    assert recover_address(DF20) == "3C6DD0"


def test_check_parity_accepts_an_intact_adsb_frame():
    result = check_parity(parse(VALID_ADSB))
    assert result.status == "ok"
    assert result.remainder == 0


def test_check_parity_rejects_a_corrupted_adsb_frame():
    result = check_parity(parse(CORRUPT_ADSB))
    assert result.status == "corrupt"
    assert result.remainder == 16


def test_check_parity_recovers_the_address_of_a_surveillance_reply():
    result = check_parity(parse("2000171806A983"))
    assert result.status == "unverifiable"
    assert result.recovered_address is not None
    assert len(result.recovered_address) == 6


def test_check_parity_accepts_all_call_reply_with_interrogator_overlay():
    # DF 11 parity is overlaid with the interrogator identifier (0..127), so a
    # remainder of 0x15 is a valid frame while 0xC8 is not representable.
    assert check_parity(parse("5D4840D6F8740F")).status == "ok"
    assert check_parity(parse("5D4840D6F8741A")).status == "ok"
    assert check_parity(parse("5D4840D6F874C7")).status == "corrupt"
