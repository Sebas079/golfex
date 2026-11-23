import { describe, expect, it } from "vitest";

import { clientKindLabel, formatDateTime } from "@/lib/format";

describe("formatDateTime", () => {
  it("devuelve un guion si falta el valor", () => {
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime(undefined)).toBe("—");
    expect(formatDateTime("")).toBe("—");
  });

  it("devuelve un guion si la fecha es invalida", () => {
    expect(formatDateTime("no-es-una-fecha")).toBe("—");
  });

  it("formatea una fecha ISO valida", () => {
    const formatted = formatDateTime("2026-10-31T13:04:11.480Z");
    expect(formatted).not.toBe("—");
    expect(formatted.length).toBeGreaterThan(0);
  });
});

describe("clientKindLabel", () => {
  it("traduce los tres tipos de cliente", () => {
    expect(clientKindLabel("regular")).toBe("Cliente regular");
    expect(clientKindLabel("external")).toBe("Cliente externo");
    expect(clientKindLabel("generic")).toBe("Cliente generico");
  });
});
