"""Reading message lists: one frame per line, optional timestamp, # comments."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from .decode import DecodedMessage, decode
from .message import MessageFormatError


@dataclass(frozen=True)
class Record:
    """One input line, with its decoded frame or the reason it failed."""

    line_no: int
    timestamp: float | None
    raw: str
    decoded: DecodedMessage | None
    error: str | None


def parse_records(text: str) -> list[Record]:
    """Parse a message list. Bad lines become records with an ``error``."""
    records: list[Record] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        content = line.split("#", 1)[0].strip()
        if not content:
            continue
        tokens = content.split()

        timestamp: float | None = None
        error: str | None = None
        if len(tokens) == 2:
            try:
                value = float(tokens[0])
            except ValueError:
                error = "expected 'timestamp message' or a bare message"
            else:
                if isfinite(value):
                    timestamp = value
                else:
                    error = "timestamp must be a finite number"
        elif len(tokens) > 2:
            error = "too many fields; put a '#' before any trailing comment"

        raw = tokens[-1]
        decoded: DecodedMessage | None = None
        if error is None:
            try:
                decoded = decode(raw)
            except (MessageFormatError, ValueError) as exc:
                error = str(exc)

        records.append(
            Record(
                line_no=line_no,
                timestamp=timestamp,
                raw=raw,
                decoded=decoded,
                error=error,
            )
        )
    return records


def read_records(path: str | Path) -> list[Record]:
    """Read and parse a message list from disk."""
    return parse_records(Path(path).read_text(encoding="utf-8"))
