"""Verificacion de JWT de acceso.

PROVISIONAL: SPEC-006 define emision, refresh y RBAC. SPEC-001 solo necesita
identificar al operador que registra el ingreso (RF-013), por lo que aqui se
verifica la firma y se exige `sub` + `exp`. No hay endpoints de login.
"""

from __future__ import annotations

from typing import Any

import jwt

from app.core.config import Settings
from app.core.errors import Unauthorized


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("Se requiere un token de acceso valido.") from exc
    if not isinstance(payload.get("sub"), str) or not payload["sub"]:
        raise Unauthorized("Se requiere un token de acceso valido.")
    return payload
