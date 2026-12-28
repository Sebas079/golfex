import { describe, expect, it } from "vitest";

import { isAllowedRequest, normalizePath } from "@/lib/api/allowlist";

const PACKAGE_ID = "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607";

describe("normalizePath", () => {
  it("agrega la barra inicial", () => {
    expect(normalizePath("clients")).toBe("/clients");
  });

  it("quita barras finales", () => {
    expect(normalizePath("/clients///")).toBe("/clients");
  });

  it("conserva la raiz", () => {
    expect(normalizePath("/")).toBe("/");
  });
});

describe("isAllowedRequest", () => {
  it("permite el escaneo y la carga manual", () => {
    expect(isAllowedRequest("POST", "/receptions/scan")).toBe(true);
    expect(isAllowedRequest("POST", "/receptions/manual")).toBe(true);
  });

  it("permite las rutas de acceso y sesion web", () => {
    expect(isAllowedRequest("POST", "/auth/web/login")).toBe(true);
    expect(isAllowedRequest("POST", "/auth/web/refresh")).toBe(true);
    expect(isAllowedRequest("POST", "/auth/logout")).toBe(true);
    expect(isAllowedRequest("GET", "/auth/web/login")).toBe(false);
    expect(isAllowedRequest("POST", "/auth/android/login")).toBe(false);
  });

  it("permite contraseña propia y gestión de usuarios (T-018/T-019)", () => {
    expect(isAllowedRequest("PUT", "/auth/password")).toBe(true);
    expect(isAllowedRequest("GET", "/users")).toBe(true);
    expect(isAllowedRequest("POST", "/users")).toBe(true);
    expect(isAllowedRequest("PATCH", `/users/${PACKAGE_ID}`)).toBe(true);
    expect(isAllowedRequest("POST", `/users/${PACKAGE_ID}/activate`)).toBe(true);
    expect(isAllowedRequest("POST", `/users/${PACKAGE_ID}/deactivate`)).toBe(true);
    expect(isAllowedRequest("POST", `/users/${PACKAGE_ID}/unlock`)).toBe(true);
    expect(isAllowedRequest("POST", `/users/${PACKAGE_ID}/reset-password`)).toBe(true);
    expect(isAllowedRequest("DELETE", `/users/${PACKAGE_ID}`)).toBe(false);
    expect(isAllowedRequest("PATCH", "/users/no-es-uuid")).toBe(false);
  });

  it("permite consultar clientes y paquetes", () => {
    expect(isAllowedRequest("GET", "/clients")).toBe(true);
    expect(isAllowedRequest("GET", "/packages")).toBe(true);
  });

  it("permite el detalle y la asociacion de un paquete", () => {
    expect(isAllowedRequest("GET", `/packages/${PACKAGE_ID}`)).toBe(true);
    expect(
      isAllowedRequest("POST", `/packages/${PACKAGE_ID}/associate-client`),
    ).toBe(true);
  });

  it("rechaza rutas fuera del contrato", () => {
    expect(isAllowedRequest("GET", "/admin")).toBe(false);
    expect(isAllowedRequest("GET", "/receptions/scan")).toBe(false);
  });

  it("rechaza metodos no previstos", () => {
    expect(isAllowedRequest("DELETE", `/packages/${PACKAGE_ID}`)).toBe(false);
    expect(isAllowedRequest("PUT", "/clients")).toBe(false);
  });

  it("rechaza identificadores que no son UUID", () => {
    expect(isAllowedRequest("GET", "/packages/123")).toBe(false);
  });

  it("rechaza travesia de directorios y rutas codificadas", () => {
    expect(isAllowedRequest("GET", "/packages/../../admin")).toBe(false);
    expect(isAllowedRequest("GET", "/packages/%2e%2e/admin")).toBe(false);
    expect(isAllowedRequest("GET", "/packages//admin")).toBe(false);
  });
});
