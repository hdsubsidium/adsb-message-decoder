"""Tests for pairing position frames into fixes."""

import pytest
from conftest import make_airborne_position, make_df18

from adsb_decoder.inputfile import parse_records
from adsb_decoder.resolve import local_positions, resolve_positions

EVEN = "8D40621D58C382D690C8AC2863A7"
ODD = "8D40621D58C386435CC412692AD6"
SURF_EVEN = "8C4841753AAB238733C8CD4020B1"
SURF_ODD = "8C4841753A8A35323FAEBDAC702D"


def test_even_odd_pair_becomes_a_global_fix():
    records = parse_records(f"10.0 {EVEN}\n8.0 {ODD}\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    fix = fixes[0]
    assert fix.method == "global"
    assert fix.icao == "40621D"
    assert fix.latitude == pytest.approx(52.2572, abs=1e-4)
    assert fix.longitude == pytest.approx(3.91937, abs=1e-5)
    assert fix.latest_raw == EVEN


def test_pair_outside_the_time_window_is_not_used():
    records = parse_records(f"100.0 {EVEN}\n80.0 {ODD}\n")
    assert resolve_positions(records) == []


def test_frames_from_different_aircraft_are_not_paired():
    other_odd = ODD[:2] + "A1B2C3" + ODD[8:]
    records = parse_records(f"10.0 {EVEN}\n9.0 {other_odd}\n")
    assert resolve_positions(records) == []


def test_surface_pair_needs_a_reference_and_uses_a_longer_window():
    # The odd frame is the most recent, 20 s after the even one.
    body = f"80.0 {SURF_EVEN}\n100.0 {SURF_ODD}\n"
    assert resolve_positions(parse_records(body)) == []
    fixes = resolve_positions(parse_records(body), reference=(51.990, 4.375))
    assert len(fixes) == 1
    assert fixes[0].surface is True
    assert fixes[0].latitude == pytest.approx(52.320607, abs=1e-5)
    assert fixes[0].longitude == pytest.approx(4.734735, abs=1e-5)


def test_local_fixes_are_produced_only_with_a_reference():
    records = parse_records(f"10.0 {EVEN}\n")
    assert local_positions(records, None) == []
    fixes = local_positions(records, (52.258, 3.918))
    assert len(fixes) == 1
    assert fixes[0].method == "local"
    assert fixes[0].latitude == pytest.approx(52.2572, abs=1e-4)


def test_frames_without_timestamps_are_paired_in_file_order():
    records = parse_records(f"{EVEN}\n{ODD}\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    assert fixes[0].latest_raw == ODD


def test_unusable_pairs_do_not_raise_on_bad_geometry():
    # Same frame twice: the pair is rejected because it is not even/odd.
    records = parse_records(f"1.0 {EVEN}\n2.0 {EVEN}\n")
    assert resolve_positions(records) == []


def test_failed_pair_keeps_the_incoming_frame_for_the_next_attempt():
    # The first odd frame is in a different longitude zone from the first even
    # frame, so that pair is rejected. The odd frame must be kept: the second
    # even frame pairs with it.
    first_even = make_airborne_position(odd=False, lat_cpr=0, lon_cpr=0)
    odd = make_airborne_position(odd=True, lat_cpr=22848, lon_cpr=0)
    second_even = make_airborne_position(odd=False, lat_cpr=1007, lon_cpr=0)
    records = parse_records(f"1.0 {first_even}\n2.0 {odd}\n3.0 {second_even}\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    assert fixes[0].latest_raw == second_even
    assert fixes[0].latitude == pytest.approx(-59.9539, abs=1e-3)


def test_df18_non_icao_frame_is_not_paired_with_an_icao_frame():
    even = make_airborne_position(odd=False, lat_cpr=93000, lon_cpr=51372)
    odd = make_df18(cf=1, odd=True, lat_cpr=74158, lon_cpr=50194)
    records = parse_records(f"10.0 {even}\n11.0 {odd}\n")
    assert resolve_positions(records) == []


def test_df18_cf0_frame_pairs_with_a_df17_icao_frame():
    even = make_airborne_position(odd=False, lat_cpr=93000, lon_cpr=51372)
    odd = make_df18(cf=0, odd=True, lat_cpr=74158, lon_cpr=50194)
    records = parse_records(f"10.0 {even}\n11.0 {odd}\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    assert fixes[0].icao == "40621D"
    assert fixes[0].latitude == pytest.approx(52.26578, abs=1e-4)


def test_df18_non_icao_frames_pair_with_each_other():
    even = make_df18(cf=1, odd=False, lat_cpr=93000, lon_cpr=51372)
    odd = make_df18(cf=1, odd=True, lat_cpr=74158, lon_cpr=50194)
    records = parse_records(f"10.0 {even}\n11.0 {odd}\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    assert fixes[0].icao == "40621D"
    assert fixes[0].address_type == "non-icao"


def test_wrapped_frame_markers_are_normalised_in_fixes():
    even = make_airborne_position(odd=False, lat_cpr=93000, lon_cpr=51372)
    odd = make_airborne_position(odd=True, lat_cpr=74158, lon_cpr=50194)
    records = parse_records(f"10.0 *{even.lower()};\n11.0 *{odd.lower()};\n")
    fixes = resolve_positions(records)
    assert len(fixes) == 1
    assert fixes[0].latest_raw == odd
    assert fixes[0].other_raw == even
