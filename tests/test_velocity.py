"""Tests for the airborne velocity message (TC 19)."""

import pytest
from conftest import make_velocity

from adsb_decoder.decoders import decode_velocity
from adsb_decoder.message import parse

GROUND_SPEED = "8D485020994409940838175B284F"
AIR_SPEED = "8DA05F219B06B6AF189400CBC33F"


def test_ground_speed_message_matches_the_documented_values():
    v = decode_velocity(parse(GROUND_SPEED))
    assert v["subtype"] == 1
    assert v["speed_type"] == "GS"
    assert v["speed_kt"] == pytest.approx(159.2, abs=0.05)
    assert v["track_deg"] == pytest.approx(182.88, abs=0.01)
    assert v["heading_deg"] is None
    assert v["vertical_rate_fpm"] == -832
    assert v["vertical_rate_source"] == "GNSS"
    assert v["gnss_baro_diff_ft"] == 550


def test_airspeed_message_matches_the_documented_values():
    v = decode_velocity(parse(AIR_SPEED))
    assert v["subtype"] == 3
    assert v["speed_type"] == "TAS"
    assert v["speed_kt"] == pytest.approx(375.0, abs=0.01)
    assert v["heading_deg"] == pytest.approx(243.98, abs=0.01)
    assert v["track_deg"] is None
    assert v["vertical_rate_fpm"] == -2304


def test_supersonic_subtype_quadruples_the_velocity_components():
    frame = make_velocity(subtype=2, dew=1, vew=9, dns=1, vns=160)
    v = decode_velocity(parse(frame))
    assert v["speed_type"] == "GS"
    assert v["speed_kt"] == pytest.approx(636.8, abs=0.1)
    assert v["track_deg"] == pytest.approx(182.88, abs=0.05)


def test_missing_velocity_components_are_reported_as_unavailable():
    frame = make_velocity(vew=0, vns=0)
    v = decode_velocity(parse(frame))
    assert v["speed_kt"] is None
    assert v["track_deg"] is None


def test_missing_vertical_rate_is_reported_as_unavailable():
    frame = make_velocity(vr=0)
    v = decode_velocity(parse(frame))
    assert v["vertical_rate_fpm"] is None


def test_vertical_rate_source_and_difference_sign_are_decoded():
    frame = make_velocity(vr_src=1, vr_sign=0, vr=20, sdif=1, dalt=11)
    v = decode_velocity(parse(frame))
    assert v["vertical_rate_source"] == "barometric"
    assert v["vertical_rate_fpm"] == 1216
    assert v["gnss_baro_diff_ft"] == -250


def test_velocity_decoder_rejects_other_message_types():
    with pytest.raises(ValueError, match="velocity"):
        decode_velocity(parse("8D4840D6202CC371C32CE0576098"))


def test_reserved_velocity_subtype_is_rejected():
    with pytest.raises(ValueError, match="subtype"):
        decode_velocity(parse(make_velocity(subtype=5)))
