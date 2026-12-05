"""Esquemas compartidos por todos los contratos (RFC 7807 + paginacion)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel

T = TypeVar("T")


def ensure_utc(value: datetime) -> datetime:
    """Normaliza a UTC los `datetime` sin zona que devuelve SQLite.

    SQLite no conserva `tzinfo`, asi que las columnas `DateTime(timezone=True)`
    vuelven como naive. Sin esta normalizacion el navegador las interpreta como
    hora local y la interfaz muestra el ingreso corrido.
    """

    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(ensure_utc)]


class FieldError(BaseModel):
    field: str
    message: str


class Problem(BaseModel):
    type: str
    title: str
    status: int
    code: str
    correlation_id: str
    detail: str | None = None
    instance: str | None = None
    errors: list[FieldError] | None = None


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
