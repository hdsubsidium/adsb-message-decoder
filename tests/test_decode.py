"""Tests for the one-call decoder that dispatches on downlink format/type code."""

import pytest
from conftest import fix_parity

from adsb_decoder.decode import decode
from adsb_decoder.message import MessageFormatError


def test_identification_message_is_dispatched_and_validated():
    result = decode("8D4840D6202CC371C32CE0576098")
    assert result.kind == "identification"
    assert result.df == 17
    assert result.icao == "4840D6"
    assert result.type_code == 4
    assert result.fields["callsign"] == "KLM1023"
    assert result.parity.status == "ok"


def test_airborne_position_message_carries_altitude_and_cpr():
    result = decode("8D40621D58C382D690C8AC2863A7")
    assert result.kind == "airborne_position"
    assert result.fields["altitude"]["value"] == 38000
    assert result.fields["cpr"]["lat_cpr"] == 93000


def test_velocity_message_carries_speed_and_vertical_rate():
    result = decode("8D485020994409940838175B284F")
    assert result.kind == "airborne_velocity"
    assert result.fields["velocity"]["speed_kt"] == pytest.approx(159.2, abs=0.05)


def test_surface_position_message_carries_movement_and_track():
    result = decode("8C4841753A9A153237AEF0F275BE")
    assert result.kind == "surface_position"
    assert result.fields["surface"]["movement_kt"] == pytest.approx(17.0)


def test_altitude_reply_reports_the_recovered_address():
    result = decode("2000171806A983")
    assert result.kind == "surveillance_altitude"
    assert result.fields["altitude"]["value"] == 36000
    assert result.parity.status == "unverifiable"
    assert result.icao == result.parity.recovered_address


def test_identity_reply_reports_squawk():
    result = decode("2A00516D492B80")
    assert result.kind == "surveillance_identity"
    assert result.fields["squawk"] == "0356"


def test_all_call_reply_exposes_capability_and_address():
    result = decode("5D4840D6F8740F")
    assert result.kind == "all_call"
    assert result.icao == "4840D6"
    assert result.parity.status == "ok"


def test_corrupted_frame_is_still_decoded_but_flagged():
    result = decode("8D4CA251204994B1C36E60A5343D")
    assert result.parity.status == "corrupt"
    assert result.notes


def test_type_code_without_a_decoder_is_reported_as_unsupported():
    me = "10111" + "0" * 51  # TC 23, test message
    result = decode(fix_parity("8D40621D" + f"{int(me, 2):014X}"))
    assert result.kind == "unsupported"
    assert result.notes[0].startswith("no decoder")


def test_comm_b_message_is_recognised_without_payload_decoding():
    result = decode("A0001838CA380031440000F24177")
    assert result.kind == "comm_b"
    assert result.icao == "3C6DD0"
    assert "BDS" in " ".join(result.notes)


def test_malformed_text_raises_a_format_error():
    with pytest.raises(MessageFormatError, match="hex"):
        decode("not a message")


def test_reserved_velocity_subtype_is_reported_as_unsupported():
    me = "10011" + "000" + "0" * 48  # TC 19, subtype 0 (reserved)
    result = decode(fix_parity("8D40621D" + f"{int(me, 2):014X}"))
    assert result.kind == "unsupported"
    assert result.type_code == 19
    assert result.parity.status == "ok"
    assert any("subtype" in note for note in result.notes)
