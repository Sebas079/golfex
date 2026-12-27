"""Sesion web: cookies, CSRF, refresh y logout (T-002, T-004, T-011)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from auth_helpers import (
    SCAN_PAYLOAD,
    db_events,
    db_sessions,
    db_tokens,
    set_session_fields,
    set_user_fields,
)
from conftest import (
    JWT_SECRET,
    TEST_PASSWORD,
    bearer_headers,
    create_auth_session,
    create_user,
    make_token,
)
from sqlalchemy import func, select

from app.core.security import hash_opaque_token
from app.db.models import Package, User

PASSWORD = TEST_PASSWORD


async def _login_web(ctx, username: str) -> tuple[dict, str, str, str]:
    response = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": username, "password": PASSWORD},
    )
    assert response.status_code == 200
    return (
        response.json(),
        response.cookies.get("goflex_access"),
        response.cookies.get("goflex_refresh"),
        response.json()["csrf_token"],
    )


async def test_web_refresh_requires_csrf_and_rotates(ctx) -> None:
    user = await create_user(ctx.factory, username="webuser", password=PASSWORD)
    login_body, access1, refresh1, csrf1 = await _login_web(ctx, "webuser")
    assert access1 and refresh1

    no_csrf = await ctx.client.post("/api/v1/auth/web/refresh")
    wrong_csrf = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": "incorrecto"}
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["code"] == "csrf_invalid"
    assert wrong_csrf.status_code == 403
    assert wrong_csrf.json()["code"] == "csrf_invalid"

    sessions = await db_sessions(ctx, user.id)
    tokens = await db_tokens(ctx, sessions[0].id)
    assert len(tokens) == 1
    assert tokens[0].used_at is None
    assert sessions[0].csrf_token_hash == hash_opaque_token(csrf1)

    rotated = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": csrf1}
    )

    assert rotated.status_code == 200
    body = rotated.json()
    assert body["csrf_token"] != csrf1
    assert body["absolute_expires_at"] == login_body["absolute_expires_at"]
    new_access = rotated.cookies.get("goflex_access")
    new_refresh = rotated.cookies.get("goflex_refresh")
    assert new_access and new_access != access1
    assert new_refresh and new_refresh != refresh1

    new_session = (await db_sessions(ctx, user.id))[0]
    assert new_session.csrf_token_hash == hash_opaque_token(body["csrf_token"])
    assert new_session.csrf_token_hash != hash_opaque_token(csrf1)
    new_tokens = list(await db_tokens(ctx, new_session.id))
    assert len(new_tokens) == 2
    assert {token.used_at is None for token in new_tokens} == {True, False}
    assert new_session.revoked_at is None

    # El CSRF anterior ya no es valido para la sesion rotada.
    stale_csrf = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": csrf1}
    )
    assert stale_csrf.status_code == 403
    assert stale_csrf.json()["code"] == "csrf_invalid"

    second = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": body["csrf_token"]}
    )
    assert second.status_code == 200
    assert second.json()["absolute_expires_at"] == login_body["absolute_expires_at"]


async def test_web_refresh_reuse_revokes_session(ctx) -> None:
    user = await create_user(ctx.factory, username="webreuse", password=PASSWORD)
    _login_body, _access, old_refresh, csrf1 = await _login_web(ctx, "webreuse")
    rotated = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": csrf1}
    )
    assert rotated.status_code == 200
    csrf2 = rotated.json()["csrf_token"]

    ctx.client.cookies.clear()
    reuse = await ctx.client.post(
        "/api/v1/auth/web/refresh",
        headers={
            "X-CSRF-Token": csrf2,
            "Cookie": f"goflex_refresh={old_refresh}",
        },
    )

    assert reuse.status_code == 401
    assert reuse.json()["code"] == "refresh_token_invalid"
    sessions = await db_sessions(ctx, user.id)
    assert sessions[0].revoked_at is not None
    tokens = await db_tokens(ctx, sessions[0].id)
    assert all(token.revoked_at is not None for token in tokens)


async def test_web_refresh_missing_cookie_is_unauthorized(ctx) -> None:
    await create_user(ctx.factory, username="webmissing", password=PASSWORD)
    await _login_web(ctx, "webmissing")
    ctx.client.cookies.clear()

    response = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": "cualquiera"}
    )

    assert response.status_code == 401
    assert response.json()["code"] == "refresh_token_invalid"


async def test_cookie_auth_requires_csrf_for_state_changes_only(ctx) -> None:
    user = await create_user(ctx.factory, username="csrfuser", password=PASSWORD)
    _body, _access, _refresh, csrf = await _login_web(ctx, "csrfuser")

    read = await ctx.client.get("/api/v1/packages")
    assert read.status_code == 200
    assert read.json()["items"] == []

    denied = await ctx.client.post("/api/v1/receptions/scan", json=SCAN_PAYLOAD)
    assert denied.status_code == 403
    assert denied.json()["code"] == "csrf_invalid"
    async with ctx.factory() as session:
        packages = await session.scalar(select(func.count()).select_from(Package))
    assert packages == 0

    allowed = await ctx.client.post(
        "/api/v1/receptions/scan",
        json=SCAN_PAYLOAD,
        headers={"X-CSRF-Token": csrf},
    )
    assert allowed.status_code == 201
    async with ctx.factory() as session:
        packages = await session.scalar(select(func.count()).select_from(Package))
    assert packages == 1
    assert user.id is not None


async def test_logout_web_revokes_session_clears_cookies_and_needs_csrf(ctx) -> None:
    user = await create_user(ctx.factory, username="logoutweb", password=PASSWORD)
    _body, access, refresh, csrf = await _login_web(ctx, "logoutweb")
    assert access and refresh

    without_csrf = await ctx.client.post("/api/v1/auth/logout")
    assert without_csrf.status_code == 403
    assert without_csrf.json()["code"] == "csrf_invalid"
    still_valid = await ctx.client.get("/api/v1/packages")
    assert still_valid.status_code == 200

    logout = await ctx.client.post(
        "/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}
    )
    assert logout.status_code == 204
    cookie_headers = logout.headers.get_list("set-cookie")
    assert len(cookie_headers) == 2
    joined = " | ".join(cookie_headers).lower()
    assert "goflex_access=" in joined
    assert "goflex_refresh=" in joined
    assert joined.count("max-age=0") == 2
    assert joined.count("path=/api/v1") == 2
    assert joined.count("httponly") == 2
    assert joined.count("secure") == 2
    assert joined.count("samesite=strict") == 2

    revoked = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {access}"}
    )
    assert revoked.status_code == 401
    assert revoked.json()["code"] == "unauthorized"

    ctx.client.cookies.clear()
    refresh_after = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": refresh}
    )
    assert refresh_after.status_code == 401

    sessions = await db_sessions(ctx, user.id)
    assert sessions[0].revoked_at is not None
    tokens = await db_tokens(ctx, sessions[0].id)
    assert all(token.revoked_at is not None for token in tokens)
    assert await db_events(ctx, user_id=user.id, action="logout")
    assert await db_events(ctx, user_id=user.id, action="session_revoke")


async def test_logout_bearer_android_revokes_session(ctx) -> None:
    await create_user(ctx.factory, username="logoutapp", password=PASSWORD)
    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "logoutapp", "password": PASSWORD},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]
    refresh = login.json()["refresh_token"]

    logout = await ctx.client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"}
    )

    assert logout.status_code == 204
    assert logout.headers.get_list("set-cookie") == []
    after = await ctx.client.get(
        "/api/v1/packages", headers={"Authorization": f"Bearer {access}"}
    )
    assert after.status_code == 401
    refreshed = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": refresh}
    )
    assert refreshed.status_code == 401


async def test_logout_requires_authentication(ctx) -> None:
    response = await ctx.client.post("/api/v1/auth/logout")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_access_token_validation_cases(ctx) -> None:
    user = await create_user(ctx.factory, username="tokenuser", password=PASSWORD)
    other = await create_user(ctx.factory, username="otheruser", password=PASSWORD)

    valid_session, _csrf = await create_auth_session(
        ctx.factory, user, channel="android"
    )
    valid_headers = await bearer_headers(ctx, user)
    assert (
        await ctx.client.get("/api/v1/packages", headers=valid_headers)
    ).status_code == 200

    expired = make_token("tokenuser", sid=str(valid_session.id), expires_in=-5)
    unknown_sid = make_token("tokenuser", sid=str(uuid.uuid4()))
    wrong_sub = make_token("otheruser", sid=str(valid_session.id))
    wrong_secret = make_token(
        "tokenuser",
        sid=str(valid_session.id),
        secret="otro-secreto-suficientemente-largo",
    )
    no_sid = jwt.encode(
        {
            "sub": "tokenuser",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    other_session, _ = await create_auth_session(ctx.factory, other, channel="android")
    other_sid_token = make_token("tokenuser", sid=str(other_session.id))

    for token in (
        expired,
        unknown_sid,
        wrong_sub,
        wrong_secret,
        no_sid,
        other_sid_token,
    ):
        response = await ctx.client.get(
            "/api/v1/packages", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401
        assert response.json()["code"] == "unauthorized"

    # Sesion revocada.
    revoked_headers = await bearer_headers(ctx, user)
    revoked_token = revoked_headers["Authorization"].split()[1]
    revoked_sid = uuid.UUID(
        jwt.decode(revoked_token, JWT_SECRET, algorithms=["HS256"])["sid"]
    )
    await set_session_fields(ctx, revoked_sid, revoked_at=datetime.now(UTC))
    revoked = await ctx.client.get("/api/v1/packages", headers=revoked_headers)
    assert revoked.status_code == 401

    # Vigencia absoluta vencida.
    expired_headers = await bearer_headers(ctx, user)
    expired_token = expired_headers["Authorization"].split()[1]
    expired_sid = uuid.UUID(
        jwt.decode(expired_token, JWT_SECRET, algorithms=["HS256"])["sid"]
    )
    now = datetime.now(UTC)
    await set_session_fields(
        ctx,
        expired_sid,
        created_at=now - timedelta(days=31),
        absolute_expires_at=now - timedelta(days=1),
    )
    absolute_expired = await ctx.client.get("/api/v1/packages", headers=expired_headers)
    assert absolute_expired.status_code == 401

    # Cuenta inactiva (RF-016).
    await set_user_fields(ctx, user.id, is_active=False)
    inactive = await ctx.client.get("/api/v1/packages", headers=valid_headers)
    assert inactive.status_code == 401


@pytest.mark.parametrize("path", ["/api/v1/packages", "/api/v1/auth/logout"])
async def test_cookie_for_android_session_is_rejected(ctx, path: str) -> None:
    await create_user(ctx.factory, username="cookiecross", password=PASSWORD)
    login = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "cookiecross", "password": PASSWORD},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]
    method = ctx.client.get if path.endswith("packages") else ctx.client.post

    response = await method(path, headers={"Cookie": f"goflex_access={access}"})

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_csrf_rejected_refresh_records_security_event(ctx) -> None:
    user = await create_user(ctx.factory, username="refreshevent", password=PASSWORD)
    await _login_web(ctx, "refreshevent")

    rejected = await ctx.client.post(
        "/api/v1/auth/web/refresh", headers={"X-CSRF-Token": "incorrecto"}
    )

    assert rejected.status_code == 403
    assert rejected.json()["code"] == "csrf_invalid"
    events = await db_events(ctx, user_id=user.id, action="session_refresh")
    assert len(events) == 1
    assert events[0].result == "rejected"


async def test_web_session_events_and_logs_have_no_sensitive_data(ctx, caplog) -> None:
    user = await create_user(
        ctx.factory,
        username="websecreta",
        display_name="Nombre Web Secreto",
        role="admin",
        password=PASSWORD,
    )
    login = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": user.username, "password": PASSWORD},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    access_cookie = login.cookies.get("goflex_access")
    refresh_cookie = login.cookies.get("goflex_refresh")
    assert access_cookie and refresh_cookie

    wrong_password = "OtraClave123!"
    await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": user.username, "password": wrong_password},
    )
    await ctx.client.post(
        "/api/v1/auth/web/refresh",
        headers={"X-CSRF-Token": "csrf-incorrecto"},
    )

    async with ctx.factory() as session:
        password_hash = await session.scalar(
            select(User.password_hash).where(User.id == user.id)
        )
    events = await db_events(ctx, user_id=user.id)
    assert {event.action for event in events} >= {"login", "session_refresh"}
    rendered = " ".join(
        f"{event.occurred_at} {event.user_id} {event.action} {event.result}"
        for event in events
    )
    log_text = "\n".join(record.getMessage() for record in caplog.records)
    secrets = [
        PASSWORD,
        wrong_password,
        csrf,
        access_cookie,
        refresh_cookie,
        "csrf-incorrecto",
        user.username,
        user.display_name,
        str(password_hash),
    ]
    for secret in secrets:
        assert secret not in rendered
        assert secret not in log_text
