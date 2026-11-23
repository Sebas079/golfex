"""Contrato de entrada/salida de recepciones (RF-001 a RF-015)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.db.models import Reception
from app.schemas.client import ClientRead
from app.schemas.package import (
    PackageSummary,
    ReceptionSource,
    UserSummary,
    to_user_summary,
)

Code128 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Code64 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Name200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Address500 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Phone32 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
Description1000 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class ScanReceptionRequest(BaseModel):
    """Contenido del QR de Mercado Libre + flag de confirmacion (RF-002, RF-005)."""

    model_config = ConfigDict(extra="forbid")

    id: Code128 = Field(description="Identificador unico del envio en el QR.")
    sender_id: Code128 | None = Field(
        default=None, description="Identificador del cliente remitente."
    )
    hash_code: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)
    ] | None = None
    security_digit: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16)
    ] | None = None
    confirm_duplicate: bool = False


class ManualReceptionRequest(BaseModel):
    """Carga manual de un paquete sin QR (RF-008, RF-010, RF-011)."""

    model_config = ConfigDict(extra="forbid")

    tracking_code: Code64
    client_name: Name200
    client_external_id: Code128 | None = None
    recipient_name: Name200
    address: Address500
    phone: Phone32
    weight_grams: int | None = Field(default=None, ge=1, le=1_000_000)
    length_cm: float | None = Field(default=None, gt=0, le=10_000)
    width_cm: float | None = Field(default=None, gt=0, le=10_000)
    height_cm: float | None = Field(default=None, gt=0, le=10_000)
    description: Description1000 | None = None


class AssociateExistingClientRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: uuid.UUID


class AssociateExternalClientRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_name: Name200
    client_external_id: Code128 | None = None


class ReceptionResponse(BaseModel):
    """Confirmacion del ingreso con codigo de paquete y cliente (RF-014)."""

    id: uuid.UUID
    package: PackageSummary
    client: ClientRead | None
    is_external: bool
    source: ReceptionSource
    occurred_at: datetime
    created_at: datetime
    duplicate_confirmed: bool
    previous_reception_id: uuid.UUID | None
    registered_by: UserSummary


def to_reception_response(
    reception: Reception,
    package: PackageSummary,
    client: ClientRead | None,
    user: UserSummary,
) -> ReceptionResponse:
    # Contrato: en escaneo es externo cuando no hay cliente; en carga manual,
    # cuando el cliente es externo o el generico `EXTERNO` (openapi.yaml).
    is_external = client is None or client.client_kind != "regular"
    return ReceptionResponse(
        id=reception.id,
        package=package,
        client=client,
        is_external=is_external,
        source=reception.source,
        occurred_at=reception.occurred_at,
        created_at=reception.created_at,
        duplicate_confirmed=reception.duplicate_confirmed,
        previous_reception_id=reception.previous_reception_id,
        registered_by=user,
    )
