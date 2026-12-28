import { describe, expect, it } from "vitest";

import {
  loginRequestSchema,
  packageDetailSchema,
  receptionResponseSchema,
  userRoleSchema,
  webSessionResponseSchema,
} from "@/lib/api/schemas";

const USER = {
  id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
  display_name: "Operador Deposito 01",
};

const CLIENT = {
  id: "9b8c7d6e-5f40-4a3b-9c2d-1e0f9a8b7c6d",
  name: "Mercado Libre",
  external_id: "ML-SENDER-99887",
  client_kind: "regular",
  created_at: "2026-10-20T09:00:00.000Z",
};

const PACKAGE = {
  id: "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607",
  tracking_code: "4212345678",
  ml_id: "4212345678",
  status: "received",
  client_id: CLIENT.id,
  is_external: false,
  created_at: "2026-10-31T13:04:11.482Z",
};

const RECEPTION = {
  id: "7d1f3c9a-1b2c-4f5e-8a9b-0c1d2e3f4a5b",
  source: "qr",
  occurred_at: "2026-10-31T13:04:11.480Z",
  created_at: "2026-10-31T13:04:11.482Z",
  duplicate_confirmed: false,
  previous_reception_id: null,
  registered_by: USER,
};

const RECEPTION_RESPONSE = {
  ...RECEPTION,
  package: PACKAGE,
  client: CLIENT,
  is_external: false,
};

describe("receptionResponseSchema", () => {
  it("acepta la respuesta del contrato", () => {
    const parsed = receptionResponseSchema.safeParse(RECEPTION_RESPONSE);
    expect(parsed.success).toBe(true);
  });

  it("acepta un paquete externo sin cliente", () => {
    const parsed = receptionResponseSchema.safeParse({
      ...RECEPTION_RESPONSE,
      package: { ...PACKAGE, client_id: null, is_external: true },
      client: null,
      is_external: true,
    });
    expect(parsed.success).toBe(true);
  });

  it("rechaza un estado de paquete fuera del contrato", () => {
    const parsed = receptionResponseSchema.safeParse({
      ...RECEPTION_RESPONSE,
      package: { ...PACKAGE, status: "delivered" },
    });
    expect(parsed.success).toBe(false);
  });

  it("rechaza un tipo de cliente desconocido", () => {
    const parsed = receptionResponseSchema.safeParse({
      ...RECEPTION_RESPONSE,
      client: { ...CLIENT, client_kind: "premium" },
    });
    expect(parsed.success).toBe(false);
  });
});

describe("loginRequestSchema", () => {
  it("normaliza el username y exige usuario y contrasena", () => {
    const valid = loginRequestSchema.safeParse({
      username: "  admin  ",
      password: "Clave#1234",
    });
    expect(valid.success).toBe(true);
    if (valid.success) {
      expect(valid.data.username).toBe("admin");
      expect(valid.data.password).toBe("Clave#1234");
    }

    expect(
      loginRequestSchema.safeParse({ username: "   ", password: "" }).success,
    ).toBe(false);
  });

  it("rechaza valores fuera de los limites", () => {
    expect(
      loginRequestSchema.safeParse({
        username: "u".repeat(65),
        password: "Clave#1234",
      }).success,
    ).toBe(false);
    expect(
      loginRequestSchema.safeParse({
        username: "admin",
        password: "p".repeat(129),
      }).success,
    ).toBe(false);
  });
});

describe("webSessionResponseSchema", () => {
  const SESSION = {
    user: {
      id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
      username: "admin",
      display_name: "Admin General",
      role: "admin",
      must_change_password: false,
    },
    access_token_expires_at: "2026-12-27T12:15:00.000Z",
    absolute_expires_at: "2027-01-03T12:00:00.000Z",
    csrf_token: "csrf-opaco",
  };

  it("acepta los cuatro roles del contrato", () => {
    for (const role of ["operador", "supervisor", "repartidor", "admin"]) {
      expect(userRoleSchema.safeParse(role).success).toBe(true);
    }
  });

  it("acepta una sesion web valida", () => {
    const parsed = webSessionResponseSchema.safeParse(SESSION);
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.user.must_change_password).toBe(false);
    }
  });

  it("rechaza roles desconocidos y sesiones sin CSRF", () => {
    expect(
      webSessionResponseSchema.safeParse({
        ...SESSION,
        user: { ...SESSION.user, role: "auditor" },
      }).success,
    ).toBe(false);
    expect(
      webSessionResponseSchema.safeParse({ ...SESSION, csrf_token: "" }).success,
    ).toBe(false);
    expect(
      webSessionResponseSchema.safeParse({
        ...SESSION,
        user: { ...SESSION.user, must_change_password: "no" },
      }).success,
    ).toBe(false);
  });
});

describe("packageDetailSchema", () => {
  it("acepta el detalle con historial de ingresos", () => {
    const parsed = packageDetailSchema.safeParse({
      ...PACKAGE,
      recipient_name: "Maria Lopez",
      address: "Av. Rivadavia 1234, CABA",
      phone: "+5491122334455",
      weight_grams: 2500,
      length_cm: 40.5,
      width_cm: 30,
      height_cm: 15,
      description: null,
      client: CLIENT,
      receptions: [RECEPTION],
    });
    expect(parsed.success).toBe(true);
  });

  it("exige el historial de ingresos", () => {
    const parsed = packageDetailSchema.safeParse({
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
    });
    expect(parsed.success).toBe(false);
  });
});
