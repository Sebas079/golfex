"""CLI de plataforma para inicializar el primer `admin` (T-009, RF-047/RF-048)."""

from __future__ import annotations

import asyncio
import io
import sys
from collections.abc import Sequence

import pytest
from conftest import TEST_PASSWORD
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.cli import init_admin
from app.core.config import Settings
from app.core.security import verify_password
from app.db.base import Base
from app.db.models import SecurityEvent, User
from app.db.session import build_engine, build_session_factory

JWT_SECRET = "test-secret-with-enough-length-0001"
PLATFORM_TOKEN = "platform-secret-token"
PASSWORD = TEST_PASSWORD


def _database_url(tmp_path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'cli-test.db').as_posix()}"


def _settings(database_url: str, *, token: str | None = PLATFORM_TOKEN) -> Settings:
    return Settings(
        database_url=database_url,
        jwt_secret=JWT_SECRET,
        env="test",
        platform_admin_token=token,
    )


async def _prepare_database(database_url: str) -> None:
    engine = build_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


async def _snapshot(
    database_url: str,
) -> tuple[list[User], list[SecurityEvent]]:
    engine = build_engine(database_url)
    try:
        factory: async_sessionmaker[AsyncSession] = build_session_factory(engine)
        async with factory() as session:
            users = list((await session.scalars(select(User).order_by(User.username))).all())
            events = list(
                (
                    await session.scalars(select(SecurityEvent).order_by(SecurityEvent.occurred_at))
                ).all()
            )
            return users, events
    finally:
        await engine.dispose()


def _feed_stdin(monkeypatch: pytest.MonkeyPatch, content: str) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(content))


def test_cli_initializes_first_admin_and_rejects_second(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    url = _database_url(tmp_path)
    asyncio.run(_prepare_database(url))
    settings = _settings(url)

    _feed_stdin(monkeypatch, f"{PASSWORD}\n")
    first_code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--password-stdin",
        ],
        settings=settings,
    )
    first_output = capsys.readouterr()
    assert first_code == 0
    assert "Primer administrador inicializado." in first_output.out
    assert first_output.err == ""
    assert PASSWORD not in first_output.out + first_output.err
    assert "rootadmin" not in first_output.out + first_output.err

    users, events = asyncio.run(_snapshot(url))
    assert len(users) == 1
    created = users[0]
    assert created.username == "rootadmin"
    assert created.display_name == "Root Admin"
    assert created.role == "admin"
    assert created.is_active is True
    assert created.must_change_password is False
    assert created.password_hash.startswith("$argon2id$")
    assert verify_password(PASSWORD, created.password_hash)
    assert len(events) == 1
    assert events[0].action == "first_admin_init"
    assert events[0].result == "success"
    assert events[0].user_id == created.id

    _feed_stdin(monkeypatch, f"{PASSWORD}\n")
    second_code = init_admin.main(
        [
            "--username",
            "secondadmin",
            "--display-name",
            "Second Admin",
            "--password-stdin",
        ],
        settings=settings,
    )
    second_output = capsys.readouterr()
    assert second_code == 1
    assert "first_admin_already_exists" in second_output.err
    assert PASSWORD not in second_output.out + second_output.err
    assert "secondadmin" not in second_output.out + second_output.err
    assert "Traceback" not in second_output.out + second_output.err

    users_after, events_after = asyncio.run(_snapshot(url))
    assert [user.username for user in users_after] == ["rootadmin"]
    assert [event.result for event in events_after] == ["success", "rejected"]
    assert events_after[1].action == "first_admin_init"
    assert events_after[1].user_id is None


def test_cli_rejects_missing_platform_authorization(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    url = _database_url(tmp_path)
    asyncio.run(_prepare_database(url))
    settings = _settings(url, token=None)
    _feed_stdin(monkeypatch, f"{PASSWORD}\n")

    code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--password-stdin",
        ],
        settings=settings,
    )
    output = capsys.readouterr()
    assert code == 1
    assert "platform_authorization_required" in output.err
    assert PASSWORD not in output.out + output.err
    assert "rootadmin" not in output.out + output.err
    assert "Traceback" not in output.out + output.err

    users, events = asyncio.run(_snapshot(url))
    assert users == []
    assert len(events) == 1
    assert events[0].action == "first_admin_init"
    assert events[0].result == "rejected"
    assert events[0].user_id is None


