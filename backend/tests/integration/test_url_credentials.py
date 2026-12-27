"""RF-061: rechazo de tokens o credenciales enviados en la URL."""

from __future__ import annotations

import logging

import pytest
from conftest import TEST_PASSWORD, create_user
from sqlalchemy import select

from app.db.models import AuthSession
from app.main import RedactQueryStringFilter

SECRET_VALUE = "valor-secreto-en-url-9931"


@pytest.mark.parametrize(
    "key",
    [
        "token",
        "access_token",
        "refresh_token",
        "password",
        "passwd",
        "secret",
        "credential",
        "authorization",
        "api_key",
        "apikey",
        "jwt",
        "csrf",
        "csrf_token",
        "session",
        "session_id",
        "username",
        "user",
        "usuario",
        "clave",
        "contrasena",
        "Token",
        "MYTOKEN",
    ],
)
async def test_credentials_in_query_are_rejected(ctx, auth_headers, key: str) -> None:
    response = await ctx.client.get(
        "/api/v1/packages",
        params={key: SECRET_VALUE},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["X-Correlation-Id"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    body = response.json()
    assert body["code"] == "credentials_in_url"
    assert body["status"] == 400
    assert body["title"] == "Credenciales en la URL no permitidas"
    assert body["instance"] == "/api/v1/packages"
    assert SECRET_VALUE not in response.text
    assert SECRET_VALUE not in body["detail"]


async def test_empty_credential_parameter_is_still_rejected(ctx, auth_headers) -> None:
    response = await ctx.client.get(
        "/api/v1/packages",
        params={"token": ""},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["code"] == "credentials_in_url"


async def test_credentials_in_url_do_not_issue_sessions(ctx) -> None:
    await create_user(ctx.factory, username="url-login", password=TEST_PASSWORD)

    response = await ctx.client.post(
        "/api/v1/auth/web/login",
        params={"password": TEST_PASSWORD},
        json={"username": "url-login", "password": TEST_PASSWORD},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "credentials_in_url"
    assert TEST_PASSWORD not in response.text
    assert response.headers.get_list("set-cookie") == []
    async with ctx.factory() as session:
        sessions = (await session.scalars(select(AuthSession))).all()
    assert sessions == []


async def test_normal_query_parameters_are_allowed(ctx, auth_headers) -> None:
    response = await ctx.client.get(
        "/api/v1/packages",
        params={"tracking_code": "4212345678", "page": 1, "page_size": 20},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["page"] == 1
    assert body["page_size"] == 20


def test_access_log_filter_redacts_query_strings() -> None:
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        (
            "203.0.113.10:1234",
            "POST",
            f"/api/v1/auth/web/login?password={SECRET_VALUE}",
            "1.1",
            400,
        ),
        None,
    )

    assert RedactQueryStringFilter().filter(record) is True
    message = record.getMessage()
    assert SECRET_VALUE not in message
    assert "/api/v1/auth/web/login?<redacted>" in message


async def test_rejected_url_credentials_are_not_logged(ctx, caplog) -> None:
    access_logger = logging.getLogger("uvicorn.access")
    assert any(isinstance(item, RedactQueryStringFilter) for item in access_logger.filters)
    with caplog.at_level(logging.INFO):
        response = await ctx.client.get(
            "/api/v1/packages",
            params={"token": SECRET_VALUE},
        )
        access_logger.info(
            '%s - "%s %s HTTP/%s" %d',
            "203.0.113.10:1234",
            "GET",
            f"/api/v1/packages?token={SECRET_VALUE}",
            "1.1",
            response.status_code,
        )

    assert response.status_code == 400
    assert SECRET_VALUE not in response.text
    server_log = "\n".join(
        record.getMessage() for record in caplog.records if record.name != "httpx"
    )
    assert SECRET_VALUE not in server_log
    assert "?<redacted>" in server_log
