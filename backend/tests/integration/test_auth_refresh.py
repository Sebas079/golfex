"""Renovacion Android: rotacion, reutilizacion, revocacion y vigencia (T-002)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from auth_helpers import (
    db_events,
    db_sessions,
    db_tokens,
    set_session_fields,
    set_token_fields,
)
from conftest import TEST_PASSWORD, create_user

PASSWORD = TEST_PASSWORD


async def _login_android(ctx, username: str = "appuser") -> dict:
    response = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": username, "password": PASSWORD},
    )
    assert response.status_code == 200
    return response.json()


async def test_refresh_rotates_tokens_and_keeps_absolute_expiry(ctx) -> None:
    user = await create_user(ctx.factory, username="appuser", password=PASSWORD)
    login_body = await _login_android(ctx)
    absolute = login_body["absolute_expires_at"]

    response = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["absolute_expires_at"] == absolute
    assert body["refresh_token_expires_at"] == absolute
    assert body["refresh_token"] != login_body["refresh_token"]
    assert body["access_token"] != login_body["access_token"]
    assert body["user"]["username"] == "appuser"

    sessions = await db_sessions(ctx, user.id)
    assert len(sessions) == 1
    auth_session = sessions[0]
    assert auth_session.revoked_at is None
    assert auth_session.channel == "android"

    tokens = list(await db_tokens(ctx, auth_session.id))
    assert len(tokens) == 2
    old, new = tokens
    assert old.used_at is not None
    assert old.replaced_by_id == new.id
    assert new.replaced_by_id == old.id
    assert new.used_at is None
    assert new.revoked_at is None
    assert new.expires_at is not None

    successes = await db_events(ctx, user_id=user.id, action="session_refresh")
    assert any(event.result == "success" for event in successes)


async def test_reusing_consumed_refresh_revokes_session_and_tokens(ctx) -> None:
    user = await create_user(ctx.factory, username="reuse", password=PASSWORD)
    login_body = await _login_android(ctx, "reuse")
    rotated = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]

    reuse = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    assert reuse.status_code == 401
    assert reuse.json()["code"] == "refresh_token_invalid"

    sessions = await db_sessions(ctx, user.id)
    assert len(sessions) == 1
    assert sessions[0].revoked_at is not None
    tokens = await db_tokens(ctx, sessions[0].id)
    assert all(token.revoked_at is not None for token in tokens)

    # El refresh vigente de la sesion revocada tampoco renueva (RF-012/RF-016).
    after = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": new_refresh},
    )
    assert after.status_code == 401
    assert after.json()["code"] == "refresh_token_invalid"

    rejected = await db_events(ctx, user_id=user.id, action="session_refresh")
    assert any(event.result == "rejected" for event in rejected)
    revokes = await db_events(ctx, user_id=user.id, action="session_revoke")
    assert any(event.result == "success" for event in revokes)


async def test_unknown_refresh_token_is_rejected_without_changes(ctx) -> None:
    response = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": "token-desconocido"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "refresh_token_invalid"
    events = await db_events(ctx, action="session_refresh")
    assert len(events) == 1
    assert events[0].result == "rejected"
    assert events[0].user_id is None


@pytest.mark.parametrize(
    "scenario",
    [
        "expired_token",
        "revoked_token",
        "revoked_session",
        "expired_session",
        "inactive_user",
    ],
)
async def test_refresh_rejects_invalid_states(ctx, scenario: str) -> None:
    user = await create_user(
        ctx.factory, username=f"user-{scenario}", password=PASSWORD
    )
    login_body = await _login_android(ctx, f"user-{scenario}")
    sessions = await db_sessions(ctx, user.id)
    auth_session = sessions[0]
    tokens = await db_tokens(ctx, auth_session.id)
    token = tokens[0]
    now = datetime.now(UTC)

    if scenario == "expired_token":
        await set_token_fields(
            ctx,
            token.id,
            issued_at=now - timedelta(hours=2),
            expires_at=now - timedelta(hours=1),
        )
    elif scenario == "revoked_token":
        await set_token_fields(ctx, token.id, revoked_at=now)
    elif scenario == "revoked_session":
        await set_session_fields(ctx, auth_session.id, revoked_at=now)
    elif scenario == "expired_session":
        await set_session_fields(
            ctx,
            auth_session.id,
            created_at=now - timedelta(days=31),
            absolute_expires_at=now - timedelta(days=1),
        )
    elif scenario == "inactive_user":
        from auth_helpers import set_user_fields

        await set_user_fields(ctx, user.id, is_active=False)

    response = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "refresh_token_invalid"
    fresh_session = (await db_sessions(ctx, user.id))[0]
    fresh_token = (await db_tokens(ctx, auth_session.id))[0]
    if scenario == "revoked_session":
        assert fresh_session.revoked_at is not None
    else:
        assert fresh_session.revoked_at is None
    assert fresh_token.used_at is None
    if scenario == "revoked_token":
        assert fresh_token.revoked_at is not None
    else:
        assert fresh_token.revoked_at is None


async def test_refresh_channel_mismatch_is_rejected(ctx) -> None:
    user = await create_user(ctx.factory, username="cross-channel", password=PASSWORD)

    web = await ctx.client.post(
        "/api/v1/auth/web/login",
        json={"username": "cross-channel", "password": PASSWORD},
    )
    assert web.status_code == 200
    web_refresh = web.cookies.get("goflex_refresh")
    assert web_refresh

    android_cross = await ctx.client.post(
        "/api/v1/auth/android/refresh",
        json={"refresh_token": web_refresh},
    )
    assert android_cross.status_code == 401
    assert android_cross.json()["code"] == "refresh_token_invalid"

    ctx.client.cookies.clear()
    android = await _login_android(ctx, "cross-channel")
    web_cross = await ctx.client.post(
        "/api/v1/auth/web/refresh",
        headers={"Cookie": f"goflex_refresh={android['refresh_token']}"},
    )
    assert web_cross.status_code == 401
    assert web_cross.json()["code"] == "refresh_token_invalid"

    # Ninguna de las sesiones quedo revocada por un intento de canal cruzado.
    sessions = await db_sessions(ctx, user.id)
    assert all(item.revoked_at is None for item in sessions)


async def test_refresh_android_validates_body(ctx) -> None:
    missing = await ctx.client.post("/api/v1/auth/android/refresh", json={})
    empty = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": ""}
    )
    too_long = await ctx.client.post(
        "/api/v1/auth/android/refresh", json={"refresh_token": "x" * 513}
    )

    for response in (missing, empty, too_long):
        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"
