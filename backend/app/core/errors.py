"""Errores de dominio traducidos a RFC 7807 (`application/problem+json`).

Los mensajes nunca incluyen datos del QR ni trazas de stack (NFR de SPEC-001 y
estandares de seguridad 4.1).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class ProblemError(Exception):
    """Error esperado con un codigo estable para el cliente."""

    status: int = 500
    code: str = "internal_error"
    title: str = "Error interno"

    def __init__(
        self,
        detail: str | None = None,
        *,
        extra: Mapping[str, Any] | None = None,
    ) -> None:
        self.detail = detail or self.title
        self.extra: dict[str, Any] = dict(extra or {})
        super().__init__(self.detail)


class InvalidQr(ProblemError):
    status = 422
    code = "invalid_qr"
    title = "Codigo de paquete invalido"


class DuplicateReception(ProblemError):
    status = 409
    code = "duplicate_package"
    title = "El paquete ya fue ingresado"


class DuplicateTrackingCode(ProblemError):
    status = 409
    code = "duplicate_tracking_code"
    title = "Codigo de seguimiento duplicado"


class PackageNotFound(ProblemError):
    status = 404
    code = "package_not_found"
    title = "Paquete no encontrado"


class ClientNotFound(ProblemError):
    status = 404
    code = "client_not_found"
    title = "Cliente no encontrado"


class PackageAlreadyAssociated(ProblemError):
    status = 409
    code = "package_already_associated"
    title = "El paquete ya tiene un cliente asociado"


class Unauthorized(ProblemError):
    status = 401
    code = "unauthorized"
    title = "No autenticado"


class Forbidden(ProblemError):
    status = 403
    code = "forbidden"
    title = "Acceso denegado"
