import { afterEach, describe, expect, it, vi } from "vitest";

import {
  associateExternalClient,
  associateExistingClient,
  createManualReception,
  fetchPackage,
  fetchPackages,
  loginWeb,
  logoutWeb,
  refreshWebSession,
  scanReception,
  searchClients,
} from "@/lib/api/client";
import {
  getCsrfToken,
  setCsrfToken,
  subscribeSessionExpired,
} from "@/lib/api/session";

const USER = {
  id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
  display_name: "Operador Deposito 01",
};

const PACKAGE = {
  id: "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607",
  tracking_code: "4212345678",
  ml_id: "4212345678",
  status: "received",
  client_id: null,
  is_external: true,
  created_at: "2026-10-31T13:04:11.482Z",
};

const RECEPTION_RESPONSE = {
  id: "7d1f3c9a-1b2c-4f5e-8a9b-0c1d2e3f4a5b",
  package: PACKAGE,
  client: null,
  is_external: true,
  source: "qr",
  occurred_at: "2026-10-31T13:04:11.480Z",
  created_at: "2026-10-31T13:04:11.482Z",
  duplicate_confirmed: false,
  previous_reception_id: null,
  registered_by: USER,
};

const PACKAGE_DETAIL = {
  ...PACKAGE,
  recipient_name: null,
  address: null,
  phone: null,
  weight_grams: null,
  length_cm: null,
  width_cm: null,
  height_cm: null,
  description: null,
  client: null,
  receptions: [RECEPTION_RESPONSE],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const WEB_SESSION = {
  user: {
    id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
    username: "admin",
    display_name: "Admin General",
    role: "admin",
    must_change_password: false,
  },
  access_token_expires_at: "2026-12-27T12:15:00.000Z",
  absolute_expires_at: "2027-01-03T12:00:00.000Z",
  csrf_token: "csrf-123",
};

const MANUAL_BODY = {
  tracking_code: "GF-2026-000123",
  client_name: "Distribuidora Sur",
  recipient_name: "Maria Lopez",
  address: "Av. Rivadavia 1234",
  phone: "+5491122334455",
};

function problemResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/problem+json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  setCsrfToken(null);
});

describe("request", () => {
  it("devuelve los datos validados del contrato", async () => {
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(
      jsonResponse(RECEPTION_RESPONSE),
    ));

    const result = await scanReception({ id: "4212345678" });

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.status).toBe(200);
      expect(result.data.package.tracking_code).toBe("4212345678");
    }
  });

  it("traduce un 409 al problema RFC 7807", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(
        jsonResponse(
          {
            title: "El paquete ya fue ingresado",
            status: 409,
            code: "duplicate_package",
            correlation_id: "b1e4c7d2",
            requires_confirmation: true,
          },
          409,
        ),
      ),
    );

    const result = await scanReception({ id: "4212345678" });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(409);
      expect(result.problem?.code).toBe("duplicate_package");
    }
  });

  it("informa status 0 cuando la red falla", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockRejectedValue(new Error("offline")),
    );

    const result = await fetchPackage(PACKAGE.id);

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(0);
      expect(result.problem).toBeNull();
    }
  });

  it("rechaza una respuesta que no cumple el contrato", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(
        jsonResponse({ items: [], page: 1 }),
      ),
    );

    const result = await searchClients();

    expect(result.ok).toBe(false);
  });

  it("construye la query string y usa el BFF", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(
        jsonResponse({ items: [], page: 2, page_size: 20, total: 0 }),
      );
    vi.stubGlobal("fetch", mock);

    await searchClients({ search: "distribuidora sur", page: 2 });

    const [url] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe(
      "/api/goflex/clients?search=distribuidora+sur&page=2",
    );
  });

  it("envia el cuerpo como JSON en las altas", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(RECEPTION_RESPONSE, 201));
    vi.stubGlobal("fetch", mock);

    await createManualReception({
      tracking_code: "GF-2026-000123",
      client_name: "Distribuidora Sur",
      recipient_name: "Maria Lopez",
      address: "Av. Rivadavia 1234",
      phone: "+5491122334455",
    });

    const [, init] = mock.mock.calls[0] ?? [];
    expect(init?.method).toBe("POST");
    const body = typeof init?.body === "string" ? init.body : "";
    expect(JSON.parse(body)).toMatchObject({
      tracking_code: "GF-2026-000123",
    });
  });

  it("valida el detalle de un paquete", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(jsonResponse(PACKAGE_DETAIL)),
    );

    const result = await fetchPackage(PACKAGE.id);

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.data.receptions).toHaveLength(1);
    }
  });

  it("lista paquetes filtrando por codigo", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(
        jsonResponse({ items: [], page: 1, page_size: 20, total: 0 }),
      );
    vi.stubGlobal("fetch", mock);

    await fetchPackages({ tracking_code: "4212345678", page_size: 20 });

    const [url] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe(
      "/api/goflex/packages?tracking_code=4212345678&page_size=20",
    );
  });

  it("asocia un cliente existente por id", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(PACKAGE_DETAIL));
    vi.stubGlobal("fetch", mock);

    await associateExistingClient(PACKAGE.id, { client_id: "c-1" });

    const [url, init] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe(
      `/api/goflex/packages/${PACKAGE.id}/associate-client`,
    );
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ client_id: "c-1" });
  });

  it("asocia un cliente externo nuevo", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(PACKAGE_DETAIL));
    vi.stubGlobal("fetch", mock);

    await associateExternalClient(PACKAGE.id, {
      client_name: "Distribuidora Sur",
      client_external_id: "EXT-4471",
    });

    const [, init] = mock.mock.calls[0] ?? [];
    expect(JSON.parse(String(init?.body))).toEqual({
      client_name: "Distribuidora Sur",
      client_external_id: "EXT-4471",
    });
  });
});

