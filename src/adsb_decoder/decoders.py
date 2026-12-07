"""Field decoders for the ADS-B extended squitter payload (ME field).

Bit numbers in this module are 1-based and relative to the 56-bit ME field,
which is how the protocol tables in ICAO Annex 10 and "The 1090 MHz Riddle"
are written.
"""

from __future__ import annotations

from math import atan2, degrees, hypot
from typing import Any

from .bits import field, to_bits
from .message import Message

# Character set used by the identification message: A-Z, space, 0-9.
_CALLSIGN_CHARS: list[str] = ["?"] * 64
for _index in range(26):
    _CALLSIGN_CHARS[1 + _index] = chr(ord("A") + _index)
_CALLSIGN_CHARS[32] = " "
for _index in range(10):
    _CALLSIGN_CHARS[48 + _index] = str(_index)

CATEGORY_DESCRIPTIONS: dict[tuple[int, int], str] = {
    (2, 1): "surface emergency vehicle",
    (2, 2): "surface service vehicle",
    (2, 3): "ground obstruction",
    (3, 1): "glider or sailplane",
    (3, 2): "lighter-than-air",
    (3, 3): "parachutist or skydiver",
    (3, 4): "ultralight, hang-glider or paraglider",
    (3, 6): "unmanned aerial vehicle",
    (3, 7): "space or transatmospheric vehicle",
    (4, 1): "light, below 7000 kg",
    (4, 2): "medium 1, 7000 to 34000 kg",
    (4, 3): "medium 2, 34000 to 136000 kg",
    (4, 4): "high vortex aircraft",
    (4, 5): "heavy, above 136000 kg",
    (4, 6): "high performance, above 5 g and 400 kt",
    (4, 7): "rotorcraft",
}

TYPE_CODE_NAMES: dict[int, str] = {
    1: "aircraft identification",
    2: "aircraft identification",
    3: "aircraft identification",
    4: "aircraft identification",
    5: "surface position",
    6: "surface position",
    7: "surface position",
    8: "surface position",
    19: "airborne velocity",
    23: "test message",
    24: "surface system status",
    28: "aircraft status",
    29: "target state and status",
    31: "aircraft operational status",
}


def me_bits(message: Message) -> str:
    """Return the 56-bit ME payload of an extended squitter frame."""
    if message.me is None:
        raise ValueError(
            f"{message.raw}: DF {message.df} has no extended squitter payload"
        )
    return to_bits(message.me, 56)


def me_field(message: Message, start: int, length: int) -> int:
    """Read a 1-based ME bit range."""
    return field(me_bits(message), start, length)


def type_code(message: Message) -> int:
    """Return the 5-bit type code of an extended squitter frame."""
    return me_field(message, 1, 5)


def type_code_name(tc: int) -> str:
    if 9 <= tc <= 18:
        return "airborne position, barometric altitude"
    if 20 <= tc <= 22:
        return "airborne position, GNSS height"
    return TYPE_CODE_NAMES.get(tc, "reserved")


def is_airborne_position(message: Message) -> bool:
    tc = type_code(message)
    return 9 <= tc <= 18 or 20 <= tc <= 22


def callsign(message: Message) -> str:
    """Decode the eight-character identification field."""
    chars = [
        _CALLSIGN_CHARS[me_field(message, 9 + 6 * slot, 6)] for slot in range(8)
    ]
    return "".join(chars).strip()


def category(message: Message) -> tuple[int, str]:
    """Return the emitter category code and its description."""
    tc = type_code(message)
    code = me_field(message, 6, 3)
    if tc == 1:
        return code, "reserved"
    if code == 0:
        return 0, "no category information"
    return code, CATEGORY_DESCRIPTIONS.get((tc, code), "reserved")


def decode_identification(message: Message) -> dict[str, Any]:
    """Decode an aircraft identification message (TC 1-4)."""
    tc = type_code(message)
    if not 1 <= tc <= 4:
        raise ValueError(f"{message.raw}: not an identification message (TC={tc})")
    code, description = category(message)
    return {
        "callsign": callsign(message),
        "category_code": code,
        "category": description,
        "type_code": tc,
    }


