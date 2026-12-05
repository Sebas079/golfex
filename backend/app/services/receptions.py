"""Nucleo de recepcion (T-003, T-006, T-007, T-008).

Cubre RF-001 a RF-008 y RF-012 a RF-015. La deteccion de duplicados se apoya en
los indices unicos del ERD: si dos operadores escanean a la vez, el segundo
recibe la advertencia de duplicado en lugar de crear un ingreso silencioso.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

from app.core.errors import (
    DuplicateReception,
    DuplicateTrackingCode,
    InvalidQr,
)
from app.db.models import Client, Package, Reception, User
from app.repositories.sqlalchemy import UnitOfWork
from app.schemas.common import ensure_utc
from app.schemas.package import to_reception_read
from app.schemas.reception import ManualReceptionRequest, ScanReceptionRequest
from app.services.clients import resolve_manual_client, resolve_sender_client
from app.services.qr import ParsedQr, parse_qr


@dataclass(slots=True)
class ReceptionOutcome:
    reception: Reception
    package: Package
    client: Client | None
    user: User


async def scan_reception(
    uow: UnitOfWork, operator: User, payload: ScanReceptionRequest
) -> ReceptionOutcome:
    parsed = parse_qr(payload)

    package = await uow.packages.get_by_tracking_or_ml(parsed.package_id)
    if package is None:
        package = await _create_package_from_qr(uow, parsed)

    previous = await uow.receptions.latest_for_package(package.id)
    if previous is not None and not payload.confirm_duplicate:
        await _raise_duplicate(uow, package, previous)

    reception = await _append_reception(uow, package, operator, "qr", previous)
    _apply_qr_data(package, parsed)
    client = await _load_client(uow, package)
    await uow.commit()
    return ReceptionOutcome(reception=reception, package=package, client=client, user=operator)


async def manual_reception(
    uow: UnitOfWork, operator: User, payload: ManualReceptionRequest
) -> ReceptionOutcome:
    if await uow.packages.get_by_tracking_or_ml(payload.tracking_code) is not None:
        raise DuplicateTrackingCode(
            f"Ya existe un paquete con el codigo {payload.tracking_code}."
        )

    client = await resolve_manual_client(
        uow, payload.client_name, payload.client_external_id
    )
    package = Package(
        tracking_code=payload.tracking_code,
        ml_id=None,
        client_id=client.id,
        recipient_name=payload.recipient_name,
        address=payload.address,
        phone=payload.phone,
        weight_grams=payload.weight_grams,
        length_cm=payload.length_cm,
        width_cm=payload.width_cm,
        height_cm=payload.height_cm,
        description=payload.description,
        status="received",
    )
    try:
        async with uow.session.begin_nested():
            uow.packages.add(package)
            await uow.session.flush()
    except IntegrityError as exc:
        raise DuplicateTrackingCode(
            f"Ya existe un paquete con el codigo {payload.tracking_code}."
        ) from exc

    reception = Reception(
        package_id=package.id,
        user_id=operator.id,
        source="manual",
        duplicate_confirmed=False,
        previous_reception_id=None,
    )
    try:
        async with uow.session.begin_nested():
            uow.receptions.add(reception)
            await uow.session.flush()
    except IntegrityError as exc:
        raise DuplicateTrackingCode(
            f"Ya existe un ingreso para el codigo {payload.tracking_code}."
        ) from exc

    await uow.commit()
    return ReceptionOutcome(
        reception=reception, package=package, client=client, user=operator
    )


async def _create_package_from_qr(uow: UnitOfWork, parsed: ParsedQr) -> Package:
    client = await resolve_sender_client(uow, parsed.sender_id)
    package = Package(
        tracking_code=parsed.package_id,
        ml_id=parsed.package_id,
        client_id=client.id if client is not None else None,
        hash_code=parsed.hash_code,
        security_digit=parsed.security_digit,
        status="received",
    )
    try:
        async with uow.session.begin_nested():
            uow.packages.add(package)
            await uow.session.flush()
    except IntegrityError:
        # Escaneo simultaneo del mismo QR: el paquete ya existe.
        existing = await uow.packages.get_by_tracking_or_ml(parsed.package_id)
        if existing is None:
            raise
        return existing
    return package


async def _append_reception(
    uow: UnitOfWork,
    package: Package,
    operator: User,
    source: str,
    previous: Reception | None,
) -> Reception:
    reception = Reception(
        package_id=package.id,
        user_id=operator.id,
        source=source,
        duplicate_confirmed=previous is not None,
        previous_reception_id=previous.id if previous is not None else None,
    )
    try:
        async with uow.session.begin_nested():
            uow.receptions.add(reception)
            await uow.session.flush()
    except IntegrityError:
        # RF-005: otro operador gano la carrera; se advierte, no se duplica.
        latest = await uow.receptions.latest_for_package(package.id)
        if latest is None:
            raise
        await _raise_duplicate(uow, package, latest)
    return reception


async def _raise_duplicate(
    uow: UnitOfWork, package: Package, previous: Reception
) -> None:
    user = await uow.users.get(previous.user_id)
    if user is None:  # pragma: no cover - la FK lo impide
        raise DuplicateReception("El paquete ya fue ingresado.")
    payload = {
        "requires_confirmation": True,
        "previous_reception": to_reception_read(previous, user).model_dump(mode="json"),
    }
    raise DuplicateReception(
        f"El paquete {package.tracking_code} ya tiene un ingreso registrado "
        f"el {ensure_utc(previous.occurred_at).isoformat(timespec='seconds')}.",
        extra=payload,
    )


def _apply_qr_data(package: Package, parsed: ParsedQr) -> None:
    """RF-015: se almacenan sin validarse contra Mercado Libre."""
    if parsed.hash_code is not None:
        package.hash_code = parsed.hash_code
    if parsed.security_digit is not None:
        package.security_digit = parsed.security_digit


async def _load_client(uow: UnitOfWork, package: Package) -> Client | None:
    if package.client_id is None:
        return None
    return await uow.clients.get(package.client_id)


__all__ = [
    "InvalidQr",
    "ReceptionOutcome",
    "manual_reception",
    "scan_reception",
]
