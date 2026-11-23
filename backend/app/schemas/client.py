"""Contrato de lectura de clientes (RF-009, RF-011)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.db.models import Client
from app.schemas.common import Page

ClientKind = Literal["regular", "external", "generic"]


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    external_id: str | None
    client_kind: ClientKind
    created_at: datetime


class ClientPage(Page[ClientRead]):
    pass


def to_client_read(client: Client) -> ClientRead:
    return ClientRead(
        id=client.id,
        name=client.name,
        external_id=client.external_id,
        client_kind=client.client_kind,
        created_at=client.created_at,
    )
