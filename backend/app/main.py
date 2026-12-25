"""Aplicacion FastAPI de GoFlex (SPEC-001).

Se expone como fabrica: `uvicorn app.main:create_app --factory`. Asi la
configuracion se valida al arrancar y no al importar el modulo, lo que permite
tests aislados con settings propios.
"""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1.router import router as api_router
from app.core.config import Settings, get_settings
from app.core.errors import ProblemError
from app.core.security import DEV_LOGIN_ENVS, DOCS_ENVS
from app.db.session import build_engine, build_session_factory
from app.schemas.common import FieldError, Problem

logger = logging.getLogger("goflex")


class JsonFormatter(logging.Formatter):
    """Log estructurado en JSON; nunca recibe payloads del QR."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        correlation_id = getattr(record, "correlation_id", None)
        if correlation_id:
            payload["correlation_id"] = correlation_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())


def _correlation_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", str(uuid.uuid4()))


_SUSPICIOUS_QUERY_FRAGMENTS = (
    "token",
    "password",
    "passwd",
    "secret",
    "credential",
    "authorization",
    "api_key",
    "apikey",
    "jwt",
    "csrf",
    "session",
)
_SUSPICIOUS_QUERY_KEYS = frozenset(
    {"user", "username", "usuario", "clave", "contrasena"}
)


def _has_url_credentials(request: Request) -> bool:
    """RF-061: detecta tokens o credenciales enviados como parametros de URL."""
    for raw_key, _value in parse_qsl(request.url.query, keep_blank_values=True):
        key = raw_key.strip().lower()
        if not key:
            continue
        if key in _SUSPICIOUS_QUERY_KEYS:
            return True
        if any(fragment in key for fragment in _SUSPICIOUS_QUERY_FRAGMENTS):
            return True
    return False


def _problem_body(request: Request, exc: ProblemError) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": f"https://goflex.local/problems/{exc.code.replace('_', '-')}",
        "title": exc.title,
        "status": exc.status,
        "code": exc.code,
        "correlation_id": _correlation_id(request),
        "detail": exc.detail,
        "instance": request.url.path,
    }
    body.update(exc.extra)
    return body


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)
    if (
        app_settings.dev_access_token
        and app_settings.env.strip().lower() in DEV_LOGIN_ENVS
    ):
        logger.warning(
            "dev_login_enabled: token simple activo (solo desarrollo, nunca produccion)"
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = build_engine(app_settings.database_url)
        app.state.engine = engine
        app.state.session_factory = build_session_factory(engine)
        try:
            yield
        finally:
            await engine.dispose()

    docs_enabled = app_settings.env.strip().lower() in DOCS_ENVS
    app = FastAPI(
        title="GoFlex Platform API",
        version="1.0.0",
        summary="Recepcion y escaneo de paquetes (SPEC-001)",
        lifespan=lifespan,
        openapi_url=(
            f"{app_settings.api_prefix}/openapi.json" if docs_enabled else None
        ),
        docs_url=f"{app_settings.api_prefix}/docs" if docs_enabled else None,
        redoc_url=None,
    )
    app.state.settings = app_settings
    app.state.session_factory = None

    app.include_router(api_router, prefix=app_settings.api_prefix)

    @app.middleware("http")
    async def correlation_and_headers(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        if _has_url_credentials(request):
            body = Problem(
                type="https://goflex.local/problems/credentials-in-url",
                title="Credenciales en la URL no permitidas",
                status=400,
                code="credentials_in_url",
                detail="No se aceptan tokens ni credenciales en la URL.",
                instance=request.url.path,
                correlation_id=correlation_id,
            )
            response = JSONResponse(
                status_code=400,
                content=body.model_dump(exclude_none=True),
                media_type="application/problem+json",
            )
        else:
            response = await call_next(request)
        response.headers["X-Correlation-Id"] = correlation_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ProblemError)
    async def problem_handler(request: Request, exc: ProblemError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content=_problem_body(request, exc),
            media_type="application/problem+json",
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = []
        for error in exc.errors():
            parts: list[str] = []
            for part in error.get("loc", ()):
                if isinstance(part, str):
                    if part not in ("body", "query", "path", "header"):
                        parts.append(part)
                elif parts:
                    # Indice de un campo anidado (p. ej. items.0.name). Si no
                    # hay nombre previo es la posicion del error de parseo JSON
                    # (loc=("body", <pos>)): se descarta y el campo queda "body".
                    parts.append(str(part))
            errors.append(
                FieldError(
                    field=".".join(parts) or "body",
                    message=str(error.get("msg", "Valor invalido")),
                )
            )
        body = Problem(
            type="https://goflex.local/problems/validation-error",
            title="Error de validacion",
            status=422,
            code="validation_error",
            detail="El cuerpo de la peticion no es valido.",
            instance=request.url.path,
            correlation_id=_correlation_id(request),
            errors=errors,
        )
        return JSONResponse(
            status_code=422,
            content=body.model_dump(exclude_none=True),
            media_type="application/problem+json",
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_error",
            exc_info=exc,
            extra={"correlation_id": _correlation_id(request)},
        )
        body = Problem(
            type="https://goflex.local/problems/internal-error",
            title="Error interno",
            status=500,
            code="internal_error",
            detail=(
                "Ocurrio un error inesperado. "
                "Contacte al administrador con el correlation_id."
            ),
            instance=request.url.path,
            correlation_id=_correlation_id(request),
        )
        return JSONResponse(
            status_code=500,
            content=body.model_dump(exclude_none=True),
            media_type="application/problem+json",
        )

    return app
