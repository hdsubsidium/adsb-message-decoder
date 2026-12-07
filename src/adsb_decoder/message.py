"""Mode S frame parsing: downlink format, address, payload and parity.

References
----------
* ICAO Annex 10, Volume IV, Chapter 3 (Mode S formats)
* Junzi Sun, "The 1090 MHz Riddle", 2nd ed., chapters 7 and 8
"""

from __future__ import annotations

from dataclasses import dataclass

from .bits import field, normalize_hex, to_bits

# Downlink formats that are only defined for 112-bit (long) frames.
LONG_FORMATS = frozenset({16, 17, 18, 19, 20, 21, 24})

DF_NAMES = {
    0: "short air-air surveillance",
    4: "surveillance, altitude reply",
    5: "surveillance, identity reply",
    11: "all-call reply",
    16: "long air-air surveillance",
    17: "extended squitter (ADS-B)",
    18: "extended squitter (non-transponder)",
    19: "military extended squitter",
    20: "Comm-B, altitude reply",
    21: "Comm-B, identity reply",
    24: "Comm-D extended length message",
}

# DF 18 bits 6-8 are a control field (CF), not the DF 17 capability (CA).
# Only CF 0 and CF 1 carry a plain ADS-B extended squitter payload; the other
# values are TIS-B or rebroadcast formats that this decoder does not implement.
DF18_CONTROL_FIELDS: dict[int, str] = {
    0: "ADS-B ES/NT device with an ICAO 24-bit address",
    1: "ADS-B ES/NT device with a non-ICAO address",
    2: "TIS-B fine format",
    3: "TIS-B coarse format",
    4: "TIS-B management message",
    5: "TIS-B relay of an ADS-B message",
    6: "ADS-B rebroadcast",
    7: "reserved",
}
DF18_SUPPORTED_CONTROL_FIELDS = frozenset({0, 1})


class MessageFormatError(ValueError):
    """Raised when a string cannot be a Mode S frame."""


@dataclass(frozen=True)
class Message:
    """One parsed Mode S downlink frame."""

    raw: str
    bits: str
    df: int
    ca: int | None
    icao: str | None
    me: int | None
    parity_field: int
    cf: int | None = None
    address: str | None = None
    address_type: str | None = None

    @property
    def length_bits(self) -> int:
        return len(self.bits)

    @property
    def df_name(self) -> str:
        return DF_NAMES.get(self.df, "unknown or reserved downlink format")


def parse(text: str) -> Message:
    """Split a hex frame into its header, payload and parity fields."""
    try:
        raw = normalize_hex(text)
    except ValueError as exc:
        raise MessageFormatError(str(exc)) from exc

    if len(raw) not in (14, 28):
        raise MessageFormatError(
            f"frame must be 14 or 28 hex digits (56 or 112 bits), got {len(raw)}"
        )

    bits = to_bits(raw, len(raw) * 4)
    df = field(bits, 1, 5)

    if len(raw) == 14 and df in LONG_FORMATS:
        raise MessageFormatError(f"DF {df} requires a 112-bit frame, got a 56-bit one")
    if len(raw) == 28 and df not in LONG_FORMATS:
        raise MessageFormatError(f"DF {df} requires a 56-bit frame, got a 112-bit one")

    ca: int | None = None
    cf: int | None = None
    icao: str | None = None
    address: str | None = None
    address_type: str | None = None
    me: int | None = None

    if df in (11, 17):
        ca = field(bits, 6, 3)
        address = f"{field(bits, 9, 24):06X}"
        icao = address
        address_type = "icao"
    elif df == 18:
        cf = field(bits, 6, 3)
        address = f"{field(bits, 9, 24):06X}"
        if cf == 0:
            icao = address
            address_type = "icao"
        elif cf == 1:
            address_type = "non-icao"
        # CF 2-7 are TIS-B/rebroadcast formats: the 24-bit field is not
        # necessarily an ICAO address, so no namespace is claimed.
    if df in (17, 18):
        me = field(bits, 33, 56)

    parity_field = field(bits, len(bits) - 23, 24)
    return Message(
        raw=raw,
        bits=bits,
        df=df,
        ca=ca,
        cf=cf,
        icao=icao,
        address=address,
        address_type=address_type,
        me=me,
        parity_field=parity_field,
    )
