import { afterEach, describe, expect, it, vi } from "vitest";

import {
  getBackendBaseUrl,
  getDevToken,
  resolveBackendUrl,
} from "@/lib/env";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("getBackendBaseUrl", () => {
  it("quita la barra final", () => {
    vi.stubEnv("GOFLEX_API_URL", "http://127.0.0.1:8000/api/v1/");
    expect(getBackendBaseUrl()).toBe("http://127.0.0.1:8000/api/v1");
  });

  it("devuelve null si falta la variable", () => {
    vi.stubEnv("GOFLEX_API_URL", "");
    expect(getBackendBaseUrl()).toBeNull();
  });

  it("rechaza esquemas que no sean http o https", () => {
    vi.stubEnv("GOFLEX_API_URL", "ftp://example.com/api");
    expect(getBackendBaseUrl()).toBeNull();
  });
});

describe("resolveBackendUrl", () => {
  it("compone ruta y query string", () => {
    vi.stubEnv("GOFLEX_API_URL", "http://127.0.0.1:8000/api/v1");
    expect(resolveBackendUrl("/packages", "?page=1")).toBe(
      "http://127.0.0.1:8000/api/v1/packages?page=1",
    );
  });

  it("agrega la barra inicial si falta", () => {
    vi.stubEnv("GOFLEX_API_URL", "http://127.0.0.1:8000/api/v1");
    expect(resolveBackendUrl("clients")).toBe(
      "http://127.0.0.1:8000/api/v1/clients",
    );
  });

  it("devuelve null sin configuracion", () => {
    vi.stubEnv("GOFLEX_API_URL", "");
    expect(resolveBackendUrl("/clients")).toBeNull();
  });
});

describe("getDevToken", () => {
  it("devuelve el token fuera de produccion", () => {
    vi.stubEnv("NODE_ENV", "test");
    vi.stubEnv("GOFLEX_DEV_TOKEN", "  token-de-prueba  ");
    expect(getDevToken()).toBe("token-de-prueba");
  });

  it("nunca devuelve el token en produccion", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("GOFLEX_DEV_TOKEN", "token-de-prueba");
    expect(getDevToken()).toBeNull();
  });

  it("devuelve null si el token esta vacio", () => {
    vi.stubEnv("NODE_ENV", "test");
    vi.stubEnv("GOFLEX_DEV_TOKEN", "   ");
    expect(getDevToken()).toBeNull();
  });
});
