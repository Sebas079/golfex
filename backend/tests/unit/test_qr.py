"""T-013: parsing y validacion del QR (RF-002, RF-012)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.errors import InvalidQr
from app.schemas.reception import ScanReceptionRequest
from app.services.qr import parse_qr


def _request(**overrides: object) -> ScanReceptionRequest:
    data: dict[str, object] = {"id": "4212345678"}
    data.update(overrides)
    return ScanReceptionRequest(**data)


def test_parse_valid_qr_returns_all_fields() -> None:
    parsed = parse_qr(
        _request(
            sender_id="ML-SENDER-99887",
            hash_code="a3f1c9d2e5b7",
            security_digit="0421",
        )
    )

    assert parsed.package_id == "4212345678"
    assert parsed.sender_id == "ML-SENDER-99887"
    assert parsed.hash_code == "a3f1c9d2e5b7"
    assert parsed.security_digit == "0421"


def test_parse_qr_without_sender_marks_external_source_data() -> None:
    parsed = parse_qr(_request())

    assert parsed.sender_id is None
    assert parsed.hash_code is None
    assert parsed.security_digit is None


def test_blank_id_is_rejected_by_schema() -> None:
    with pytest.raises(ValidationError):
        _request(id="   ")


def test_id_without_alphanumeric_is_invalid_qr() -> None:
    with pytest.raises(InvalidQr):
        parse_qr(_request(id="###---###"))


def test_control_characters_are_invalid_qr() -> None:
    with pytest.raises(InvalidQr):
        parse_qr(_request(id="4212\u0000345678"))


def test_control_characters_in_sender_are_invalid_qr() -> None:
    with pytest.raises(InvalidQr):
        parse_qr(_request(sender_id="SENDER\u0001"))


def test_control_characters_in_hash_and_digit_are_invalid_qr() -> None:
    with pytest.raises(InvalidQr):
        parse_qr(_request(hash_code="abc\u0007"))

    with pytest.raises(InvalidQr):
        parse_qr(_request(security_digit="04\u001f21"))


def test_extra_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        ScanReceptionRequest(id="4212345678", unexpected="x")  # type: ignore[call-arg]
