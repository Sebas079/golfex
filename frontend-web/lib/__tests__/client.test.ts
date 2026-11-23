import { afterEach, describe, expect, it, vi } from "vitest";

import {
  associateExternalClient,
  associateExistingClient,
  createManualReception,
  fetchPackage,
  fetchPackages,
  scanReception,
  searchClients,
} from "@/lib/api/client";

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

afterEach(() => {
  vi.unstubAllGlobals();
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
