"""Hex and bit-string helpers.

Mode S messages are transmitted as bytes but every field is defined by bit
position, so the decoder works on a plain bit string and converts at the edges.
All bit positions in this package are 1-based, matching the protocol documents.
"""

from __future__ import annotations

import re

_HEX_RE = re.compile(r"^[0-9A-Fa-f]+$")


def normalize_hex(text: str) -> str:
    """Return upper-case hex digits, stripping *frame markers* and whitespace."""
    if not isinstance(text, str):
        raise ValueError("message must be a string")
    stripped = text.strip()
    if stripped.startswith("*"):
        stripped = stripped[1:]
    if stripped.endswith(";"):
        stripped = stripped[:-1]
    digits = "".join(stripped.split())
    if not digits:
        raise ValueError("empty message")
    if not _HEX_RE.match(digits):
        raise ValueError(f"{text!r} is not hexadecimal")
    return digits.upper()


def to_bits(value: int | str, width: int | None = None) -> str:
    """Render a value as a bit string, keeping leading zeros when *width* is given."""
    if isinstance(value, str):
        number = int(value, 16)
    else:
        number = value
    if number < 0:
        raise ValueError("bit strings cannot represent negative values")
    if width is None:
        width = max(1, number.bit_length())
    if number >= (1 << width):
        raise ValueError(f"{number} does not fit in {width} bits")
    return format(number, f"0{width}b")


def field(bits: str, start: int, length: int) -> int:
    """Read *length* bits starting at 1-based position *start*."""
    if start < 1 or length < 1 or start - 1 + length > len(bits):
        raise ValueError(f"bit range {start}..{start + length - 1} outside {len(bits)} bits")
    return int(bits[start - 1 : start - 1 + length], 2)
