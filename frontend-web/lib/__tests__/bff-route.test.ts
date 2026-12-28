// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "@/app/api/goflex/[...path]/route";

const SESSION = {
  user: {
    id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
    username: "admin",
    display_name: "Admin General",
    role: "admin",
    must_change_password: false,
  },
  access_token_expires_at: "2026-12-27T12:15:00.000Z",
  absolute_expires_at: "2099-01-01T00:00:00.000Z",
  csrf_token: "csrf-login",
};

const PACKAGE_ID = "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607";

interface RequestOptions {
  method?: string;
  body?: string;
  contentType?: string;
  cookies?: Record<string, string>;
  headers?: Record<string, string>;
}

function makeRequest(
  path: string,
  options: RequestOptions = {},
): NextRequest {
  const headers = new Headers(options.headers);
  if (options.contentType) {
    headers.set("content-type", options.contentType);
  }
  if (options.cookies) {
    headers.set(
      "cookie",
      Object.entries(options.cookies)
        .map(([name, value]) => `${name}=${value}`)
        .join("; "),
    );
  }
  return new NextRequest(`http://localhost:3000/api/goflex/${path}`, {
    method: options.method ?? "GET",
    headers,
    body: options.body,
  });
}

function upstreamJson(
  body: unknown,
  status = 200,
  cookies: string[] = [],
  headers: Record<string, string> = {},
): Response {
  const response = new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...headers },
  });
  for (const cookie of cookies) {
    response.headers.append("set-cookie", cookie);
  }
  return response;
}

function context(path: string[]): { params: { path: string[] } } {
  return { params: { path } };
}

