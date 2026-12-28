import { describe, expect, it } from "vitest";

import {
  PASSWORD_POLICY_MESSAGE,
  passwordPolicyError,
  validateChangePasswordInput,
  validateCreateUserInput,
  validateLoginInput,
} from "@/lib/auth/validation";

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

describe("passwordPolicyError (T-018/T-019)", () => {
  it("acepta una contraseña que cumple la política", () => {
    expect(passwordPolicyError("Clave Segura#1")).toBeNull();
  });

  it("rechaza corta, sin mayúscula, sin dígito o sin especial", () => {
    expect(passwordPolicyError("Ab1#xyz")).toBe(PASSWORD_POLICY_MESSAGE);
    expect(passwordPolicyError("clave segura#1")).toBe(PASSWORD_POLICY_MESSAGE);
    expect(passwordPolicyError("CLAVE SEGURA#1")).toBe(PASSWORD_POLICY_MESSAGE);
    expect(passwordPolicyError("ClaveSegura#")).toBe(PASSWORD_POLICY_MESSAGE);
    expect(passwordPolicyError("ClaveSegura1")).toBe(PASSWORD_POLICY_MESSAGE);
  });
});

describe("validateChangePasswordInput", () => {
  it("exige actual, política y confirmación coincidente", () => {
    const result = validateChangePasswordInput("", "débil", "otra");
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors.currentPassword).toBeTruthy();
      expect(result.errors.newPassword).toBe(PASSWORD_POLICY_MESSAGE);
      expect(result.errors.confirmPassword).toBe("Las contraseñas no coinciden.");
    }
  });

  it("rechaza repetir la contraseña actual", () => {
    const result = validateChangePasswordInput(
      "Clave Segura#1",
      "Clave Segura#1",
      "Clave Segura#1",
    );
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors.newPassword).toBe(
        "La nueva contraseña debe ser distinta de la actual.",
      );
    }
  });

  it("acepta un cambio válido", () => {
    expect(
      validateChangePasswordInput("Clave Segura#1", "Nueva Clave#22", "Nueva Clave#22"),
    ).toEqual({ ok: true });
  });
});

describe("validateCreateUserInput", () => {
  it("valida usuario, nombre visible y política inicial", () => {
    const errors = validateCreateUserInput("", "", "débil");
    expect(errors.username).toBeTruthy();
    expect(errors.displayName).toBeTruthy();
    expect(errors.password).toBe(PASSWORD_POLICY_MESSAGE);
    expect(validateCreateUserInput("op1", "Operador Uno", "Clave Segura#1")).toEqual({});
  });
});

describe("validateLoginInput (existente)", () => {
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
});
