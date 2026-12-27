"""Errores HTTP 404/405 uniformes como RFC 7807 (SPEC-006)."""

from __future__ import annotations


async def test_unknown_route_returns_problem_json(ctx) -> None:
    response = await ctx.client.get("/api/v1/ruta-inexistente")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["X-Correlation-Id"]
    body = response.json()
    assert body["type"] == "https://goflex.local/problems/not-found"
    assert body["title"] == "Recurso no encontrado"
    assert body["status"] == 404
    assert body["code"] == "not_found"
    assert body["instance"] == "/api/v1/ruta-inexistente"
    assert body["correlation_id"]
    assert "traceback" not in response.text.lower()
    assert "detail" in body


async def test_wrong_method_returns_problem_json_and_preserves_allow_header(ctx) -> None:
    response = await ctx.client.get("/api/v1/auth/web/login")

    assert response.status_code == 405
    assert response.headers["content-type"].startswith("application/problem+json")
    allow = response.headers.get("allow", "")
    assert "POST" in allow
    body = response.json()
    assert body["type"] == "https://goflex.local/problems/method-not-allowed"
    assert body["title"] == "Método no permitido"
    assert body["status"] == 405
    assert body["code"] == "method_not_allowed"
    assert body["instance"] == "/api/v1/auth/web/login"
    assert "traceback" not in response.text.lower()


async def test_public_register_route_still_returns_problem_404(ctx) -> None:
    response = await ctx.client.post(
        "/api/v1/auth/register",
        json={"username": "ana", "password": "Password123!"},
    )

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "not_found"


async def test_auth_and_validation_problem_responses_unchanged(ctx) -> None:
    unauthorized = await ctx.client.get("/api/v1/users")
    assert unauthorized.status_code == 401
    assert unauthorized.headers["content-type"].startswith("application/problem+json")
    assert unauthorized.json()["code"] == "unauthorized"

    validation = await ctx.client.post(
        "/api/v1/auth/android/login",
        json={"username": "", "password": ""},
    )
    assert validation.status_code == 422
    assert validation.headers["content-type"].startswith("application/problem+json")
    assert validation.json()["code"] == "validation_error"
