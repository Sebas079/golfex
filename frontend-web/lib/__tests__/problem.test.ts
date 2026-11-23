import { describe, expect, it } from "vitest";

import { parseProblem, problemMessage } from "@/lib/http/problem";

const PREVIOUS_RECEPTION = {
  id: "7d1f3c9a-1b2c-4f5e-8a9b-0c1d2e3f4a5b",
  source: "qr",
  occurred_at: "2026-10-31T13:04:11.480Z",
  created_at: "2026-10-31T13:04:11.482Z",
  duplicate_confirmed: false,
  previous_reception_id: null,
  registered_by: {
    id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
    display_name: "Operador Deposito 01",
  },
};

describe("parseProblem", () => {
  it("parsea un problema RFC 7807 con extensiones", () => {
    const problem = parseProblem({
      type: "https://goflex.local/problems/invalid-qr",
      title: "Codigo de paquete invalido",
      status: 422,
      detail: "El codigo escaneado no corresponde a un paquete valido.",
      instance: "/api/v1/receptions/scan",
      code: "invalid_qr",
      correlation_id: "5c6d7e8f-9a0b-4c1d-8e2f-3a4b5c6d7e8f",
      errors: [{ field: "id", message: "Field required" }],
    });

    expect(problem?.code).toBe("invalid_qr");
    expect(problem?.errors?.[0]?.field).toBe("id");
  });

  it("parsea el conflicto de duplicado con el ingreso previo", () => {
    const problem = parseProblem({
      title: "El paquete ya fue ingresado",
      status: 409,
      code: "duplicate_package",
      correlation_id: "b1e4c7d2",
      requires_confirmation: true,
      previous_reception: PREVIOUS_RECEPTION,
    });

    expect(problem?.requires_confirmation).toBe(true);
    expect(problem?.previous_reception?.id).toBe(PREVIOUS_RECEPTION.id);
  });

  it("devuelve null si el cuerpo no es un objeto", () => {
    expect(parseProblem("no es un problema")).toBeNull();
    expect(parseProblem(null)).toBeNull();
  });

  it("devuelve null si una extension tiene un tipo invalido", () => {
    expect(parseProblem({ errors: "no-es-array" })).toBeNull();
    expect(parseProblem({ previous_reception: { id: 42 } })).toBeNull();
  });
});

describe("problemMessage", () => {
  it("prioriza detail sobre title", () => {
    expect(
      problemMessage({ detail: "Detalle concreto", title: "Titulo" }),
    ).toBe("Detalle concreto");
  });

  it("usa title cuando no hay detail", () => {
    expect(problemMessage({ title: "Solo titulo" })).toBe("Solo titulo");
  });

  it("usa el fallback cuando no hay mensaje", () => {
    expect(problemMessage(null)).toBe("Ocurrio un error inesperado.");
    expect(problemMessage({}, "Fallo personalizado")).toBe(
      "Fallo personalizado",
    );
  });

  it("ignora texto en blanco", () => {
    expect(problemMessage({ detail: "   ", title: "Titulo" })).toBe("Titulo");
  });
});
