"""Command line entry point: decode a message list and print a report."""

from __future__ import annotations

import argparse
import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any

from .decode import DecodedMessage
from .inputfile import Record, parse_records
from .render import render_report, summarise, summary_line
from .resolve import PositionFix, local_positions, resolve_positions

BUNDLED_SAMPLE = "bundled sample (data/sample_messages.txt)"
USAGE_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adsb-decode",
        description=(
            "Decode a text list of Mode S / ADS-B frames offline. "
            "Without an input file the bundled sample list is used."
        ),
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="message list to decode; defaults to the bundled sample",
    )
    parser.add_argument(
        "--ref",
        metavar="LAT,LON",
        help="reference position (decimal degrees) for local and surface decoding",
    )
    parser.add_argument(
        "--json", action="store_true", dest="as_json", help="emit JSON instead of a report"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit with status 1 if any frame fails its parity check or cannot be parsed",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="print only the summary line"
    )
    return parser


def _parse_reference(value: str) -> tuple[float, float]:
    parts = value.split(",")
    if len(parts) != 2:
        raise ValueError("expected LAT,LON")
    try:
        latitude, longitude = (float(part) for part in parts)
    except ValueError as exc:
        raise ValueError("latitude and longitude must be decimal degrees") from exc
    if not -90.0 <= latitude <= 90.0:
        raise ValueError("latitude must be between -90 and 90")
    if not -180.0 <= longitude <= 180.0:
        raise ValueError("longitude must be between -180 and 180")
    return latitude, longitude


def _bundled_sample_text() -> str:
    return files("adsb_decoder").joinpath("data/sample_messages.txt").read_text(encoding="utf-8")


def _message_payload(record: Record) -> dict[str, Any]:
    if record.decoded is None:
        return {
            "line": record.line_no,
            "timestamp": record.timestamp,
            "raw": record.raw,
            "error": record.error,
        }
    decoded: DecodedMessage = record.decoded
    return {
        "line": record.line_no,
        "timestamp": record.timestamp,
        "raw": decoded.raw,
        "df": decoded.df,
        "df_name": decoded.df_name,
        "ca": decoded.ca,
        "cf": decoded.cf,
        "icao": decoded.icao,
        "address": decoded.address,
        "address_type": decoded.address_type,
        "kind": decoded.kind,
        "type_code": decoded.type_code,
        "parity": decoded.parity.status,
        "recovered_address": decoded.parity.recovered_address,
        "fields": decoded.fields,
        "notes": decoded.notes,
    }


def _fix_payload(fix: PositionFix) -> dict[str, Any]:
    return {
        "icao": fix.icao if fix.address_type == "icao" else None,
        "address": fix.icao,
        "latitude": round(fix.latitude, 6),
        "longitude": round(fix.longitude, 6),
        "method": fix.method,
        "surface": fix.surface,
        "address_type": fix.address_type,
        "latest_raw": fix.latest_raw,
        "other_raw": fix.other_raw,
        "timestamp": fix.timestamp,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    reference: tuple[float, float] | None = None
    if args.ref is not None:
        try:
            reference = _parse_reference(args.ref)
        except ValueError as exc:
            print(f"error: --ref {args.ref}: {exc}", file=sys.stderr)
            return USAGE_ERROR

    if args.input is None:
        source = BUNDLED_SAMPLE
        text = _bundled_sample_text()
    else:
        source = str(Path(args.input))
        try:
            text = Path(args.input).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read {source}: {exc}", file=sys.stderr)
            return USAGE_ERROR

    records = parse_records(text)
    fixes = resolve_positions(records, reference) + local_positions(records, reference)

    if args.as_json:
        payload = {
            "source": source,
            "reference": reference,
            "messages": [_message_payload(record) for record in records],
            "fixes": [_fix_payload(fix) for fix in fixes],
            "summary": summarise(records, fixes),
        }
        print(json.dumps(payload, indent=2, allow_nan=False))
    elif args.quiet:
        print(summary_line(records, fixes))
    else:
        print(render_report(records, fixes, source=source, reference=reference))

    problems = summarise(records, fixes)["problems"]
    if args.strict and problems:
        return 1
    return 0
