"""Tests for DF 18 (non-transponder extended squitter) control-field handling.

DF 18 uses the three bits after the downlink format as a *control field* (CF),
not as the DF 17 transponder *capability* (CA). Only CF 0 and CF 1 carry
ordinary ADS-B extended squitter payloads; the rest are TIS-B or rebroadcast
formats that this project does not decode.
"""

import pytest
from conftest import make_df18

from adsb_decoder.decode import decode
from adsb_decoder.message import parse
from adsb_decoder.render import render_report
from adsb_decoder.inputfile import parse_records


def test_df18_control_field_is_not_parsed_as_capability():
    message = parse(make_df18(cf=0))
    assert message.df == 18
    assert message.cf == 0
    assert message.ca is None


def test_df18_cf0_address_is_an_icao_address():
    result = decode(make_df18(cf=0))
    assert result.kind == "airborne_position"
    assert result.cf == 0
    assert result.icao == "40621D"
    assert result.address == "40621D"
    assert result.address_type == "icao"
    assert any("control field 0" in note for note in result.notes)


def test_df18_cf1_address_is_not_reported_as_icao():
    result = decode(make_df18(cf=1))
    assert result.kind == "airborne_position"
    assert result.cf == 1
    assert result.icao is None
    assert result.address == "40621D"
    assert result.address_type == "non-icao"
    assert any("non-ICAO" in note for note in result.notes)


@pytest.mark.parametrize("cf", [2, 3, 4, 5, 6, 7])
def test_df18_unsupported_control_fields_are_not_decoded(cf):
    result = decode(make_df18(cf=cf))
    assert result.kind == "unsupported"
    assert result.type_code is None
    assert result.address == "40621D"
    assert result.address_type is None
    assert result.fields == {
        "control_field": cf,
        "control_field_name": result.fields["control_field_name"],
    }
    assert any("control field" in note and "not supported" in note for note in result.notes)


def test_df18_tis_b_control_field_is_named_in_the_note():
    result = decode(make_df18(cf=2))
    assert any("TIS-B" in note for note in result.notes)


def test_df18_report_shows_cf_and_does_not_call_a_non_icao_address_icao():
    records = parse_records(f"{make_df18(cf=1)}\n")
    report = render_report(records, [], source="unit test")
    assert "CF 1" in report
    assert "CA " not in report
    assert "non-ICAO address 40621D" in report
