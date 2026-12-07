"""Tests for compact position reporting (CPR).

Reference values come from the worked examples in "The 1090 MHz Riddle"
(chapter 4: airborne position, chapter 5: surface position). Round-trip cases
were produced with an independent CPR *encoder*: the decoder has to invert it.
"""

import pytest
from conftest import make_airborne_position, make_surface_position

from adsb_decoder.cpr import CPRError, cpr_from_message, global_position, local_position, nl
from adsb_decoder.message import parse

AIR_EVEN = "8D40621D58C382D690C8AC2863A7"
AIR_ODD = "8D40621D58C386435CC412692AD6"
SURF_EVEN = "8C4841753AAB238733C8CD4020B1"
SURF_ODD = "8C4841753A8A35323FAEBDAC702D"


def test_nl_reproduces_the_published_zone_counts():
    assert nl(0.0) == 59
    assert nl(52.2572) == 36
    assert nl(87.0) == 2
    assert nl(-87.0) == 2
    assert nl(88.0) == 1


def test_global_airborne_position_matches_the_documented_pair():
    lat, lon = global_position(
        cpr_from_message(parse(AIR_EVEN)), cpr_from_message(parse(AIR_ODD)), latest="even"
    )
    assert lat == pytest.approx(52.2572, abs=1e-4)
    assert lon == pytest.approx(3.91937, abs=1e-5)


def test_global_airborne_position_follows_the_most_recent_frame():
    even = cpr_from_message(parse(AIR_EVEN))
    odd = cpr_from_message(parse(AIR_ODD))
    lat_even, _ = global_position(even, odd, latest="even")
    lat_odd, _ = global_position(even, odd, latest="odd")
    assert lat_even == pytest.approx(52.257202, abs=1e-5)
    assert lat_odd == pytest.approx(52.265780, abs=1e-5)


def test_global_airborne_position_rejects_pair_in_different_longitude_zones():
    # Both latitudes are near -60 deg, on opposite sides of an NL boundary.
    even = cpr_from_message(
        parse(make_airborne_position(odd=False, lat_cpr=0, lon_cpr=0))
    )
    odd = cpr_from_message(
        parse(make_airborne_position(odd=True, lat_cpr=22848, lon_cpr=0))
    )
    with pytest.raises(CPRError, match="longitude zone"):
        global_position(even, odd, latest="even")


def test_global_airborne_position_decodes_the_southern_hemisphere():
    # Round trip for -33.9400, 18.4200 (Cape Town).
    even = cpr_from_message(
        parse(make_airborne_position(odd=False, lat_cpr=45001, lon_cpr=66475))
    )
    odd = cpr_from_message(
        parse(make_airborne_position(odd=True, lat_cpr=57359, lon_cpr=59769))
    )
    lat, lon = global_position(even, odd, latest="odd")
    assert lat == pytest.approx(-33.94, abs=1e-4)
    assert lon == pytest.approx(18.42, abs=1e-4)


def test_global_airborne_position_normalises_western_longitudes():
    # Round trip for 37.6200, -122.3800 (San Francisco).
    even = cpr_from_message(
        parse(make_airborne_position(odd=False, lat_cpr=35389, lon_cpr=2964))
    )
    odd = cpr_from_message(
        parse(make_airborne_position(odd=True, lat_cpr=21692, lon_cpr=47521))
    )
    lat, lon = global_position(even, odd, latest="even")
    assert lat == pytest.approx(37.62, abs=1e-4)
    assert lon == pytest.approx(-122.38, abs=1e-4)


def test_local_airborne_position_with_reference_matches_the_documented_value():
    lat, lon = local_position(cpr_from_message(parse(AIR_EVEN)), 52.258, 3.918)
    assert lat == pytest.approx(52.2572, abs=1e-4)
    assert lon == pytest.approx(3.91937, abs=1e-5)


def test_global_surface_position_needs_a_reference_position():
    even = cpr_from_message(parse(SURF_EVEN))
    odd = cpr_from_message(parse(SURF_ODD))
    with pytest.raises(CPRError, match="reference"):
        global_position(even, odd, latest="odd")


def test_global_surface_position_with_reference_matches_the_documented_value():
    even = cpr_from_message(parse(SURF_EVEN))
    odd = cpr_from_message(parse(SURF_ODD))
    lat, lon = global_position(even, odd, latest="odd", reference=(51.990, 4.375))
    assert lat == pytest.approx(52.320607, abs=1e-5)
    assert lon == pytest.approx(4.734735, abs=1e-5)


def test_local_surface_position_with_reference_matches_the_worked_example():
    lat, lon = local_position(cpr_from_message(parse("8C4841753A9A153237AEF0F275BE")), 51.990, 4.375)
    assert lat == pytest.approx(52.320561, abs=1e-4)
    assert lon == pytest.approx(4.735735, abs=1e-4)


def test_global_surface_position_checks_zones_after_southern_resolution():
    # Raw (northern) latitudes near 79.53 both fall in NL 10, but against a
    # southern reference they resolve to -10.47 and -10.46, on opposite sides
    # of an NZ boundary (NL 58 vs 59). The zone check must use the resolved
    # hemisphere, so this pair is rejected instead of decoded.
    even = cpr_from_message(
        parse(make_surface_position(odd=False, lat_cpr=1985, lon_cpr=0))
    )
    odd = cpr_from_message(
        parse(make_surface_position(odd=True, lat_cpr=18045, lon_cpr=0))
    )
    with pytest.raises(CPRError, match="longitude zone"):
        global_position(even, odd, latest="even", reference=(-10.47, 0.0))


def test_global_surface_position_still_decodes_a_valid_southern_pair():
    even = cpr_from_message(
        parse(make_surface_position(odd=False, lat_cpr=1000, lon_cpr=0))
    )
    odd = cpr_from_message(
        parse(make_surface_position(odd=True, lat_cpr=17000, lon_cpr=0))
    )
    lat, lon = global_position(even, odd, latest="even", reference=(-10.47, 0.0))
    assert lat == pytest.approx(-10.4886, abs=1e-4)
    assert lon == pytest.approx(0.0, abs=1e-6)


def test_cpr_frame_exposes_format_and_plane():
    frame = cpr_from_message(parse(AIR_ODD))
    assert frame.odd is True
    assert frame.surface is False


def test_cpr_from_message_rejects_non_position_messages():
    with pytest.raises(CPRError, match="position"):
        cpr_from_message(parse("8D4840D6202CC371C32CE0576098"))


@pytest.mark.parametrize(
    ("lat_ref", "lon_ref"),
    [(float("nan"), 0.0), (95.0, 0.0)],
)
def test_local_position_rejects_invalid_reference(lat_ref, lon_ref):
    frame = cpr_from_message(parse(AIR_ODD))
    with pytest.raises(CPRError, match="reference"):
        local_position(frame, lat_ref, lon_ref)
