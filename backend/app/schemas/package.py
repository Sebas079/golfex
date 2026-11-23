"""Contrato de paquetes y su historial de ingresos (RF-001, RF-006, RF-014).

`ReceptionRead` vive aqui porque es parte del detalle del paquete; esto evita
una dependencia circular entre los modulos de esquemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.db.models import Client, Package, Reception, User
from app.schemas.client import ClientRead, to_client_read
from app.schemas.common import Page

PackageStatus = Literal["received"]
ReceptionSource = Literal["qr", "manual"]


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str


class ReceptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: ReceptionSource
    occurred_at: datetime
    created_at: datetime
    duplicate_confirmed: bool
    previous_reception_id: uuid.UUID | None
    registered_by: UserSummary


class PackageSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tracking_code: str
    ml_id: str | None
    status: PackageStatus
    client_id: uuid.UUID | None
    is_external: bool
    created_at: datetime


class PackageDetail(PackageSummary):
    recipient_name: str | None
    address: str | None
    phone: str | None
    weight_grams: int | None
    length_cm: float | None
    width_cm: float | None
    height_cm: float | None
    description: str | None
    client: ClientRead | None
    receptions: list[ReceptionRead]


class PackagePage(Page[PackageSummary]):
    pass


def to_user_summary(user: User) -> UserSummary:
    return UserSummary(id=user.id, display_name=user.display_name)


def to_reception_read(reception: Reception, user: User) -> ReceptionRead:
    return ReceptionRead(
        id=reception.id,
        source=reception.source,
        occurred_at=reception.occurred_at,
        created_at=reception.created_at,
        duplicate_confirmed=reception.duplicate_confirmed,
        previous_reception_id=reception.previous_reception_id,
        registered_by=to_user_summary(user),
    )


def to_package_summary(package: Package) -> PackageSummary:
    return PackageSummary(
        id=package.id,
        tracking_code=package.tracking_code,
        ml_id=package.ml_id,
        status=package.status,
        client_id=package.client_id,
        is_external=package.client_id is None,
        created_at=package.created_at,
    )


def to_package_detail(
    package: Package,
    client: Client | None,
    receptions: list[Reception],
    users: dict[uuid.UUID, User],
) -> PackageDetail:
    return PackageDetail(
        **to_package_summary(package).model_dump(),
        recipient_name=package.recipient_name,
        address=package.address,
        phone=package.phone,
        weight_grams=package.weight_grams,
        length_cm=_as_float(package.length_cm),
        width_cm=_as_float(package.width_cm),
        height_cm=_as_float(package.height_cm),
        description=package.description,
        client=to_client_read(client) if client is not None else None,
        receptions=[
            to_reception_read(reception, users[reception.user_id])
            for reception in receptions
        ],
    )


def _as_float(value: object) -> float | None:
    return float(value) if value is not None else None  # type: ignore[arg-type]
