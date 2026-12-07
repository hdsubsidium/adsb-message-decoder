"""One-call decoding: parse a frame, check its parity and decode its payload."""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field
from typing import Any

from .cpr import cpr_from_message
from .crc import ParityCheck, check_parity
from .decoders import (
    decode_altitude,
    decode_identification,
    decode_surface_position,
    decode_velocity,
    decode_surveillance,
    type_code,
    type_code_name,
)
from .message import (
    DF18_CONTROL_FIELDS,
    DF18_SUPPORTED_CONTROL_FIELDS,
    Message,
    parse,
)


@dataclass(frozen=True)
class DecodedMessage:
    """Everything this project can say about one frame."""

    raw: str
    df: int
    df_name: str
    ca: int | None
    cf: int | None
    icao: str | None
    address: str | None
    address_type: str | None
    type_code: int | None
    kind: str
    parity: ParityCheck
    fields: dict[str, Any] = dataclass_field(default_factory=dict)
    notes: list[str] = dataclass_field(default_factory=list)


def _decode_extended_squitter(message: Message, notes: list[str]) -> tuple[str, dict[str, Any]]:
    tc = type_code(message)
    if 1 <= tc <= 4:
        return "identification", decode_identification(message)
    if 5 <= tc <= 8:
        frame = cpr_from_message(message)
        return "surface_position", {
            "surface": decode_surface_position(message),
            "cpr": {
                "lat_cpr": frame.lat_cpr,
                "lon_cpr": frame.lon_cpr,
                "even": not frame.odd,
                "surface": frame.surface,
            },
        }
    if 9 <= tc <= 18 or 20 <= tc <= 22:
        frame = cpr_from_message(message)
        return "airborne_position", {
            "altitude": decode_altitude(message),
            "cpr": {
                "lat_cpr": frame.lat_cpr,
                "lon_cpr": frame.lon_cpr,
                "even": not frame.odd,
                "surface": frame.surface,
            },
        }
    if tc == 19:
        try:
            return "airborne_velocity", {"velocity": decode_velocity(message)}
        except ValueError as exc:
            notes.append(str(exc))
            return "unsupported", {"type_code": tc}
    notes.append(f"no decoder for type code {tc} ({type_code_name(tc)})")
    return "unsupported", {"type_code": tc, "type_code_name": type_code_name(tc)}


def decode(text: str) -> DecodedMessage:
    """Decode one frame given as hex text.

    Raises :class:`~adsb_decoder.message.MessageFormatError` when the text is
    not a well-formed 56- or 112-bit frame.
    """
    message = parse(text)
    parity = check_parity(message)
    notes: list[str] = []
    if parity.status == "corrupt":
        notes.append(f"parity check failed: {parity.detail}")

    icao = message.icao if message.icao is not None else parity.recovered_address
    address = message.address if message.address is not None else parity.recovered_address
    address_type = message.address_type
    if address_type is None and parity.recovered_address is not None:
        address_type = "icao"
    if message.icao is None and parity.recovered_address is not None:
        notes.append("ICAO address recovered from the parity field (address parity)")

    fields: dict[str, Any] = {}
    tc: int | None = None

    if message.df == 17:
        tc = type_code(message)
        kind, fields = _decode_extended_squitter(message, notes)
    elif message.df == 18:
        cf = message.cf
        if cf in DF18_SUPPORTED_CONTROL_FIELDS:
            tc = type_code(message)
            kind, fields = _decode_extended_squitter(message, notes)
            notes.append(f"DF 18 control field {cf}: {DF18_CONTROL_FIELDS[cf]}")
        else:
            name = DF18_CONTROL_FIELDS.get(cf, "reserved")
            notes.append(
                f"DF 18 control field {cf} ({name}) is not supported; "
                "payload not decoded"
            )
            kind = "unsupported"
            fields = {"control_field": cf, "control_field_name": name}
    elif message.df in (4, 5):
        kind = "surveillance_altitude" if message.df == 4 else "surveillance_identity"
        fields = decode_surveillance(message)
    elif message.df in (20, 21):
        kind = "comm_b"
        notes.append("Comm-B payload (BDS register) is not decoded")
    elif message.df == 11:
        kind = "all_call"
        fields = {"capability": message.ca}
    else:
        kind = "unsupported"
        notes.append(f"no decoder for downlink format {message.df}")

    return DecodedMessage(
        raw=message.raw,
        df=message.df,
        df_name=message.df_name,
        ca=message.ca,
        cf=message.cf,
        icao=icao,
        address=address,
        address_type=address_type,
        type_code=tc,
        kind=kind,
        parity=parity,
        fields=fields,
        notes=notes,
    )
