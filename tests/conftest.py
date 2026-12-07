"""Shared test fixtures: helpers that build valid frames from payload bits."""

import pytest

from adsb_decoder.bits import to_bits

GENERATOR = 0x1FFF409
ADDRESS = "8D40621D"  # DF 17, CA 5, ICAO 40621D


def fix_parity(payload_hex: str) -> str:
    """Append the CRC parity a transmitter would compute for *payload_hex*."""
    value = int(payload_hex, 16)
    nbits = len(payload_hex) * 4
    register = value << 24
    for index in range(nbits - 1, -1, -1):
        if register >> (index + 24) & 1:
            register ^= GENERATOR << index
    return payload_hex + f"{register & 0xFFFFFF:06X}"


def retype_position(message_hex: str, typecode: int, alt_field: int) -> str:
    """Return a valid frame with the type code and altitude field replaced."""
    header, me = message_hex[:8], message_hex[8:22]
    me_bits = to_bits(int(me, 16), 56)
    new_me = to_bits(typecode, 5) + me_bits[5:8] + to_bits(alt_field, 12) + me_bits[20:]
    return fix_parity(header + f"{int(new_me, 2):014X}")


def make_airborne_position(
    *, odd: bool, lat_cpr: int, lon_cpr: int, typecode: int = 11, alt_field: int = 0xC38
) -> str:
    """Build a valid airborne position frame with chosen CPR values."""
    me = (
        to_bits(typecode, 5)
        + "00"  # surveillance status
        + "0"  # single antenna flag
        + to_bits(alt_field, 12)
        + "0"  # time flag
        + ("1" if odd else "0")
        + to_bits(lat_cpr, 17)
        + to_bits(lon_cpr, 17)
    )
    return fix_parity(ADDRESS + f"{int(me, 2):014X}")


def make_surface_position(
    *, odd: bool, lat_cpr: int, lon_cpr: int, typecode: int = 7, movement: int = 41
) -> str:
    """Build a valid surface position frame with chosen CPR values."""
    me = (
        to_bits(typecode, 5)
        + to_bits(movement, 7)
        + "1"  # track valid
        + to_bits(33, 7)
        + "0"  # time flag
        + ("1" if odd else "0")
        + to_bits(lat_cpr, 17)
        + to_bits(lon_cpr, 17)
    )
    return fix_parity(ADDRESS + f"{int(me, 2):014X}")


def make_df18(
    *,
    cf: int,
    address: str = ADDRESS[2:],
    odd: bool = False,
    lat_cpr: int = 93000,
    lon_cpr: int = 51372,
    typecode: int = 11,
    alt_field: int = 0xC38,
) -> str:
    """Build a valid DF 18 extended squitter with the given control field."""
    me = (
        to_bits(typecode, 5)
        + "00"  # surveillance status
        + "0"  # single antenna flag
        + to_bits(alt_field, 12)
        + "0"  # time flag
        + ("1" if odd else "0")
        + to_bits(lat_cpr, 17)
        + to_bits(lon_cpr, 17)
    )
    header = to_bits(18, 5) + to_bits(cf, 3) + to_bits(int(address, 16), 24)
    return fix_parity(f"{int(header, 2):08X}" + f"{int(me, 2):014X}")


def make_velocity(
    *,
    subtype: int = 1,
    dew: int = 0,
    vew: int = 9,
    dns: int = 0,
    vns: int = 160,
    vr_src: int = 0,
    vr_sign: int = 1,
    vr: int = 14,
    sdif: int = 0,
    dalt: int = 23,
) -> str:
    """Build a valid airborne velocity frame with subsonic ground-speed fields."""
    me = (
        to_bits(19, 5)
        + to_bits(subtype, 3)
        + "0"  # intent change
        + "1"  # IFR capable
        + "000"  # navigation uncertainty
        + str(dew)
        + to_bits(vew, 10)
        + str(dns)
        + to_bits(vns, 10)
        + str(vr_src)
        + str(vr_sign)
        + to_bits(vr, 9)
        + "00"  # reserved
        + str(sdif)
        + to_bits(dalt, 7)
    )
    return fix_parity(ADDRESS + f"{int(me, 2):014X}")


def metric_altitude_code(metres: int) -> int:
    """Encode metres into the 13-bit altitude code with the M bit set."""
    return 0x40 | ((metres >> 6) << 7) | (metres & 0x3F)


def make_surveillance(downlink_format: int, code_field: int) -> str:
    """Build a valid DF 4 or DF 5 reply carrying *code_field* in bits 20-32."""
    header = to_bits(downlink_format, 5) + "000" + "00000" + "000000"
    header += to_bits(code_field, 13)
    return fix_parity(f"{int(header, 2):08X}")


@pytest.fixture
def position_frame():
    return "8D40621D58C382D690C8AC2863A7"
