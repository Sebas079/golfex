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

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import router as api_router
from app.core.config import Settings, get_settings
from app.core.errors import Forbidden, ProblemError
from app.core.rate_limit import LoginRateLimiter
from app.core.security import DEV_LOGIN_ENVS, DOCS_ENVS
from app.db.session import build_engine, build_session_factory
from app.schemas.common import FieldError, Problem

logger = logging.getLogger("goflex")

_CORS_ALLOWED_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
_CORS_ALLOWED_HEADERS = (
    "Authorization, Content-Type, X-CSRF-Token, X-Correlation-Id, Idempotency-Key"
)


def _normalize_origin(origin: str) -> str:
    return origin.strip().rstrip("/").lower()


def _add_vary(response: Response, value: str) -> None:
    current = response.headers.get("Vary")
    if not current:
        response.headers["Vary"] = value
        return
    values = [item.strip() for item in current.split(",") if item.strip()]
    if value.lower() not in {item.lower() for item in values}:
        response.headers["Vary"] = ", ".join([*values, value])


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


_REDACTED_QUERY = "?<redacted>"


def _redact_query_in_value(value: str) -> str:
    if "?" not in value:
        return value
    path, _separator, _query = value.partition("?")
    return f"{path}{_REDACTED_QUERY}"


class RedactQueryStringFilter(logging.Filter):
    """Elimina query strings de los access logs (p. ej. `?token=...`).

    El access log por defecto de Uvicorn imprime la ruta completa; este filtro
    redacta la query antes de formatear el registro para que credenciales en
    URL rechazadas por RF-061 no queden persistidas. En produccion (T-026) el
    borde Nginx/Uvicorn debe ademas omitir o redactar `$args` / access log.
    Se aplica al logger `uvicorn.access`, sin tocar su formato ni sus handlers.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple):
            record.args = tuple(
                _redact_query_in_value(item) if isinstance(item, str) else item for item in args
            )
        elif isinstance(args, dict):
            record.args = {
                key: (_redact_query_in_value(value) if isinstance(value, str) else value)
                for key, value in args.items()
            }
        elif isinstance(args, str):
            record.args = _redact_query_in_value(args)
        return True


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    access_logger = logging.getLogger("uvicorn.access")
    if not any(
        isinstance(log_filter, RedactQueryStringFilter) for log_filter in access_logger.filters
    ):
        access_logger.addFilter(RedactQueryStringFilter())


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
_SUSPICIOUS_QUERY_KEYS = frozenset({"user", "username", "usuario", "clave", "contrasena"})

_HTTP_PROBLEM_DEFAULTS: dict[int, tuple[str, str, str]] = {
    404: (
        "not_found",
        "Recurso no encontrado",
        "El recurso solicitado no existe.",
    ),
    405: (
        "method_not_allowed",
        "Método no permitido",
        "El método HTTP no está permitido para este recurso.",
    ),
}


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
    if app_settings.dev_access_token and app_settings.env.strip().lower() in DEV_LOGIN_ENVS:
        logger.warning("dev_login_enabled: token simple activo (solo desarrollo, nunca produccion)")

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
        openapi_url=(f"{app_settings.api_prefix}/openapi.json" if docs_enabled else None),
        docs_url=f"{app_settings.api_prefix}/docs" if docs_enabled else None,
        redoc_url=None,
    )
    app.state.settings = app_settings
    app.state.session_factory = None
    app.state.login_rate_limiter = LoginRateLimiter()
    allowed_cors_origins = frozenset(app_settings.parsed_cors_origins())

    app.include_router(api_router, prefix=app_settings.api_prefix)

    @app.middleware("http")
    async def correlation_and_headers(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        origin_header = request.headers.get("origin")
        normalized_origin = _normalize_origin(origin_header) if origin_header else None
        request_origin = _normalize_origin(f"{request.url.scheme}://{request.url.netloc}")
        cors_allowed = bool(
            normalized_origin is not None and normalized_origin in allowed_cors_origins
        )
        same_origin = normalized_origin == request_origin
        origin_allowed = cors_allowed or same_origin
        is_preflight = (
            request.method.upper() == "OPTIONS"
            and origin_header is not None
            and request.headers.get("access-control-request-method") is not None
        )
        if origin_header is not None and not origin_allowed:
            # RF-059: origen fuera de la allowlist se rechaza sin acceso CORS.
            body = _problem_body(
                request,
                Forbidden("El origen de la solicitud no está permitido."),
            )
            response = JSONResponse(
                status_code=403,
                content=body,
                media_type="application/problem+json",
            )
        elif is_preflight:
            response = Response(status_code=204)
        elif _has_url_credentials(request):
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
        if origin_header is not None:
            _add_vary(response, "Origin")
        if cors_allowed:
            response.headers["Access-Control-Allow-Origin"] = origin_header  # type: ignore[assignment]
            response.headers["Access-Control-Allow-Credentials"] = "true"
            if is_preflight:
                response.headers["Access-Control-Allow-Methods"] = _CORS_ALLOWED_METHODS
                response.headers["Access-Control-Allow-Headers"] = _CORS_ALLOWED_HEADERS
                response.headers["Access-Control-Max-Age"] = "600"
                _add_vary(response, "Access-Control-Request-Method")
                _add_vary(response, "Access-Control-Request-Headers")
        return response

    @app.exception_handler(ProblemError)
    async def problem_handler(request: Request, exc: ProblemError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content=_problem_body(request, exc),
            media_type="application/problem+json",
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, title, detail = _HTTP_PROBLEM_DEFAULTS.get(
            exc.status_code,
            (
                f"http_{exc.status_code}",
                "Error HTTP",
                "No se pudo procesar la solicitud.",
            ),
        )
        body = Problem(
            type=f"https://goflex.local/problems/{code.replace('_', '-')}",
            title=title,
            status=exc.status_code,
            code=code,
            detail=detail,
            instance=request.url.path,
            correlation_id=_correlation_id(request),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(exclude_none=True),
            media_type="application/problem+json",
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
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
                "Ocurrio un error inesperado. " "Contacte al administrador con el correlation_id."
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
