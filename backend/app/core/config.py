"""Configuracion por entorno (12-factor).

Ningun secreto tiene valor por defecto: si `GOFLEX_JWT_SECRET` falta, la
aplicacion falla al arrancar en lugar de operar con una clave insegura.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    jwt_secret: str = Field(min_length=16, description="Clave HS256. Obligatoria.")
    jwt_algorithm: str = "HS256"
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
