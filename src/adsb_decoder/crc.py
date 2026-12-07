"""Mode S CRC-24 parity, validity classification and address recovery.

The generator polynomial is

    G(x) = x^24+x^23+x^22+x^21+x^20+x^19+x^18+x^17+x^16+x^15
           +x^14+x^13+x^12+x^10+x^3+1        (0x1FFF409)

Two related quantities are used in this module:

``crc_remainder``
    The remainder of the *received* frame divided by G, without padding. It is
    zero for an intact extended squitter, which is the classical receiver test.

``recover_address``
    The parity that the transmitter generated (payload times x^24, modulo G)
    XORed with the received parity field. For address-parity formats this
    yields the 24-bit ICAO address.
"""

from __future__ import annotations

from dataclasses import dataclass

from .bits import normalize_hex
from .message import Message

GENERATOR = 0x1FFF409
PARITY_MASK = 0xFFFFFF

# Formats whose parity field is the plain CRC remainder.
PLAIN_PARITY_FORMATS = frozenset({17, 18})
# Formats whose parity field is overlaid with the ICAO address.
ADDRESS_PARITY_FORMATS = frozenset({0, 4, 5, 16, 20, 21, 24})
# DF 11 overlays a 7-bit interrogator identifier, so small remainders are valid.
INTERROGATOR_MASK = 0x7F


@dataclass(frozen=True)
class ParityCheck:
    """Outcome of the parity test for one frame."""

    status: str  # "ok", "corrupt", "unverifiable" or "unknown"
    remainder: int
    detail: str
    recovered_address: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def crc_remainder(text: str) -> int:
    """Return the 24-bit CRC remainder of a frame (zero when intact)."""
    digits = normalize_hex(text)
    value = int(digits, 16)
    nbits = len(digits) * 4
    if nbits < 24:
        return value
    for index in range(nbits - 24):
        top = nbits - 1 - index
        if value >> top & 1:
            value ^= GENERATOR << (top - 24)
    return value & PARITY_MASK


def generated_parity(text: str) -> int:
    """Return the parity a transmitter would append to *text* (payload only)."""
    digits = normalize_hex(text)
    value = int(digits, 16)
    nbits = len(digits) * 4
    register = value << 24
    for index in range(nbits - 1, -1, -1):
        if register >> (index + 24) & 1:
            register ^= GENERATOR << index
    return register & PARITY_MASK


def recover_address(text: str) -> str:
    """Recover the 24-bit address from an address-parity frame."""
    digits = normalize_hex(text)
    if len(digits) < 8:
        raise ValueError("frame is too short to carry an address overlay")
    payload, parity = digits[:-6], int(digits[-6:], 16)
    return f"{generated_parity(payload) ^ parity:06X}"


def check_parity(message: Message) -> ParityCheck:
    """Classify the parity field of *message*.

    Extended squitter parity can be checked offline: the remainder must be 0.
    Address-parity replies cannot be verified without knowing the aircraft, so
    the recovered address is reported instead.
    """
    remainder = crc_remainder(message.raw)

    if message.df in PLAIN_PARITY_FORMATS:
        if remainder == 0:
            return ParityCheck("ok", 0, "CRC remainder is zero")
        return ParityCheck("corrupt", remainder, "CRC remainder is non-zero: bit error")

    if message.df == 11:
        if remainder <= INTERROGATOR_MASK:
            return ParityCheck(
                "ok",
                remainder,
                f"interrogator identifier {remainder} overlaid on parity",
            )
        return ParityCheck("corrupt", remainder, "remainder exceeds the 7-bit overlay")

    if message.df in ADDRESS_PARITY_FORMATS:
        address = recover_address(message.raw)
        detail = "address parity: integrity cannot be verified without the address"
        if message.df in (20, 21):
            detail += "; a Comm-B data-parity overlay changes the recovered address"
        return ParityCheck("unverifiable", remainder, detail, address)

    return ParityCheck("unknown", remainder, "parity is not defined for this format")
