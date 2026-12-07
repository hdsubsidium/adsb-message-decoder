"""Compact Position Reporting (CPR) decoding.

CPR transmits a position as the fraction of a latitude/longitude cell. Even and
odd frames use grids of different size, so a pair of frames can be combined into
one globally unambiguous position; a single frame can be resolved locally when a
nearby reference position (receiver, airport) is known.

References
----------
* RTCA DO-260B / ICAO Annex 10, Volume IV, Appendix C
* Junzi Sun, "The 1090 MHz Riddle", 2nd ed., chapters 4 and 5
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, cos, floor, isfinite, pi

from .decoders import is_airborne_position, me_field, type_code
from .message import Message

NZ = 15
CPR_SCALE = 1 << 17  # 131072, the width of the encoded fraction


class CPRError(ValueError):
    """Raised when a CPR frame or pair cannot be decoded."""


@dataclass(frozen=True)
class CPRFrame:
    """The CPR fields of one position message."""

    lat_cpr: int
    lon_cpr: int
    odd: bool
    surface: bool

    @property
    def lat_fraction(self) -> float:
        return self.lat_cpr / CPR_SCALE

    @property
    def lon_fraction(self) -> float:
        return self.lon_cpr / CPR_SCALE

    @property
    def format_name(self) -> str:
        return "odd" if self.odd else "even"


def nl(latitude: float) -> int:
    """Number of longitude zones at *latitude* (the CPR NL function)."""
    value = abs(latitude)
    if value == 0:
        return 59
    if value == 87:
        return 2
    if value > 87:
        return 1
    numerator = 1 - cos(pi / (2 * NZ))
    denominator = cos(pi / 180 * value) ** 2
    argument = 1 - numerator / denominator
    argument = min(1.0, max(-1.0, argument))
    return floor(2 * pi / acos(argument))


def cpr_from_message(message: Message) -> CPRFrame:
    """Extract the CPR fields of an airborne or surface position message."""
    tc = type_code(message)
    if 5 <= tc <= 8:
        surface = True
    elif is_airborne_position(message):
        surface = False
    else:
        raise CPRError(f"{message.raw}: not a position message (TC={tc})")
    return CPRFrame(
        lat_cpr=me_field(message, 23, 17),
        lon_cpr=me_field(message, 40, 17),
        odd=bool(me_field(message, 22, 1)),
        surface=surface,
    )


def _check_pair(even: CPRFrame, odd: CPRFrame) -> None:
    if even.odd or not odd.odd:
        raise CPRError("global decoding needs one even and one odd frame")
    if even.surface != odd.surface:
        raise CPRError("global decoding cannot mix airborne and surface frames")


def _validate_reference(lat_ref: float, lon_ref: float) -> None:
    if not (isfinite(lat_ref) and isfinite(lon_ref)):
        raise CPRError("reference position must be finite")
    if not -90.0 <= lat_ref <= 90.0:
        raise CPRError("reference latitude must be between -90 and 90")


def _normalise_longitude(lon: float) -> float:
    lon = lon % 360.0
    return lon - 360.0 if lon >= 180.0 else lon


def global_position(
    even: CPRFrame,
    odd: CPRFrame,
    *,
    latest: str,
    reference: tuple[float, float] | None = None,
) -> tuple[float, float]:
    """Decode a globally unambiguous position from an even/odd frame pair.

    *latest* names the frame that arrived last ("even" or "odd"), because the
    latitude and longitude of the newest frame are the ones reported. Surface
    frames repeat every quarter of the globe, so they need *reference*.
    """
    _check_pair(even, odd)
    if latest not in ("even", "odd"):
        raise ValueError("latest must be 'even' or 'odd'")

    surface = even.surface
    if reference is not None:
        _validate_reference(reference[0], reference[1])
    if surface and reference is None:
        raise CPRError("surface position decoding requires a reference position")

    span = 90.0 if surface else 360.0
    dlat_even = span / 60.0
    dlat_odd = span / 59.0

    j = floor(59 * even.lat_fraction - 60 * odd.lat_fraction + 0.5)
    lat_even = dlat_even * (j % 60 + even.lat_fraction)
    lat_odd = dlat_odd * (j % 59 + odd.lat_fraction)

    if not surface:
        if lat_even >= 270:
            lat_even -= 360
        if lat_odd >= 270:
            lat_odd -= 360
    else:
        # Surface latitudes are encoded over 90 degrees, so each frame has two
        # candidates (northern and southern) that are 90 degrees apart. Resolve
        # the hemisphere of *both* frames before comparing their NL zones: the
        # zone count depends on the absolute latitude, and comparing the raw
        # northern candidates can accept or reject the wrong pair.
        assert reference is not None
        lat_even = min(
            (lat_even, lat_even - 90.0), key=lambda candidate: abs(candidate - reference[0])
        )
        lat_odd = min(
            (lat_odd, lat_odd - 90.0), key=lambda candidate: abs(candidate - reference[0])
        )

    if nl(lat_even) != nl(lat_odd):
        raise CPRError(
            "even and odd frames fall in different longitude zones; "
            "wait for another pair"
        )

    latitude = lat_even if latest == "even" else lat_odd
    if abs(latitude) > 90:
        raise CPRError("decoded latitude is outside the valid range")

    zones = max(nl(latitude) - (1 if latest == "odd" else 0), 1)
    dlon = span / zones
    m = floor(
        even.lon_fraction * (nl(latitude) - 1) - odd.lon_fraction * nl(latitude) + 0.5
    )
    lon_fraction = even.lon_fraction if latest == "even" else odd.lon_fraction
    longitude = dlon * (m % zones + lon_fraction)

    if surface:
        assert reference is not None
        candidates = [(longitude + 90.0 * step) % 360.0 for step in range(4)]
        reference_lon = reference[1] % 360.0
        longitude = min(
            candidates,
            key=lambda candidate: min(
                (candidate - reference_lon) % 360.0, (reference_lon - candidate) % 360.0
            ),
        )

    return latitude, _normalise_longitude(longitude)


def local_position(
    frame: CPRFrame, lat_ref: float, lon_ref: float
) -> tuple[float, float]:
    """Decode one frame against a nearby reference position.

    Airborne frames require the reference within about 180 NM, surface frames
    within about 45 NM of the true position.
    """
    _validate_reference(lat_ref, lon_ref)
    span = 90.0 if frame.surface else 360.0
    offset = 1 if frame.odd else 0

    dlat = span / (60.0 - offset)
    j = floor(lat_ref / dlat) + floor(
        0.5 + (lat_ref % dlat) / dlat - frame.lat_fraction
    )
    latitude = dlat * (j + frame.lat_fraction)

    zones = max(nl(latitude) - offset, 1)
    dlon = span / zones
    m = floor(lon_ref / dlon) + floor(
        0.5 + (lon_ref % dlon) / dlon - frame.lon_fraction
    )
    longitude = dlon * (m + frame.lon_fraction)

    if abs(latitude) > 90:
        raise CPRError("decoded latitude is outside the valid range")
    return latitude, _normalise_longitude(longitude)
