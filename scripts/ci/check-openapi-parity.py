#!/usr/bin/env python3
"""Valida la paridad entre el contrato OpenAPI y la app FastAPI (T-017).

Compara las operaciones (ruta + método HTTP) que expone la aplicación FastAPI
(`backend/app/main.py:create_app`) contra `docs/architecture/openapi.yaml`.

Criterios (RF-001, RF-014):

- Operación implementada que no figura en el contrato (ni como pendiente) ->
  error (exit 1).
- Operación declarada en el contrato sin `x-pending: true` que la app no
  implementa -> error (exit 1). El contrato es la fuente de verdad
  (CONSTITUCION.md §2.1): un endpoint documentado y ausente haría fallar a
  los clientes generados.
- Operación declarada en el contrato con `x-pending: true` que la app aún no
  implementa -> permitida (exit 0), informada como "Pendientes aprobadas
  (x-pending)". Permite derivar contratos de specs aprobadas antes de su
  implementación sin perder el control del resto.
- Operación declarada con `x-pending: true` que la app ya implementa ->
  paridad OK, pero se emite un aviso sugiriendo quitar `x-pending: true`
  (no falla).

Solo se considera pendiente el valor booleano exacto `x-pending: true` a nivel
de operación (método HTTP dentro de `paths`).

Las rutas de infraestructura de FastAPI (`/docs`, `/openapi.json`, `/redoc`,
`/docs/oauth2-redirect`) se excluyen automáticamente. Otras rutas de
infraestructura (p. ej. `/health`) se pueden excluir con `--exclude`, que
acepta la ruta absoluta (`/api/v1/health`) o relativa a la base del contrato
(`/health`). Las operaciones pendientes también respetan `--exclude`.

Las rutas se comparan con los parámetros de path normalizados (`{package_id}`
equivale a `{id}`) y tomando la base de `servers[0].url` del contrato.

Uso: python scripts/ci/check-openapi-parity.py [--exclude /health]
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONTRACT = REPO_ROOT / "docs" / "architecture" / "openapi.yaml"
DEFAULT_BACKEND = REPO_ROOT / "backend"

HTTP_METHODS: tuple[str, ...] = (
    "get",
    "put",
    "post",
    "delete",
    "options",
    "head",
    "patch",
    "trace",
)
_PATH_PARAM_RE = re.compile(r"\{[^}]+\}")
# Un escalar plano YAML no puede empezar con backtick (indicador reservado).
# El contrato actual tiene descripciones así; se citan para poder validar la
# paridad y se avisa para que el contrato se corrija.
_MAPPING_BACKTICK_RE = re.compile(r"^(\s*[A-Za-z0-9_\"'.-]+:\s+)(`.*)$")
_BLOCK_SCALAR_RE = re.compile(r":\s+[|>][0-9+-]*\s*(?:#.*)?$")


class ParityError(Exception):
    """Error de configuración o de lectura que impide validar la paridad."""


def _normalize_path(path: str) -> str:
    """Normaliza los nombres de parámetros de path: `/x/{id}` -> `/x/{}`."""
    return _PATH_PARAM_RE.sub("{}", path)


def _join_path(base: str, path: str) -> str:
    """Une la base del servidor con la ruta relativa del contrato."""
    if not base:
        return path if path.startswith("/") else f"/{path}"
    if path in ("", "/"):
        return base
    return f"{base.rstrip('/')}/{path.lstrip('/')}"


def _as_mapping(value: object, context: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ParityError(f"{context}: se esperaba un objeto YAML/JSON.")
    return value


def _quote_backtick_scalars(text: str) -> tuple[str, tuple[int, ...]]:
    """Cita valores planos que empiezan con backtick fuera de block scalars."""
    result: list[str] = []
    fixed_lines: list[int] = []
    block_indent: int | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)
        if block_indent is not None:
            if stripped and indent <= block_indent:
                block_indent = None
            else:
                result.append(line)
                continue
        if stripped and _BLOCK_SCALAR_RE.search(line):
            block_indent = indent
            result.append(line)
            continue
        match = _MAPPING_BACKTICK_RE.match(line)
        if match:
            prefix, value = match.groups()
            escaped = value.replace("\\", "\\\\").replace('"', '\\"')
            result.append(f'{prefix}"{escaped}"')
            fixed_lines.append(number)
        else:
            result.append(line)
    suffix = "\n" if text.endswith("\n") else ""
    return "\n".join(result) + suffix, tuple(fixed_lines)


def _load_contract(path: Path) -> tuple[Mapping[str, object], tuple[int, ...]]:
    if not path.is_file():
        raise ParityError(f"No existe el contrato OpenAPI: {path}")
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise ParityError(
            "Falta PyYAML. Instalalo antes de ejecutar el script: "
            "python -m pip install pyyaml==6.0.4"
        ) from exc
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ParityError(f"No se pudo leer {path}: {exc}") from exc
    try:
        data: object = yaml.safe_load(text)
        warnings: tuple[int, ...] = ()
    except yaml.YAMLError as exc:
        normalized, fixed_lines = _quote_backtick_scalars(text)
        try:
            data = yaml.safe_load(normalized)
        except yaml.YAMLError:
            raise ParityError(f"YAML inválido en {path}: {exc}") from exc
        if not fixed_lines:
            raise ParityError(f"YAML inválido en {path}: {exc}") from exc
        warnings = fixed_lines
    return _as_mapping(data, f"{path}"), warnings


def _contract_base(spec: Mapping[str, object]) -> str:
    """Devuelve el path base de `servers[0].url` (p. ej. `/api/v1`)."""
    servers = spec.get("servers")
    if isinstance(servers, list) and servers:
        first = servers[0]
        if isinstance(first, Mapping):
            url = first.get("url")
            if isinstance(url, str):
                path = urlsplit(url).path.rstrip("/")
                if path and not path.startswith("/"):
                    path = f"/{path}"
                return path
    return ""


def _operations_from_paths(paths: object, context: str) -> set[tuple[str, str]]:
    """Extrae (ruta normalizada, método) de un mapa `paths` estilo OpenAPI."""
    mapping = _as_mapping(paths, context)
    operations: set[tuple[str, str]] = set()
    for raw_path, item in mapping.items():
        if not isinstance(raw_path, str):
            raise ParityError(f"{context}: clave de ruta inválida ({raw_path!r}).")
        item_map = _as_mapping(item, f"{context}.{raw_path}")
        normalized = _normalize_path(
            raw_path if raw_path.startswith("/") else f"/{raw_path}"
        )
        for method in HTTP_METHODS:
            if item_map.get(method) is not None:
                operations.add((normalized, method.upper()))
    return operations


def _contract_operations(
    spec: Mapping[str, object],
) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """Devuelve `(operaciones activas, operaciones pendientes)` del contrato.

    Una operación es pendiente cuando su mapping declara `x-pending: true`
    (booleano exacto). Las pendientes se separan para tolerar su ausencia en
    la app mientras estén en desarrollo.
    """
    raw_paths = _as_mapping(spec.get("paths"), "paths del contrato")
    base = _contract_base(spec)
    active: set[tuple[str, str]] = set()
    pending: set[tuple[str, str]] = set()
    for raw_path, item in raw_paths.items():
        if not isinstance(raw_path, str):
            raise ParityError(
                f"paths del contrato: clave de ruta inválida ({raw_path!r})."
            )
        item_map = _as_mapping(item, f"paths.{raw_path}")
        effective = _normalize_path(_join_path(base, raw_path))
        for method in HTTP_METHODS:
            operation = item_map.get(method)
            if operation is None:
                continue
            target = (
                pending
                if isinstance(operation, Mapping)
                and operation.get("x-pending") is True
                else active
            )
            target.add((effective, method.upper()))
    if not active and not pending:
        raise ParityError("El contrato no declara operaciones HTTP en `paths`.")
    return active, pending


def _app_operations(
    backend_dir: Path,
) -> tuple[set[tuple[str, str]], set[str]]:
    """Devuelve las operaciones que expone la app FastAPI y sus URLs de infra."""
    if not (backend_dir / "app" / "main.py").is_file():
        raise ParityError(f"No se encontró la app FastAPI en {backend_dir}.")
    sys.path.insert(0, str(backend_dir))
    try:
        from app.core.config import Settings
        from app.main import create_app
    except Exception as exc:
        raise ParityError(f"No se pudo importar la app FastAPI: {exc}") from exc

    # `model_construct` evita exigir secretos (GOFLEX_JWT_SECRET) solo para
    # inspeccionar rutas; el lifespan no se ejecuta y no se abre la BD.
    settings = Settings.model_construct()
    try:
        app = create_app(settings)
        schema = _as_mapping(app.openapi(), "esquema OpenAPI generado por FastAPI")
    except Exception as exc:
        raise ParityError(f"No se pudo generar el esquema de la app: {exc}") from exc

    operations = _operations_from_paths(
        schema.get("paths", {}), "paths generados por FastAPI"
    )
    infra_urls: set[str] = set()
    for url in (
        app.openapi_url,
        app.docs_url,
        app.redoc_url,
        app.swagger_ui_oauth2_redirect_url,
    ):
        if isinstance(url, str) and url:
            infra_urls.add(_normalize_path(url))
    return operations, infra_urls


def _expand_excludes(
    raw_excludes: Sequence[str], base: str, infra_urls: set[str]
) -> set[str]:
    excluded = set(infra_urls)
    for raw in raw_excludes:
        if not raw:
            continue
        path = raw if raw.startswith("/") else f"/{raw}"
        normalized = _normalize_path(path)
        excluded.add(normalized)
        if base and not (normalized == base or normalized.startswith(f"{base}/")):
            excluded.add(_normalize_path(_join_path(base, path)))
    return excluded


def _format_operation(operation: tuple[str, str]) -> str:
    path, method = operation
    return f"{method} {path}"


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(resolved)


def _print_block(
    title: str, operations: set[tuple[str, str]], marker: str = "❌"
) -> None:
    print(f"  {title}")
    for operation in sorted(operations):
        print(f"    {marker} {_format_operation(operation)}")


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Valida que los endpoints FastAPI y el contrato OpenAPI coincidan."
    )
    parser.add_argument(
        "--contract",
        type=Path,
        default=DEFAULT_CONTRACT,
        help="Ruta de openapi.yaml (por defecto docs/architecture/openapi.yaml).",
    )
    parser.add_argument(
        "--backend",
        type=Path,
        default=DEFAULT_BACKEND,
        help="Directorio del backend con app/main.py (por defecto backend/).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="RUTA",
        help="Ruta de infraestructura a ignorar (repetible), p. ej. /health.",
    )
    args = parser.parse_args(argv)

    contract_path: Path = args.contract
    backend_dir: Path = args.backend

    try:
        spec, yaml_warnings = _load_contract(contract_path)
        contract_ops, pending_ops = _contract_operations(spec)
        app_ops, infra_urls = _app_operations(backend_dir)
    except ParityError as exc:
        print(f"❌ {exc}")
        return 1

    base = _contract_base(spec)
    excluded = _expand_excludes(args.exclude, base, infra_urls)
    app_ops = {op for op in app_ops if op[0] not in excluded}
    contract_ops = {op for op in contract_ops if op[0] not in excluded}
    pending_ops = {op for op in pending_ops if op[0] not in excluded}

    declared_ops = contract_ops | pending_ops
    missing_in_contract = app_ops - declared_ops
    not_implemented = contract_ops - app_ops
    pending_not_implemented = pending_ops - app_ops
    pending_implemented = pending_ops & app_ops

    print("Paridad OpenAPI ↔ FastAPI (T-017, RF-001/RF-014)")
    print(f"  Contrato: {_display_path(contract_path)} (base {base or '/'})")
    print(f"  App:      {_display_path(backend_dir)} (FastAPI)")
    print(
        f"  Implementadas: {len(app_ops)} · "
        f"En contrato activas: {len(contract_ops)} · "
        f"Pendientes x-pending: {len(pending_ops)}"
    )
    if excluded:
        print(f"  Rutas excluidas: {', '.join(sorted(excluded))}")
    if yaml_warnings:
        lines = ", ".join(str(n) for n in yaml_warnings)
        print(
            "⚠️  YAML no estricto en el contrato: valores sin comillas que "
            f"empiezan con backtick (líneas {lines}); se interpretaron como texto."
        )
    if pending_not_implemented:
        _print_block(
            "Pendientes aprobadas (x-pending):",
            pending_not_implemented,
            marker="⏳",
        )
    if pending_implemented:
        _print_block(
            "Pendientes x-pending ya implementadas (podés quitar x-pending: true):",
            pending_implemented,
            marker="⚠️",
        )

    if missing_in_contract or not_implemented:
        if missing_in_contract:
            _print_block(
                "Implementadas que faltan en el contrato (ni activas ni pending):",
                missing_in_contract,
            )
        if not_implemented:
            _print_block(
                "Declaradas sin implementar (no pendientes):",
                not_implemented,
            )
        print(
            "❌ Paridad OpenAPI/spec fallida: "
            f"{len(missing_in_contract)} sin documentar, "
            f"{len(not_implemented)} declaradas sin implementar (no pendientes)."
        )
        print(
            "   Actualizá docs/architecture/openapi.yaml (o marcá la operación "
            "pendiente con `x-pending: true`) o backend/app/api/v1/ para "
            "alinearlos."
        )
        return 1

    print(
        f"✅ Paridad OpenAPI/spec OK: {len(app_ops)} operaciones "
        f"implementadas coinciden con el contrato activo ({len(contract_ops)}) "
        f"y las pendientes x-pending ({len(pending_ops)})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
