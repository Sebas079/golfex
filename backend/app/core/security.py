"""Primitivas de seguridad de acceso (SPEC-006).

Incluye hash Argon2id, emision/validacion de access JWT con `sub` y `sid`,
tokens opacos de refresh/CSRF (solo se persiste su hash SHA-256), politica de
contrasenas y la excepcion controlada del token simple de desarrollo.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings
from app.core.errors import Unauthorized
from app.db.models import User

# Entornos donde se permite el token simple de desarrollo. Nunca produccion.
DEV_LOGIN_ENVS = frozenset({"local", "dev"})
# Entornos donde se exponen la UI de docs y el esquema OpenAPI. Nunca staging
# ni produccion (T-022, QA-002).
DOCS_ENVS = frozenset({"local", "dev"})

# Parametros minimos recomendados por OWASP para Argon2id.
PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    sub: str
    sid: str
    role: str | None


def normalize_username(username: str) -> str:
    """RF-007: comparacion sin mayusculas ni espacios exteriores."""
    return username.strip().lower()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return PASSWORD_HASHER.hash(secrets.token_urlsafe(24))


def verify_dummy_password(password: str) -> None:
    """Iguala el costo de verificacion cuando el usuario no existe o no es elegible."""
    verify_password(password, _dummy_password_hash())


def password_meets_policy(password: str, *, username: str, display_name: str) -> bool:
    """RF-017/RF-018: longitud, composicion y no coincidencia con identidad."""
    if not (PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH):
        return False
    if not any(char.islower() for char in password):
        return False
    if not any(char.isupper() for char in password):
        return False
    if not any(char.isdigit() for char in password):
        return False
    if not any(not char.isalnum() and not char.isspace() for char in password):
        return False
    candidate = password.casefold()
    if candidate == username.strip().casefold():
        return False
    if candidate == display_name.strip().casefold():
        return False
    return True


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def hash_opaque_token(token: str) -> bytes:
    """Hash no reversible (SHA-256) para refresh y CSRF (NFR de secretos)."""
    return hashlib.sha256(token.encode("utf-8")).digest()


def csrf_matches(provided: str | None, expected_hash: bytes | None) -> bool:
    if not provided or not expected_hash:
        return False
    return hmac.compare_digest(hash_opaque_token(provided), expected_hash)


def create_access_token(
    *,
    user: User,
    session_id: uuid.UUID,
    expires_at: datetime,
    settings: Settings,
) -> str:
    """Emite el JWT de acceso; el rol es informativo y se relee de la BD."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": normalize_username(user.username),
        "sid": str(session_id),
        "role": user.role,
        "iat": now,
        "exp": expires_at,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> AccessTokenClaims:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "sid"]},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("Se requiere un token de acceso valido.") from exc

    sub = payload.get("sub")
    sid = payload.get("sid")
    role = payload.get("role")
    if not isinstance(sub, str) or not sub.strip():
        raise Unauthorized("Se requiere un token de acceso valido.")
    if not isinstance(sid, str) or not sid.strip():
        raise Unauthorized("Se requiere un token de acceso valido.")
    return AccessTokenClaims(
        sub=normalize_username(sub),
        sid=sid,
        role=role if isinstance(role, str) else None,
    )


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
