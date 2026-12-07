"""Tests for surface position messages (TC 5-8): movement and ground track."""

import pytest

from adsb_decoder.decoders import decode_movement, decode_surface_position
from adsb_decoder.message import parse

SURFACE_MSG = "8C4841753A9A153237AEF0F275BE"


def test_movement_field_is_decoded_with_the_published_quantisation():
    assert decode_movement(0) is None
    assert decode_movement(1) == 0.0
    assert decode_movement(2) == pytest.approx(0.125)
    assert decode_movement(9) == pytest.approx(1.0)
    assert decode_movement(41) == pytest.approx(17.0)
    assert decode_movement(94) == pytest.approx(70.0)
    assert decode_movement(124) == pytest.approx(175.0)
    assert decode_movement(125) is None


def test_surface_position_payload_matches_the_worked_example():
    result = decode_surface_position(parse(SURFACE_MSG))
    assert result["movement_kt"] == pytest.approx(17.0)
    assert result["track_deg"] == pytest.approx(92.8125)
    assert result["track_valid"] is True
    assert result["even"] is False
    assert result["type_code"] == 7


def test_surface_position_decoder_rejects_airborne_messages():
    with pytest.raises(ValueError, match="surface"):
        decode_surface_position(parse("8D40621D58C382D690C8AC2863A7"))