def decode_ac12(encoded: int) -> tuple[int | None, str | None]:
    """Decode the 12-bit altitude field of an airborne position message.

    With Q=1 the value is 25 ft steps off -1000 ft. With Q=0 the field is
    Gillham coded at 100 ft steps, which this project does not implement.
    """
    if encoded == 0:
        return None, "no altitude information"
    if encoded & 0x10:
        steps = ((encoded & 0xFE0) >> 1) | (encoded & 0xF)
        return steps * 25 - 1000, None
    return None, "Gillham-coded altitude (100 ft steps) is not implemented"


def decode_altitude(message: Message) -> dict[str, Any]:
    """Return the altitude or height carried by an airborne position message."""
    tc = type_code(message)
    if not is_airborne_position(message):
        raise ValueError(f"{message.raw}: not an airborne position message (TC={tc})")
    encoded = me_field(message, 9, 12)

    if tc <= 18:
        value, note = decode_ac12(encoded)
        return {
            "value": value,
            "unit": "ft",
            "source": "barometric",
            "type_code": tc,
            "note": note,
        }

    if encoded == 0:
        return {
            "value": None,
            "unit": "m",
            "source": "GNSS",
            "type_code": tc,
            "note": "no height information",
        }
    return {
        "value": encoded,
        "unit": "m",
        "source": "GNSS",
        "type_code": tc,
        "note": "GNSS height above ellipsoid",
    }

def decode_velocity(message: Message) -> dict[str, Any]:
    """Decode an airborne velocity message (TC 19), subtypes 1 to 4."""
    tc = type_code(message)
    if tc != 19:
        raise ValueError(f"{message.raw}: not an airborne velocity message (TC={tc})")
    subtype = me_field(message, 6, 3)
    if subtype not in (1, 2, 3, 4):
        raise ValueError(f"{message.raw}: reserved velocity subtype {subtype}")

    scale = 4 if subtype in (2, 4) else 1
    speed: float | None = None
    track: float | None = None
    heading: float | None = None

    if subtype in (1, 2):
        speed_type = "GS"
        east_raw = me_field(message, 15, 10)
        north_raw = me_field(message, 26, 10)
        if east_raw and north_raw:
            east = (east_raw - 1) * scale * (-1 if me_field(message, 14, 1) else 1)
            north = (north_raw - 1) * scale * (-1 if me_field(message, 25, 1) else 1)
            speed = hypot(east, north)
            track = degrees(atan2(east, north)) % 360.0
    else:
        speed_type = "TAS" if me_field(message, 25, 1) else "IAS"
        if me_field(message, 14, 1):
            heading = me_field(message, 15, 10) * 360.0 / 1024.0
        airspeed_raw = me_field(message, 26, 10)
        if airspeed_raw:
            speed = (airspeed_raw - 1) * scale

    rate_raw = me_field(message, 38, 9)
    vertical_rate = None
    if rate_raw:
        vertical_rate = (rate_raw - 1) * 64 * (-1 if me_field(message, 37, 1) else 1)

    difference_raw = me_field(message, 50, 7)
    difference = None
    if difference_raw not in (0, 127):
        difference = (difference_raw - 1) * 25 * (-1 if me_field(message, 49, 1) else 1)

    return {
        "subtype": subtype,
        "speed_kt": speed,
        "track_deg": track,
        "heading_deg": heading,
        "speed_type": speed_type,
        "vertical_rate_fpm": vertical_rate,
        "vertical_rate_source": "barometric" if me_field(message, 36, 1) else "GNSS",
        "gnss_baro_diff_ft": difference,
        "type_code": tc,
    }


