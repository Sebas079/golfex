"""Configuracion por entorno (12-factor).

Ningun secreto tiene valor por defecto: si `GOFLEX_JWT_SECRET` falta, la
aplicacion falla al arrancar en lugar de operar con una clave insegura.
"""

from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_network
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

JWT_ALGORITHMS: tuple[str, ...] = ("HS256", "HS384", "HS512")
JWT_SECRET_MIN_BYTES = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GOFLEX_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "local"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite+aiosqlite:///./goflex.db"
    jwt_secret: str = Field(
        min_length=JWT_SECRET_MIN_BYTES,
        description=(
            "Clave HMAC obligatoria de al menos 32 bytes (256 bits). "
            "Generar con: openssl rand -hex 32."
        ),
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_ttl_seconds: int = Field(
        default=900,
        ge=1,
        le=900,
        description="Vida util del access JWT; nunca supera 15 minutos (RF-002).",
    )
    log_level: str = "INFO"
    dev_access_token: str | None = Field(
        default=None,
        description=(
            "Solo local/dev: token simple que autentica sin JWT (p. ej. 1234). "
            "Se ignora si GOFLEX_ENV no es local ni dev."
        ),
    )
    dev_operator_username: str = "operador"
    platform_admin_token: str | None = Field(
        default=None,
        description=(
            "Autorización de plataforma para inicializar el primer admin fuera de "
            "la API pública (T-009, RF-047/RF-048). Nunca se expone en respuestas."
        ),
    )
    cors_allowed_origins: str = Field(
        default="",
        description=(
            "Allowlist explícita de orígenes CORS separados por coma "
            "(p. ej. http://localhost:3000). Vacía deniega todo origen cross-origin "
            "(RF-058/RF-059)."
        ),
    )
    trusted_proxies: str = Field(
        default="",
        description=(
            "IPs o CIDRs de proxies de confianza separados por coma (p. ej. la IP "
            "de Nginx). Solo si el peer inmediato pertenece a esta allowlist se usa "
            "X-Forwarded-For para derivar la IP del cliente en el rate limit. Vacío "
            "ignora por completo X-Forwarded-For."
        ),
    )

    @field_validator("jwt_secret")
    @classmethod
    def _validate_jwt_secret_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) < JWT_SECRET_MIN_BYTES:
            raise ValueError("GOFLEX_JWT_SECRET debe tener al menos 32 bytes (256 bits).")
        return value

    @field_validator("trusted_proxies")
    @classmethod
    def _validate_trusted_proxies(cls, value: str) -> str:
        for raw in value.split(","):
            token = raw.strip()
            if not token:
                continue
            try:
                ip_network(token, strict=False)
            except ValueError as exc:
                raise ValueError(
                    "GOFLEX_TRUSTED_PROXIES debe contener IPs o CIDRs válidos."
                ) from exc
        return value

    def parsed_trusted_proxies(self) -> tuple[IPv4Network | IPv6Network, ...]:
        """Redes de proxies de confianza normalizadas (vacío = ninguna)."""
        networks: list[IPv4Network | IPv6Network] = []
        for raw in self.trusted_proxies.split(","):
            token = raw.strip()
            if not token:
                continue
            networks.append(ip_network(token, strict=False))
        return tuple(networks)

    def parsed_cors_origins(self) -> tuple[str, ...]:
        """Normaliza la allowlist CORS configurada (sin comodines)."""
        origins: list[str] = []
        for raw in self.cors_allowed_origins.split(","):
            origin = raw.strip().rstrip("/").lower()
            if not origin or origin == "*" or origin in origins:
                continue
            origins.append(origin)
        return tuple(origins)


@lru_cache
def get_settings() -> Settings:
    return Settings()
