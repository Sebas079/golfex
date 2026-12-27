"""Operacion de plataforma para inicializar el primer `admin` (T-009).

Se ejecuta fuera de la API publica, nunca mediante HTTP:

    python -m app.cli.init_admin --username admin --display-name "Admin"
    python -m app.cli.init_admin --username admin --display-name "Admin" --password-stdin

Modelo de autorizacion de plataforma:
- El secreto configurado vive en `GOFLEX_PLATFORM_ADMIN_TOKEN` (obligatorio y
  no puede estar vacio ni ser solo espacios).
- Por defecto la CLI usa ese valor configurado como token presentado y el
  servicio lo compara en tiempo constante; en ese modo el control efectivo es
  el acceso al shell/entorno y a la base de datos.
- Defensa en profundidad: `--platform-token-stdin` lee el token presentado de
  la entrada estandar (sin exponerlo en argv ni en ps) y el servicio lo
  compara contra el configurado. Si se kombin con `--password-stdin`, el token
  ocupa la primera linea y la contrasena la segunda.
- El token nunca se imprime ni se registra en logs/salida. Solo crea la cuenta
  si no existe ningun `admin` activo y no imprime contrasenas ni datos.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from collections.abc import Sequence

from app.core.config import Settings, get_settings
from app.core.errors import ProblemError
from app.db.models import User
from app.db.session import build_engine, build_session_factory
from app.repositories.sqlalchemy import UnitOfWork
from app.services.users import initialize_first_admin


def _read_password(*, from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Contrasena del primer administrador: ")
    second = getpass.getpass("Repetir contrasena: ")
    if first != second:
        raise ValueError("Las contrasenas no coinciden.")
    return first


def _read_platform_token(*, from_stdin: bool, settings: Settings) -> str | None:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    return settings.platform_admin_token


async def _initialize(
    settings: Settings,
    *,
    platform_token: str | None,
    username: str,
    display_name: str,
    password: str,
) -> User:
    engine = build_engine(settings.database_url)
    try:
        factory = build_session_factory(engine)
        async with factory() as session:
            uow = UnitOfWork(session)
            return await initialize_first_admin(
                uow,
                settings,
                platform_token=platform_token,
                username=username,
                display_name=display_name,
                password=password,
            )
    finally:
        await engine.dispose()


def main(
    argv: Sequence[str] | None = None,
    *,
    settings: Settings | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli.init_admin",
        description=(
            "Inicializa el primer usuario admin mediante una operacion de "
            "plataforma fuera de la API publica (SPEC-006 RF-047/RF-048)."
        ),
    )
    parser.add_argument("--username", required=True, help="Nombre de usuario.")
    parser.add_argument("--display-name", required=True, help="Nombre visible.")
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="Lee la contrasena desde la entrada estandar (sin argumentos).",
    )
    parser.add_argument(
        "--platform-token-stdin",
        action="store_true",
        help=(
            "Lee el token de plataforma presentado desde la entrada estandar "
            "(sin exponerlo en argv); se compara contra el configurado."
        ),
    )
    args = parser.parse_args(argv)

    runtime_settings = settings or get_settings()
    try:
        platform_token = _read_platform_token(
            from_stdin=args.platform_token_stdin, settings=runtime_settings
        )
        password = _read_password(from_stdin=args.password_stdin)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if not password:
        print("Error: la contrasena no puede estar vacia.", file=sys.stderr)
        return 2

    try:
        asyncio.run(
            _initialize(
                runtime_settings,
                platform_token=platform_token,
                username=args.username,
                display_name=args.display_name,
                password=password,
            )
        )
    except ProblemError as exc:
        print(f"Error: {exc.code}: {exc.detail}", file=sys.stderr)
        return 1
    except Exception:
        # Sin trazas ni datos sensibles en consola.
        print("Error: no se pudo inicializar el primer administrador.", file=sys.stderr)
        return 1

    print("Primer administrador inicializado.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
