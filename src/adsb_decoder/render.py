"""Human-readable rendering of decoded frames and fixes."""

from __future__ import annotations

from typing import Any

from .decode import DecodedMessage
from .inputfile import Record
from .resolve import PositionFix

# One-line statuses used in the per-frame header.
PARITY_LABELS = {
    "ok": "parity ok",
    "corrupt": "parity FAILED",
    "unverifiable": "parity not verifiable",
    "unknown": "parity unknown",
}


def _number(value: Any, digits: int = 1, unit: str = "") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return f"{value}{unit}"
    return f"{value:.{digits}f}{unit}"


def _coordinate(value: float, positive: str, negative: str) -> str:
    return f"{abs(value):.5f} {positive if value >= 0 else negative}"


def _altitude_text(altitude: dict[str, Any]) -> str:
    if altitude.get("value") is None:
        return altitude.get("note") or "no altitude"
    return f"{_number(altitude['value'], 0, ' ' + altitude['unit'])}"


def detail_line(decoded: DecodedMessage) -> str:
    """Describe the decoded payload in one line."""
    kind = decoded.kind
    fields = decoded.fields

    if kind == "identification":
        return (
            f"aircraft identification (TC {fields['type_code']}): "
            f"callsign {fields['callsign']}; "
            f"category {fields['category_code']} ({fields['category']})"
        )

    if kind == "airborne_position":
        altitude = fields["altitude"]
        cpr = fields["cpr"]
        return (
            f"airborne position, {altitude['source']} altitude (TC {altitude['type_code']}): "
            f"{_altitude_text(altitude)}, CPR {'odd' if not cpr['even'] else 'even'} "
            f"(lat {cpr['lat_cpr']}, lon {cpr['lon_cpr']})"
        )

    if kind == "surface_position":
        surface = fields["surface"]
        return (
            f"surface position (TC {surface['type_code']}): "
            f"{_number(surface['movement_kt'], 1, ' kt')}, "
            f"track {_number(surface['track_deg'], 1, ' deg')}"
        )

    if kind == "airborne_velocity":
        velocity = fields["velocity"]
        angle = (
            ("track", velocity["track_deg"])
            if velocity["speed_type"] == "GS"
            else ("heading", velocity["heading_deg"])
        )
        return (
            f"airborne velocity (TC 19, subtype {velocity['subtype']}): "
            f"{_number(velocity['speed_kt'], 1, ' kt')} {velocity['speed_type']}, "
            f"{angle[0]} {_number(angle[1], 2, ' deg')}, "
            f"vertical rate {_number(velocity['vertical_rate_fpm'], 0, ' ft/min')} "
            f"(source: {velocity['vertical_rate_source']})"
        )

    if kind == "surveillance_altitude":
        altitude = fields["altitude"]
        return (
            f"surveillance altitude reply (DF 4): {fields['flight_status']}, "
            f"altitude {_altitude_text(altitude)}"
        )

    if kind == "surveillance_identity":
        return (
            f"surveillance identity reply (DF 5): {fields['flight_status']}, "
            f"squawk {fields['squawk']}"
        )

    if kind == "all_call":
        return f"all-call reply (DF 11): transponder capability {fields['capability']}"

    if kind == "comm_b":
        return "Comm-B reply (DF 20/21): BDS payload not decoded"

    return decoded.notes[0] if decoded.notes else "no detail available"


def render_record(record: Record, index: int) -> list[str]:
    """Render one input line as a two- or three-line block."""
    stamp = (
        f"{record.timestamp:>14.1f}" if record.timestamp is not None else f"{'-':>14}"
    )
    header = f"[{index:>2}] t={stamp} {record.raw}"

    if record.decoded is None:
        return [header, f"     error: {record.error}"]

    decoded = record.decoded
    status = PARITY_LABELS.get(decoded.parity.status, decoded.parity.status)
    if decoded.icao:
        ident = f"ICAO {decoded.icao}"
    elif decoded.address and decoded.address_type == "non-icao":
        ident = f"non-ICAO address {decoded.address}"
    elif decoded.address:
        ident = f"address {decoded.address}"
    else:
        ident = "address unknown"
    if decoded.df == 18:
        control = f"CF {decoded.cf if decoded.cf is not None else '-'}"
    else:
        control = f"CA {decoded.ca if decoded.ca is not None else '-'}"
    lines = [
        header,
        f"     DF {decoded.df:>2}  {decoded.df_name}  "
        f"{control}  {ident}  {status}",
        f"     {detail_line(decoded)}",
    ]
    lines.extend(f"     note: {note}" for note in decoded.notes)
    return lines


def render_fix(fix: PositionFix) -> str:
    """Render one position fix as a single line."""
    plane = "surface" if fix.surface else "airborne"
    other = f" + {fix.other_raw}" if fix.other_raw else ""
    address = fix.icao if fix.address_type != "non-icao" else f"{fix.icao} (non-ICAO)"
    return (
        f"  {address}  {fix.method:<6} {plane:<8} "
        f"{_coordinate(fix.latitude, 'N', 'S')}, {_coordinate(fix.longitude, 'E', 'W')}"
        f"  from {fix.latest_raw}{other}"
    )


def summarise(records: list[Record], fixes: list[PositionFix]) -> dict[str, int]:
    """Count the outcomes of a run."""
    decoded = [record.decoded for record in records if record.decoded is not None]
    corrupt = sum(1 for item in decoded if item.parity.status == "corrupt")
    unverifiable = sum(1 for item in decoded if item.parity.status == "unverifiable")
    rejected = sum(1 for record in records if record.error is not None)
    return {
        "frames": len(records),
        "decoded": len(decoded),
        "corrupt": corrupt,
        "unverifiable": unverifiable,
        "rejected": rejected,
        "fixes": len(fixes),
        "problems": corrupt + rejected,
    }


def summary_line(records: list[Record], fixes: list[PositionFix]) -> str:
    counts = summarise(records, fixes)
    return (
        f"Summary: {counts['frames']} frame(s), {counts['decoded']} decoded, "
        f"{counts['corrupt']} corrupt, {counts['unverifiable']} parity not verifiable, "
        f"{counts['rejected']} line(s) rejected, {counts['fixes']} position fix(es), "
        f"{counts['problems']} problem(s)"
    )


def render_report(
    records: list[Record],
    fixes: list[PositionFix],
    *,
    source: str,
    reference: tuple[float, float] | None = None,
) -> str:
    """Render the full report: per-frame blocks, fixes, then the summary."""
    lines = [f"ADS-B / Mode S decode report  ({source})"]
    if reference:
        lines.append(
            f"reference position: {reference[0]:.5f}, {reference[1]:.5f} "
            "(used for local decoding)"
        )
    lines.append("")

    for index, record in enumerate(records, start=1):
        lines.extend(render_record(record, index))

    lines.append("")
    if fixes:
        lines.append(f"Positions ({len(fixes)})")
        lines.extend(render_fix(fix) for fix in fixes)
        unique = {(round(fix.latitude, 5), round(fix.longitude, 5)) for fix in fixes}
        lines.append(f"  distinct positions: {len(unique)}")
    else:
        lines.append("Positions: none resolved")
        if any(
            record.decoded is not None
            and record.decoded.kind in ("airborne_position", "surface_position")
            for record in records
        ):
            lines.append(
                "  hint: even and odd frames of one aircraft are needed; "
                "surface pairs also need --ref"
            )

    lines.append("")
    lines.append(summary_line(records, fixes))
    return "\n".join(lines)