def decode_movement(code: int) -> float | None:
    """Decode the 7-bit surface movement field into knots."""
    if code == 0 or code >= 125:
        return None
    if code == 1:
        return 0.0
    if code <= 8:
        return 0.125 * (code - 1)
    if code <= 12:
        return 1.0 + 0.25 * (code - 9)
    if code <= 38:
        return 2.0 + 0.5 * (code - 13)
    if code <= 93:
        return 15.0 + (code - 39)
    if code <= 108:
        return 70.0 + 2.0 * (code - 94)
    if code <= 123:
        return 100.0 + 5.0 * (code - 109)
    return 175.0


def decode_surface_position(message: Message) -> dict[str, Any]:
    """Decode the movement and ground track of a surface position message."""
    tc = type_code(message)
    if not 5 <= tc <= 8:
        raise ValueError(f"{message.raw}: not a surface position message (TC={tc})")
    track_valid = bool(me_field(message, 13, 1))
    return {
        "type_code": tc,
        "movement_kt": decode_movement(me_field(message, 6, 7)),
        "track_deg": me_field(message, 14, 7) * 360.0 / 128.0 if track_valid else None,
        "track_valid": track_valid,
        "even": not me_field(message, 22, 1),
    }



FLIGHT_STATUS_NAMES: dict[int, str] = {
    0: "airborne, no alert",
    1: "on ground, no alert",
    2: "airborne, alert",
    3: "on ground, alert",
    4: "alert and SPI",
    5: "no alert, SPI",
    6: "reserved",
    7: "not assigned",
}


def decode_altitude_code(encoded: int) -> dict[str, Any]:
    """Decode the 13-bit altitude code of a DF 4 / DF 20 reply."""
    if encoded == 0:
        return {"value": None, "unit": None, "note": "no altitude information"}
    if encoded & 0x40:  # M bit: metric altitude
        metres = ((encoded & 0x1F80) >> 1) | (encoded & 0x3F)
        return {"value": metres, "unit": "m", "note": None}
    if encoded & 0x10:  # Q bit: 25 ft steps
        steps = ((encoded & 0x1F80) >> 2) | ((encoded & 0x20) >> 1) | (encoded & 0xF)
        return {"value": steps * 25 - 1000, "unit": "ft", "note": None}
    return {
        "value": None,
        "unit": "ft",
        "note": "Gillham-coded altitude (100 ft steps) is not implemented",
    }


def decode_squawk(encoded: int) -> str:
    """Decode the 13-bit identity code into a four-digit octal squawk.

    Each digit is built from its A/B/C/D triplet with the standard 4-2-1
    weights: the high bit of the digit (A4, B4, C4, D4) is the 4, the middle
    bit (A2, ...) the 2, and the low bit (A1, ...) the 1.
    """
    def digit(four: int, two: int, one: int) -> int:
        return ((encoded >> four) & 1) * 4 + ((encoded >> two) & 1) * 2 + (
            (encoded >> one) & 1
        )

    # Field layout, MSB first: C1 A1 C2 A2 C4 A4 X B1 D1 B2 D2 B4 D4
    a = digit(7, 9, 11)
    b = digit(1, 3, 5)
    c = digit(8, 10, 12)
    d = digit(0, 2, 4)
    return f"{a}{b}{c}{d}"


def decode_surveillance(message: Message) -> dict[str, Any]:
    """Decode a DF 4 (altitude) or DF 5 (identity) surveillance reply."""
    if message.df not in (4, 5):
        raise ValueError(
            f"{message.raw}: not a surveillance reply (DF={message.df})"
        )
    bits = message.bits
    status = field(bits, 6, 3)
    encoded = field(bits, 20, 13)
    result: dict[str, Any] = {
        "downlink_format": message.df,
        "flight_status": FLIGHT_STATUS_NAMES.get(status, "reserved"),
        "downlink_request": field(bits, 9, 5),
        "utility_message": field(bits, 14, 6),
    }
    if message.df == 4:
        result["altitude"] = decode_altitude_code(encoded)
    else:
        result["squawk"] = decode_squawk(encoded)
    return result
