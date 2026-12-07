"""Turning position frames into fixes: global pairs and local single frames."""

from __future__ import annotations

from dataclasses import dataclass

from .cpr import CPRFrame, CPRError, global_position, local_position
from .inputfile import Record

AIRBORNE_WINDOW_SECONDS = 10.0
SURFACE_WINDOW_SECONDS = 25.0
POSITION_KINDS = ("airborne_position", "surface_position")


@dataclass(frozen=True)
class PositionFix:
    """A decoded latitude/longitude with its provenance.

    ``icao`` holds the transmitted address. It is only an ICAO address when
    ``address_type`` is ``"icao"``; DF 18 CF 1 frames carry a non-ICAO
    (self-assigned) address under the same field.
    """

    icao: str
    latitude: float
    longitude: float
    method: str
    surface: bool
    address_type: str
    latest_raw: str
    timestamp: float | None
    other_raw: str | None


def _frame_from_record(record: Record) -> CPRFrame | None:
    decoded = record.decoded
    if decoded is None or decoded.kind not in POSITION_KINDS:
        return None
    if decoded.parity.status == "corrupt":
        return None
    cpr = decoded.fields["cpr"]
    return CPRFrame(
        lat_cpr=cpr["lat_cpr"],
        lon_cpr=cpr["lon_cpr"],
        odd=not cpr["even"],
        surface=cpr["surface"],
    )


def resolve_positions(
    records: list[Record],
    reference: tuple[float, float] | None = None,
    *,
    airborne_window: float = AIRBORNE_WINDOW_SECONDS,
    surface_window: float = SURFACE_WINDOW_SECONDS,
) -> list[PositionFix]:
    """Pair even and odd frames of the same aircraft into global fixes.

    Frames without timestamps are paired in file order; when timestamps exist
    the pair must be no older than the CPR window (10 s airborne, 25 s surface).
    Surface frames additionally need *reference* to resolve the quarter-globe
    ambiguity.
    """
    slots: dict[
        tuple[str | None, str | None, bool], dict[bool, tuple[Record, CPRFrame]]
    ] = {}
    fixes: list[PositionFix] = []

    for record in records:
        frame = _frame_from_record(record)
        if frame is None:
            continue
        decoded = record.decoded
        assert decoded is not None
        # The address namespace is part of the key: a DF 18 CF 1 non-ICAO
        # address that happens to equal an ICAO address must not pair with it.
        key = (decoded.address, decoded.address_type, frame.surface)
        slot = slots.setdefault(key, {})
        counterpart = slot.get(not frame.odd)

        if counterpart is not None:
            other_record, other_frame = counterpart
            window = surface_window if frame.surface else airborne_window
            if (
                record.timestamp is not None
                and other_record.timestamp is not None
                and abs(record.timestamp - other_record.timestamp) > window
            ):
                slot[frame.odd] = (record, frame)
                continue

            even_frame, odd_frame = (
                (other_frame, frame) if other_frame.odd is False else (frame, other_frame)
            )
            even_record = other_record if even_frame is other_frame else record
            odd_record = record if even_frame is other_frame else other_record

            if record.timestamp is not None and other_record.timestamp is not None:
                latest = "even" if even_record.timestamp >= odd_record.timestamp else "odd"
            else:
                latest = "odd" if frame.odd else "even"

            try:
                latitude, longitude = global_position(
                    even_frame, odd_frame, latest=latest, reference=reference
                )
            except CPRError:
                # Keep the frame that just arrived: the frame it replaces may
                # be stale or in another longitude zone, while this one can
                # still pair with the next frame of the opposite parity.
                slot[frame.odd] = (record, frame)
                continue

            latest_record = even_record if latest == "even" else odd_record
            other_side = odd_record if latest == "even" else even_record
            assert latest_record.decoded is not None and other_side.decoded is not None
            fixes.append(
                PositionFix(
                    icao=decoded.address or "unknown",
                    latitude=latitude,
                    longitude=longitude,
                    method="global",
                    surface=frame.surface,
                    address_type=decoded.address_type or "unknown",
                    latest_raw=latest_record.decoded.raw,
                    timestamp=latest_record.timestamp,
                    other_raw=other_side.decoded.raw,
                )
            )
            slot.clear()
        else:
            slot[frame.odd] = (record, frame)

    return fixes


def local_positions(
    records: list[Record], reference: tuple[float, float] | None
) -> list[PositionFix]:
    """Decode every position frame against a reference position."""
    if reference is None:
        return []
    fixes: list[PositionFix] = []
    for record in records:
        frame = _frame_from_record(record)
        if frame is None:
            continue
        try:
            latitude, longitude = local_position(frame, reference[0], reference[1])
        except CPRError:
            continue
        decoded = record.decoded
        assert decoded is not None
        fixes.append(
            PositionFix(
                icao=decoded.address or "unknown",
                latitude=latitude,
                longitude=longitude,
                method="local",
                surface=frame.surface,
                address_type=decoded.address_type or "unknown",
                latest_raw=decoded.raw,
                timestamp=record.timestamp,
                other_raw=None,
            )
        )
    return fixes
