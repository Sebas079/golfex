"""Verificacion de JWT de acceso.

PROVISIONAL: SPEC-006 define emision, refresh y RBAC. SPEC-001 solo necesita
identificar al operador que registra el ingreso (RF-013), por lo que aqui se
verifica la firma y se exige `sub` + `exp`. No hay endpoints de login.
"""

from __future__ import annotations

import hmac
from typing import Any

import jwt

from app.core.config import Settings
from app.core.errors import Unauthorized

# Entornos donde se permite el token simple de desarrollo. Nunca produccion.
DEV_LOGIN_ENVS = frozenset({"local", "dev"})
# Entornos donde se exponen la UI de docs y el esquema OpenAPI. Nunca staging
# ni produccion (T-022, QA-002).
DOCS_ENVS = frozenset({"local", "dev"})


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


def matches_dev_login(token: str, settings: Settings) -> bool:
    """Token simple para pruebas locales (T-018..T-020).

    Solo aplica en `local`/`dev`: en staging o produccion se ignora aunque la
    variable este definida, y toda peticion exige JWT firmado. La comparacion
    es en tiempo constante para no filtrar el token por timing.
    """
    expected = settings.dev_access_token
    if not expected:
        return False
    if settings.env.strip().lower() not in DEV_LOGIN_ENVS:
        return False
    return hmac.compare_digest(token, expected)
