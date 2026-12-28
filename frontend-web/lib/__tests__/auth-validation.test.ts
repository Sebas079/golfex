import { describe, expect, it } from "vitest";

import { validateLoginInput } from "@/lib/auth/validation";

describe("validateLoginInput", () => {
  it("normaliza el usuario y conserva la contrasena", () => {
    const result = validateLoginInput("  admin  ", "Clave Segura#1");
    expect(result).toEqual({
      ok: true,
      data: { username: "admin", password: "Clave Segura#1" },
    });
  });

  it("exige usuario y contrasena", () => {
    const result = validateLoginInput("   ", "");
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors.username).toBe("Ingresá tu usuario.");
      expect(result.errors.password).toBe("Ingresá tu contraseña.");
    }
  });

  it("informa solo el campo faltante", () => {
    const withoutPassword = validateLoginInput("admin", "");
    expect(withoutPassword.ok).toBe(false);
    if (!withoutPassword.ok) {
      expect(withoutPassword.errors.username).toBeUndefined();
      expect(withoutPassword.errors.password).toBe("Ingresá tu contraseña.");
    }

    const withoutUsername = validateLoginInput("", "Clave#1234");
    expect(withoutUsername.ok).toBe(false);
    if (!withoutUsername.ok) {
      expect(withoutUsername.errors.username).toBe("Ingresá tu usuario.");
      expect(withoutUsername.errors.password).toBeUndefined();
    }
  });

  it("rechaza valores que superan los limites del contrato", () => {
    const result = validateLoginInput("u".repeat(65), "p".repeat(129));
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors.username).toBe(
        "El usuario no puede superar los 64 caracteres.",
      );
      expect(result.errors.password).toBe(
        "La contraseña no puede superar los 128 caracteres.",
      );
    }
  });
});