describe("sesion web (T-015/T-016/T-017)", () => {
  it("inicia sesion por el BFF, valida el contrato y guarda el CSRF solo en memoria", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(WEB_SESSION));
    vi.stubGlobal("fetch", mock);
    localStorage.clear();
    sessionStorage.clear();
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");

    const result = await loginWeb({
      username: "admin",
      password: "Clave#1234",
    });

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.data.user.role).toBe("admin");
    }
    const [url, init] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe("/api/goflex/auth/web/login");
    expect(String(url)).not.toContain("Clave");
    expect(String(url)).not.toContain("csrf");
    expect(init?.method).toBe("POST");
    expect(init?.credentials).toBe("same-origin");
    expect(JSON.parse(String(init?.body))).toEqual({
      username: "admin",
      password: "Clave#1234",
    });
    const headers = new Headers(init?.headers);
    expect(headers.get("content-type")).toBe("application/json");
    expect(headers.get("X-CSRF-Token")).toBeNull();
    expect(getCsrfToken()).toBe("csrf-123");
    expect(setItemSpy).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
    setItemSpy.mockRestore();
  });

  it("rechaza credenciales invalidas sin refrescar ni conservar CSRF", async () => {
    const mock = vi.fn<typeof fetch>().mockResolvedValue(
      problemResponse(
        {
          title: "Credenciales inválidas",
          status: 401,
          code: "invalid_credentials",
          detail: "Usuario o contraseña incorrectos.",
        },
        401,
      ),
    );
    vi.stubGlobal("fetch", mock);

    const result = await loginWeb({
      username: "admin",
      password: "incorrecta",
    });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(401);
      expect(result.problem?.code).toBe("invalid_credentials");
    }
    expect(mock).toHaveBeenCalledTimes(1);
    expect(getCsrfToken()).toBeNull();
  });

  it("rechaza una sesion que no cumple el contrato sin guardar CSRF", async () => {
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse({ user: WEB_SESSION.user }));
    vi.stubGlobal("fetch", mock);

    const result = await loginWeb({ username: "admin", password: "Clave#1234" });

    expect(result.ok).toBe(false);
    expect(getCsrfToken()).toBeNull();
  });

  it("envia X-CSRF-Token en mutaciones y nunca en GET ni en la URL", async () => {
    setCsrfToken("csrf-123");
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(RECEPTION_RESPONSE, 201))
      .mockResolvedValueOnce(
        jsonResponse({ items: [], page: 1, page_size: 20, total: 0 }),
      );
    vi.stubGlobal("fetch", mock);

    await createManualReception(MANUAL_BODY);
    await fetchPackages();

    const [mutationUrl, mutationInit] = mock.mock.calls[0] ?? [];
    expect(mutationInit?.method).toBe("POST");
    expect(new Headers(mutationInit?.headers).get("X-CSRF-Token")).toBe(
      "csrf-123",
    );
    expect(String(mutationUrl)).not.toContain("csrf-123");

    const [getUrl, getInit] = mock.mock.calls[1] ?? [];
    expect(getInit?.method).toBe("GET");
    expect(new Headers(getInit?.headers).get("X-CSRF-Token")).toBeNull();
    expect(String(getUrl)).toBe("/api/goflex/packages");
  });

  it("no reintenta una mutacion rechazada por CSRF y conserva el token", async () => {
    setCsrfToken("csrf-123");
    const mock = vi.fn<typeof fetch>().mockResolvedValue(
      problemResponse(
        {
          title: "Token CSRF inválido",
          status: 403,
          code: "csrf_invalid",
          detail:
            "La operación requiere un token CSRF válido para la sesión actual.",
        },
        403,
      ),
    );
    vi.stubGlobal("fetch", mock);

    const result = await createManualReception(MANUAL_BODY);

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(403);
      expect(result.problem?.code).toBe("csrf_invalid");
    }
    expect(mock).toHaveBeenCalledTimes(1);
    expect(getCsrfToken()).toBe("csrf-123");
  });

  it("deduplica renovaciones concurrentes y actualiza el CSRF", async () => {
    let resolveFetch: ((response: Response) => void) | undefined;
    const rotated = { ...WEB_SESSION, csrf_token: "csrf-456" };
    const mock = vi
      .fn<typeof fetch>()
      .mockImplementationOnce(
        () =>
          new Promise<Response>((resolve) => {
            resolveFetch = resolve;
          }),
      )
      .mockResolvedValueOnce(jsonResponse(rotated));
    vi.stubGlobal("fetch", mock);
    setCsrfToken("csrf-111");

    const first = refreshWebSession();
    const second = refreshWebSession();
    expect(mock).toHaveBeenCalledTimes(1);
    const [url, init] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe("/api/goflex/auth/web/refresh");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("X-CSRF-Token")).toBe("csrf-111");

    resolveFetch?.(jsonResponse(rotated));
    const [firstResult, secondResult] = await Promise.all([first, second]);
    expect(firstResult.ok).toBe(true);
    expect(secondResult.ok).toBe(true);
    expect(getCsrfToken()).toBe("csrf-456");

    const third = await refreshWebSession();
    expect(third.ok).toBe(true);
    expect(mock).toHaveBeenCalledTimes(2);
  });

  it("limpia el CSRF cuando la renovacion es rechazada", async () => {
    setCsrfToken("csrf-old");
    const mock = vi.fn<typeof fetch>().mockResolvedValue(
      problemResponse(
        {
          title: "Sesión no renovable",
          status: 401,
          code: "refresh_token_invalid",
        },
        401,
      ),
    );
    vi.stubGlobal("fetch", mock);

    const result = await refreshWebSession();

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(401);
      expect(result.problem?.code).toBe("refresh_token_invalid");
    }
    expect(getCsrfToken()).toBeNull();
  });

  it("renueva ante un 401 y reintenta la mutacion con el nuevo CSRF", async () => {
    setCsrfToken("csrf-old");
    const rotated = { ...WEB_SESSION, csrf_token: "csrf-new" };
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        problemResponse(
          {
            title: "No autenticado",
            status: 401,
            code: "unauthorized",
          },
          401,
        ),
      )
      .mockResolvedValueOnce(jsonResponse(rotated))
      .mockResolvedValueOnce(jsonResponse(RECEPTION_RESPONSE, 201));
    vi.stubGlobal("fetch", mock);

    const result = await createManualReception(MANUAL_BODY);

    expect(result.ok).toBe(true);
    expect(mock).toHaveBeenCalledTimes(3);
    expect(String(mock.mock.calls[1]?.[0])).toBe(
      "/api/goflex/auth/web/refresh",
    );
    const retriedHeaders = new Headers(mock.mock.calls[2]?.[1]?.headers);
    expect(retriedHeaders.get("X-CSRF-Token")).toBe("csrf-new");
    expect(getCsrfToken()).toBe("csrf-new");
  });

  it("notifica sesion vencida si la renovacion tambien es rechazada", async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeSessionExpired(listener);
    setCsrfToken("csrf-old");
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        problemResponse(
          { title: "No autenticado", status: 401, code: "unauthorized" },
          401,
        ),
      )
      .mockResolvedValueOnce(
        problemResponse(
          {
            title: "Sesión no renovable",
            status: 401,
            code: "refresh_token_invalid",
          },
          401,
        ),
      );
    vi.stubGlobal("fetch", mock);

    try {
      const result = await fetchPackages();

      expect(result.ok).toBe(false);
      if (!result.ok) {
        expect(result.status).toBe(401);
        expect(result.problem?.code).toBe("unauthorized");
      }
      expect(mock).toHaveBeenCalledTimes(2);
      expect(listener).toHaveBeenCalledTimes(1);
      expect(getCsrfToken()).toBeNull();
    } finally {
      unsubscribe();
    }
  });

  it("notifica sesion vencida si el reintento vuelve a responder 401", async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeSessionExpired(listener);
    setCsrfToken("csrf-old");
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        problemResponse(
          { title: "No autenticado", status: 401, code: "unauthorized" },
          401,
        ),
      )
      .mockResolvedValueOnce(jsonResponse(WEB_SESSION))
      .mockResolvedValueOnce(
        problemResponse(
          { title: "No autenticado", status: 401, code: "unauthorized" },
          401,
        ),
      );
    vi.stubGlobal("fetch", mock);

    try {
      const result = await fetchPackages();

      expect(result.ok).toBe(false);
      expect(mock).toHaveBeenCalledTimes(3);
      expect(listener).toHaveBeenCalledTimes(1);
      expect(getCsrfToken()).toBeNull();
    } finally {
      unsubscribe();
    }
  });

  it("no fuerza logout si la renovacion falla por red", async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeSessionExpired(listener);
    setCsrfToken("csrf-keep");
    let calls = 0;
    const mock = vi.fn<typeof fetch>().mockImplementation(async () => {
      calls += 1;
      if (calls === 1) {
        return problemResponse(
          { title: "No autenticado", status: 401, code: "unauthorized" },
          401,
        );
      }
      throw new Error("offline");
    });
    vi.stubGlobal("fetch", mock);

    try {
      const result = await fetchPackages();

      expect(result.ok).toBe(false);
      if (!result.ok) {
        expect(result.status).toBe(401);
        expect(result.problem?.code).toBe("unauthorized");
      }
      expect(listener).not.toHaveBeenCalled();
      expect(getCsrfToken()).toBe("csrf-keep");
    } finally {
      unsubscribe();
    }
  });

  it("cierra sesion con X-CSRF-Token y limpia el token en memoria", async () => {
    setCsrfToken("csrf-123");
    const mock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", mock);

    const result = await logoutWeb();

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.status).toBe(204);
    }
    const [url, init] = mock.mock.calls[0] ?? [];
    expect(String(url)).toBe("/api/goflex/auth/logout");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("X-CSRF-Token")).toBe("csrf-123");
    expect(getCsrfToken()).toBeNull();
  });

  it("ante logout 401 limpia el estado local igualmente", async () => {
    setCsrfToken("csrf-123");
    const mock = vi.fn<typeof fetch>().mockResolvedValue(
      problemResponse(
        { title: "No autenticado", status: 401, code: "unauthorized" },
        401,
      ),
    );
    vi.stubGlobal("fetch", mock);

    const result = await logoutWeb();

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(401);
    }
    expect(getCsrfToken()).toBeNull();
  });

  it("ante logout 403 por CSRF conserva el token y devuelve el problema", async () => {
    setCsrfToken("csrf-123");
    const mock = vi.fn<typeof fetch>().mockResolvedValue(
      problemResponse(
        { title: "Token CSRF inválido", status: 403, code: "csrf_invalid" },
        403,
      ),
    );
    vi.stubGlobal("fetch", mock);

    const result = await logoutWeb();

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(403);
      expect(result.problem?.code).toBe("csrf_invalid");
    }
    expect(getCsrfToken()).toBe("csrf-123");
  });

  it("informa status 0 si el logout no llega al servidor", async () => {
    setCsrfToken("csrf-123");
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockRejectedValue(new Error("offline")),
    );

    const result = await logoutWeb();

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.status).toBe(0);
      expect(result.problem).toBeNull();
    }
    expect(getCsrfToken()).toBe("csrf-123");
  });
});
