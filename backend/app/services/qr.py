"""T-001 / RF-002 / RF-012: interpretacion y validacion del QR.

Un QR invalido nunca llega a la base: se rechaza con `invalid_qr` antes de
cualquier escritura.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.errors import InvalidQr
from app.schemas.reception import ScanReceptionRequest

_INVALID_MESSAGE = "El codigo escaneado no corresponde a un paquete valido."


@dataclass(frozen=True, slots=True)
class ParsedQr:
    package_id: str
    sender_id: str | None
    hash_code: str | None
    security_digit: str | None


def _reject_control_chars(value: str) -> None:
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise InvalidQr(_INVALID_MESSAGE)


def parse_qr(payload: ScanReceptionRequest) -> ParsedQr:
    package_id = payload.id
    if not any(char.isalnum() for char in package_id):
        raise InvalidQr(_INVALID_MESSAGE)
    _reject_control_chars(package_id)

    if payload.sender_id is not None:
        _reject_control_chars(payload.sender_id)
    if payload.hash_code is not None:
        _reject_control_chars(payload.hash_code)
    if payload.security_digit is not None:
        _reject_control_chars(payload.security_digit)

    return ParsedQr(
        package_id=package_id,
        sender_id=payload.sender_id,
        hash_code=payload.hash_code,
        security_digit=payload.security_digit,
    )