beforeEach(() => {
  vi.stubEnv("GOFLEX_API_URL", "http://backend.test/api/v1");
  vi.stubEnv("GOFLEX_DEV_TOKEN", "");
  vi.stubEnv("NODE_ENV", "test");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("BFF /api/goflex/[...path] (SPEC-006)", () => {
  it("reenvia el login, reescribe Path=/api/v1 y fija la cookie CSRF httpOnly", async () => {
    vi.stubEnv("GOFLEX_DEV_TOKEN", "dev-secret");
    const upstream = upstreamJson(SESSION, 200, [
      "goflex_access=access-1; Path=/api/v1; Max-Age=900; Secure; HttpOnly; SameSite=strict",
      "goflex_refresh=refresh-1; Path=/api/v1; Max-Age=600; Secure; HttpOnly; SameSite=strict",
    ]);
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(upstream);
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("auth/web/login", {
      method: "POST",
      contentType: "application/json",
      body: JSON.stringify({ username: "admin", password: "Clave#1234" }),
      cookies: { goflex_csrf: "csrf-viejo", otra: "x" },
    });
    const response = await POST(request, context(["auth", "web", "login"]));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [target, init] = fetchMock.mock.calls[0] ?? [];
    expect(String(target)).toBe("http://backend.test/api/v1/auth/web/login");
    expect(init?.method).toBe("POST");
    const sentHeaders = init?.headers as Headers;
    expect(sentHeaders.get("cookie")).toBeNull();
    expect(sentHeaders.get("authorization")).toBeNull();
    expect(sentHeaders.get("x-csrf-token")).toBe("csrf-viejo");
    expect(init?.body).toBe(
      JSON.stringify({ username: "admin", password: "Clave#1234" }),
    );

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toBe("application/json");
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(await response.json()).toEqual(SESSION);

    const cookies = response.headers.getSetCookie();
    expect(cookies).toHaveLength(3);
    expect(cookies.some((cookie) => cookie.includes("/api/v1"))).toBe(false);
    expect(cookies.find((cookie) => cookie.startsWith("goflex_access="))).toBe(
      "goflex_access=access-1; Max-Age=900; Secure; HttpOnly; SameSite=strict; Path=/",
    );
    expect(cookies.find((cookie) => cookie.startsWith("goflex_refresh="))).toBe(
      "goflex_refresh=refresh-1; Max-Age=600; Secure; HttpOnly; SameSite=strict; Path=/",
    );
    const csrfCookie = cookies.find((cookie) =>
      cookie.startsWith("goflex_csrf="),
    );
    expect(csrfCookie).toBeDefined();
    expect(csrfCookie).toMatch(
      /^goflex_csrf=csrf-login; Path=\/; HttpOnly; SameSite=Strict; Secure; Max-Age=\d+$/,
    );
  });

  it("renueva la sesion con la cookie refresh y prioriza el CSRF del cliente", async () => {
    const rotated = { ...SESSION, csrf_token: "csrf-rotado" };
    const upstream = upstreamJson(rotated, 200, [
      "goflex_access=access-2; Path=/api/v1; Max-Age=900; Secure; HttpOnly; SameSite=strict",
      "goflex_refresh=refresh-2; Path=/api/v1; Max-Age=600; Secure; HttpOnly; SameSite=strict",
    ]);
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(upstream);
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("auth/web/refresh", {
      method: "POST",
      cookies: {
        goflex_access: "access-1",
        goflex_refresh: "refresh-1",
        goflex_csrf: "csrf-cookie",
        otra: "x",
      },
      headers: { "X-CSRF-Token": "csrf-cliente" },
    });
    const response = await POST(request, context(["auth", "web", "refresh"]));

    const [target, init] = fetchMock.mock.calls[0] ?? [];
    expect(String(target)).toBe("http://backend.test/api/v1/auth/web/refresh");
    const sentHeaders = init?.headers as Headers;
    expect(sentHeaders.get("cookie")).toBe(
      "goflex_access=access-1; goflex_refresh=refresh-1",
    );
    expect(sentHeaders.get("x-csrf-token")).toBe("csrf-cliente");
    expect(response.status).toBe(200);
    const cookies = response.headers.getSetCookie();
    expect(
      cookies.some((cookie) => cookie === "goflex_csrf=csrf-rotado;" || cookie.startsWith("goflex_csrf=csrf-rotado;")),
    ).toBe(true);
    expect(cookies.some((cookie) => cookie.includes("Path=/"))).toBe(true);
  });

  it.each([401, 403])(
    "expira la cookie CSRF cuando la renovacion responde %i",
    async (status) => {
      const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
        upstreamJson(
          {
            title: "Sesion no renovable",
            status,
            code:
              status === 401 ? "refresh_token_invalid" : "csrf_invalid",
            detail:
              status === 401
                ? "La sesión no puede renovarse. Inicie sesión de nuevo."
                : "La operación requiere un token CSRF válido para la sesión actual.",
          },
          status,
        ),
      );
      vi.stubGlobal("fetch", fetchMock);

      const request = makeRequest("auth/web/refresh", {
        method: "POST",
        cookies: { goflex_refresh: "refresh-1", goflex_csrf: "csrf-1" },
      });
      const response = await POST(request, context(["auth", "web", "refresh"]));

      expect(response.status).toBe(status);
      const cookies = response.headers.getSetCookie();
      expect(cookies).toHaveLength(1);
      expect(cookies[0]).toContain("goflex_csrf=;");
      expect(cookies[0]).toContain("Max-Age=0");
      const sentHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
      expect(sentHeaders.get("cookie")).toBe("goflex_refresh=refresh-1");
      expect(sentHeaders.get("x-csrf-token")).toBe("csrf-1");
    },
  );

  it("relaya el logout: limpia cookies de sesion y expira la cookie CSRF", async () => {
    const upstream = new Response(null, { status: 204 });
    upstream.headers.append(
      "set-cookie",
      "goflex_access=; expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Path=/api/v1; Secure; HttpOnly; SameSite=strict",
    );
    upstream.headers.append(
      "set-cookie",
      "goflex_refresh=; expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Path=/api/v1; Secure; HttpOnly; SameSite=strict",
    );
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(upstream);
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("auth/logout", {
      method: "POST",
      cookies: {
        goflex_access: "access-1",
        goflex_refresh: "refresh-1",
        goflex_csrf: "csrf-1",
      },
      headers: { "X-CSRF-Token": "csrf-header" },
    });
    const response = await POST(request, context(["auth", "logout"]));

    expect(response.status).toBe(204);
    const sentHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
    expect(sentHeaders.get("x-csrf-token")).toBe("csrf-header");
    expect(sentHeaders.get("cookie")).toBe(
      "goflex_access=access-1; goflex_refresh=refresh-1",
    );
    const cookies = response.headers.getSetCookie();
    expect(cookies).toHaveLength(3);
    expect(cookies.some((cookie) => cookie.includes("/api/v1"))).toBe(false);
    expect(
      cookies.some(
        (cookie) =>
          cookie.startsWith("goflex_access=;") &&
          cookie.includes("Path=/") &&
          cookie.includes("Max-Age=0"),
      ),
    ).toBe(true);
    expect(
      cookies.some(
        (cookie) =>
          cookie.startsWith("goflex_refresh=;") &&
          cookie.includes("Path=/") &&
          cookie.includes("Max-Age=0"),
      ),
    ).toBe(true);
    expect(
      cookies.some((cookie) => cookie.startsWith("goflex_csrf=;")),
    ).toBe(true);
  });

  it("ante logout 401 expira tambien las cookies httpOnly de sesion", async () => {
    const upstream = upstreamJson(
      { title: "No autenticado", status: 401, code: "unauthorized" },
      401,
    );
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(upstream);
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("auth/logout", {
      method: "POST",
      cookies: {
        goflex_access: "access-1",
        goflex_refresh: "refresh-1",
        goflex_csrf: "csrf-1",
      },
    });
    const response = await POST(request, context(["auth", "logout"]));

    expect(response.status).toBe(401);
    const cookies = response.headers.getSetCookie();
    expect(cookies).toHaveLength(3);
    for (const name of ["goflex_access", "goflex_refresh", "goflex_csrf"]) {
      const cookie = cookies.find((item) => item.startsWith(`${name}=;`));
      expect(cookie).toBeDefined();
      expect(cookie).toContain("Max-Age=0");
      expect(cookie).toContain("Path=/");
      expect(cookie).toContain("HttpOnly");
    }
  });

  it("rechaza tokens o credenciales en la URL sin llamar al backend", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", fetchMock);

    for (const query of ["?token=abc", "?username=admin", "?csrf=xyz"]) {
      const request = makeRequest(`packages${query}`);
      const response = await GET(request, context(["packages"]));

      expect(response.status).toBe(400);
      expect(response.headers.get("content-type")).toBe(
        "application/problem+json",
      );
      const body = await response.json();
      expect(body.code).toBe("credentials_in_url");
      expect(body.detail).toBe(
        "No se aceptan tokens ni credenciales en la URL.",
      );
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rechaza rutas y metodos fuera de la lista blanca", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("auth/android/login", { method: "POST" });
    const response = await POST(request, context(["auth", "android", "login"]));

    expect(response.status).toBe(404);
    const body = await response.json();
    expect(body.code).toBe("proxy_route_not_allowed");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("responde 500 explicito cuando falta GOFLEX_API_URL", async () => {
    vi.stubEnv("GOFLEX_API_URL", "");
    const fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", fetchMock);

    const request = makeRequest("packages");
    const response = await GET(request, context(["packages"]));

    expect(response.status).toBe(500);
    const body = await response.json();
    expect(body.code).toBe("backend_not_configured");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("responde 502 si el backend no responde", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockRejectedValue(new Error("offline")),
    );

    const request = makeRequest("packages");
    const response = await GET(request, context(["packages"]));

    expect(response.status).toBe(502);
    const body = await response.json();
    expect(body.code).toBe("backend_unreachable");
  });

  it("reenvia cookies de sesion, CSRF y usa el token de desarrollo solo fuera de auth", async () => {
    vi.stubEnv("GOFLEX_DEV_TOKEN", "dev-secret");
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockImplementation(async () => upstreamJson({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    const withSession = makeRequest("packages", {
      cookies: {
        goflex_access: "access-1",
        goflex_refresh: "refresh-1",
        goflex_csrf: "csrf-1",
        otra: "x",
      },
    });
    await GET(withSession, context(["packages"]));
    const firstHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
    expect(firstHeaders.get("cookie")).toBe(
      "goflex_access=access-1; goflex_refresh=refresh-1",
    );
    expect(firstHeaders.get("x-csrf-token")).toBe("csrf-1");
    expect(firstHeaders.get("authorization")).toBeNull();

    const withoutSession = makeRequest("packages");
    await GET(withoutSession, context(["packages"]));
    const secondHeaders = fetchMock.mock.calls[1]?.[1]?.headers as Headers;
    expect(secondHeaders.get("authorization")).toBe("Bearer dev-secret");
    expect(secondHeaders.get("cookie")).toBeNull();
    expect(secondHeaders.get("x-csrf-token")).toBeNull();

    const authWithoutSession = makeRequest("auth/web/login", {
      method: "POST",
      contentType: "application/json",
      body: JSON.stringify({ username: "admin", password: "Clave#1234" }),
    });
    await POST(authWithoutSession, context(["auth", "web", "login"]));
    const thirdHeaders = fetchMock.mock.calls[2]?.[1]?.headers as Headers;
    expect(thirdHeaders.get("authorization")).toBeNull();

    vi.stubEnv("GOFLEX_DEV_TOKEN", "");
    const noDevToken = makeRequest("packages");
    await GET(noDevToken, context(["packages"]));
    const fourthHeaders = fetchMock.mock.calls[3]?.[1]?.headers as Headers;
    expect(fourthHeaders.get("authorization")).toBeNull();
  });

  it("relaya Retry-After, X-Correlation-Id y Location del backend", async () => {
    const upstream = new Response(
      JSON.stringify({
        title: "Demasiados intentos",
        status: 429,
        code: "rate_limited",
      }),
      {
        status: 429,
        headers: {
          "content-type": "application/problem+json",
          "retry-after": "60",
          "x-correlation-id": "corr-429",
          location: "/api/v1/packages",
        },
      },
    );
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(upstream));

    const request = makeRequest("packages");
    const response = await GET(request, context(["packages"]));

    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("60");
    expect(response.headers.get("x-correlation-id")).toBe("corr-429");
    expect(response.headers.get("location")).toBe("/api/v1/packages");
    expect(response.headers.get("content-type")).toBe(
      "application/problem+json",
    );
    expect((await response.json()).code).toBe("rate_limited");
  });

  it("no fija CSRF si la respuesta de login no cumple el contrato JSON", async () => {
    const upstream = new Response("respuesta no json", {
      status: 200,
      headers: { "content-type": "text/plain" },
    });
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(upstream));

    const request = makeRequest("auth/web/login", {
      method: "POST",
      contentType: "application/json",
      body: JSON.stringify({ username: "admin", password: "Clave#1234" }),
    });
    const response = await POST(request, context(["auth", "web", "login"]));

    expect(response.status).toBe(200);
    expect(await response.text()).toBe("respuesta no json");
    expect(
      response.headers
        .getSetCookie()
        .some((cookie) => cookie.startsWith("goflex_csrf=")),
    ).toBe(false);
  });

  it("relaya el rechazo 403 de permiso u origen sin modificarlo", async () => {
    const problem = {
      title: "Acceso denegado",
      status: 403,
      code: "forbidden",
      detail: "El origen de la solicitud no está permitido.",
    };
    const upstream = upstreamJson(problem, 403, [], {
      "content-type": "application/problem+json",
      "x-correlation-id": "corr-403",
    });
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(upstream));

    const request = makeRequest(`packages/${PACKAGE_ID}`, {
      cookies: { goflex_access: "access-1" },
    });
    const response = await GET(request, context(["packages", PACKAGE_ID]));

    expect(response.status).toBe(403);
    expect(response.headers.get("content-type")).toBe(
      "application/problem+json",
    );
    expect(response.headers.get("x-correlation-id")).toBe("corr-403");
    expect(await response.json()).toEqual(problem);
  });
});