def test_cli_password_prompt_mismatch_and_empty(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _settings(_database_url(tmp_path))

    responses: Sequence[str] = ["Password123!", "Different123!"]
    iterator = iter(responses)
    monkeypatch.setattr(init_admin.getpass, "getpass", lambda _prompt: next(iterator))
    mismatch = init_admin.main(
        ["--username", "rootadmin", "--display-name", "Root Admin"],
        settings=settings,
    )
    mismatch_output = capsys.readouterr()
    assert mismatch == 2
    assert "no coinciden" in mismatch_output.err
    assert "Different123!" not in mismatch_output.err
    assert "Password123!" not in mismatch_output.err

    empty_iterator = iter(["", ""])
    monkeypatch.setattr(init_admin.getpass, "getpass", lambda _prompt: next(empty_iterator))
    empty = init_admin.main(
        ["--username", "rootadmin", "--display-name", "Root Admin"],
        settings=settings,
    )
    empty_output = capsys.readouterr()
    assert empty == 2
    assert "no puede estar vacia" in empty_output.err


@pytest.mark.parametrize("token", ["", "   "])
def test_cli_rejects_empty_or_blank_platform_token(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], token: str
) -> None:
    url = _database_url(tmp_path)
    asyncio.run(_prepare_database(url))
    settings = _settings(url, token=token)
    _feed_stdin(monkeypatch, f"{PASSWORD}\n")

    code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--password-stdin",
        ],
        settings=settings,
    )
    output = capsys.readouterr()
    assert code == 1
    assert "platform_authorization_required" in output.err
    assert PASSWORD not in output.out + output.err
    assert "rootadmin" not in output.out + output.err
    assert "Traceback" not in output.out + output.err

    users, events = asyncio.run(_snapshot(url))
    assert users == []
    assert len(events) == 1
    assert events[0].action == "first_admin_init"
    assert events[0].result == "rejected"


def test_cli_platform_token_stdin_rejects_wrong_token(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    url = _database_url(tmp_path)
    asyncio.run(_prepare_database(url))
    settings = _settings(url)
    wrong_token = "token-presentado-incorrecto"
    _feed_stdin(monkeypatch, f"{wrong_token}\n")
    monkeypatch.setattr(init_admin.getpass, "getpass", lambda _prompt: PASSWORD)

    code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--platform-token-stdin",
        ],
        settings=settings,
    )
    output = capsys.readouterr()
    assert code == 1
    assert "platform_authorization_required" in output.err
    assert wrong_token not in output.out + output.err
    assert PLATFORM_TOKEN not in output.out + output.err
    assert PASSWORD not in output.out + output.err
    assert "rootadmin" not in output.out + output.err
    assert "Traceback" not in output.out + output.err

    users, events = asyncio.run(_snapshot(url))
    assert users == []
    assert len(events) == 1
    assert events[0].result == "rejected"


def test_cli_platform_token_stdin_authorizes_with_configured_secret(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    url = _database_url(tmp_path)
    asyncio.run(_prepare_database(url))
    settings = _settings(url)
    _feed_stdin(monkeypatch, f"{PLATFORM_TOKEN}\n")
    monkeypatch.setattr(init_admin.getpass, "getpass", lambda _prompt: PASSWORD)

    code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--platform-token-stdin",
        ],
        settings=settings,
    )
    output = capsys.readouterr()
    assert code == 0
    assert "Primer administrador inicializado." in output.out
    assert output.err == ""
    assert PLATFORM_TOKEN not in output.out + output.err
    assert PASSWORD not in output.out + output.err
    assert "rootadmin" not in output.out + output.err

    users, events = asyncio.run(_snapshot(url))
    assert [user.username for user in users] == ["rootadmin"]
    assert [event.result for event in events] == ["success"]


def test_cli_hides_unexpected_error_details(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _settings(_database_url(tmp_path))
    _feed_stdin(monkeypatch, f"{PASSWORD}\n")

    async def _boom(*_args: object, **_kwargs: object) -> User:
        raise RuntimeError("detalle-interno-secreto")

    monkeypatch.setattr(init_admin, "_initialize", _boom)
    code = init_admin.main(
        [
            "--username",
            "rootadmin",
            "--display-name",
            "Root Admin",
            "--password-stdin",
        ],
        settings=settings,
    )
    output = capsys.readouterr()
    assert code == 1
    assert "detalle-interno-secreto" not in output.out + output.err
    assert "Traceback" not in output.out + output.err
    assert "no se pudo inicializar" in output.err
    assert PASSWORD not in output.out + output.err
