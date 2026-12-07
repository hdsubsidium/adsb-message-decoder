"""Tests for aircraft identification (TC 1-4)."""

from conftest import fix_parity

from adsb_decoder.decoders import callsign, category, decode_identification
from adsb_decoder.message import parse

CALLSIGN_MSG = "8D4840D6202CC371C32CE0576098"


def test_callsign_is_decoded_from_six_bit_characters():
    assert callsign(parse(CALLSIGN_MSG)) == "KLM1023"


def test_category_pairs_are_mapped_to_wake_vortex_classes():
    code, description = category(parse(CALLSIGN_MSG))
    assert code == 0
    assert description == "no category information"


def test_identification_payload_carries_all_fields():
    assert decode_identification(parse(CALLSIGN_MSG)) == {
        "callsign": "KLM1023",
        "category_code": 0,
        "category": "no category information",
        "type_code": 4,
    }


def test_unused_character_codes_become_question_marks():
    # The last character field is 0b000000, which has no assigned symbol.
    frame = fix_parity("8D4840D6" + "202CC371C32CC0")
    result = decode_identification(parse(frame))
    assert result["callsign"].endswith("?")
