import { loginRequestSchema, type LoginRequest } from "@/lib/api/schemas";

export interface LoginFieldErrors {
  readonly username?: string;
  readonly password?: string;
}

export type LoginValidation =
  | { readonly ok: true; readonly data: LoginRequest }
  | { readonly ok: false; readonly errors: LoginFieldErrors };

/**
 * Política de contraseñas del backend (RF-017/RF-018): 12–128 caracteres con
 * minúscula, mayúscula, dígito y carácter especial. La validación del servidor
 * es autoritativa; esta replica solo anticipa el error en el formulario.
 */
export const PASSWORD_POLICY_MESSAGE =
  "La contraseña debe tener entre 12 y 128 caracteres y contener minúscula, mayúscula, dígito y carácter especial.";

export function passwordPolicyError(password: string): string | null {
  if (password.length < 12 || password.length > 128) {
    return PASSWORD_POLICY_MESSAGE;
  }
  if (!/[a-z]/.test(password)) return PASSWORD_POLICY_MESSAGE;
  if (!/[A-Z]/.test(password)) return PASSWORD_POLICY_MESSAGE;
  if (!/[0-9]/.test(password)) return PASSWORD_POLICY_MESSAGE;
  if (!/[^A-Za-z0-9\s]/.test(password)) return PASSWORD_POLICY_MESSAGE;
  return null;
}

export interface ChangePasswordFieldErrors {
  readonly currentPassword?: string;
  readonly newPassword?: string;
  readonly confirmPassword?: string;
}

export type ChangePasswordValidation =
  | { readonly ok: true }
  | { readonly ok: false; readonly errors: ChangePasswordFieldErrors };

/** Valida el formulario de cambio de contraseña propia (T-018). */
export function validateChangePasswordInput(
  currentPassword: string,
  newPassword: string,
  confirmPassword: string,
): ChangePasswordValidation {
  const errors: {
    currentPassword?: string;
    newPassword?: string;
    confirmPassword?: string;
  } = {};
  if (!currentPassword) {
    errors.currentPassword = "Ingresá tu contraseña actual.";
  }
  const policyError = passwordPolicyError(newPassword);
  if (policyError) {
    errors.newPassword = policyError;
  } else if (newPassword === currentPassword) {
    errors.newPassword = "La nueva contraseña debe ser distinta de la actual.";
  }
  if (!confirmPassword) {
    errors.confirmPassword = "Confirmá la nueva contraseña.";
  } else if (confirmPassword !== newPassword) {
    errors.confirmPassword = "Las contraseñas no coinciden.";
  }
  return Object.keys(errors).length === 0
    ? { ok: true }
    : { ok: false, errors };
}

/** Valida el alta de usuario del panel admin (T-019; el servidor revalida). */
export function validateCreateUserInput(
  username: string,
  displayName: string,
  initialPassword: string,
): { readonly username?: string; readonly displayName?: string; readonly password?: string } {
  const errors: { username?: string; displayName?: string; password?: string } = {};
  const trimmedUsername = username.trim();
  if (!trimmedUsername) {
    errors.username = "Ingresá el usuario.";
  } else if (trimmedUsername.length > 64) {
    errors.username = "El usuario no puede superar los 64 caracteres.";
  }
  if (!displayName.trim()) {
    errors.displayName = "Ingresá el nombre visible.";
  } else if (displayName.trim().length > 200) {
    errors.displayName = "El nombre visible no puede superar los 200 caracteres.";
  }
  const policyError = passwordPolicyError(initialPassword);
  if (policyError) {
    errors.password = policyError;
  }
  return errors;
}

/** Valida el formulario de login con el contrato Zod del OpenAPI (T-015). */
export function validateLoginInput(
  username: string,
  password: string,
): LoginValidation {
  const parsed = loginRequestSchema.safeParse({ username, password });
  if (parsed.success) {
    return { ok: true, data: parsed.data };
  }

  const errors: { username?: string; password?: string } = {};
  for (const issue of parsed.error.issues) {
    const field = issue.path[0];
    if (field === "username" && errors.username === undefined) {
      errors.username = issue.message;
    }
    if (field === "password" && errors.password === undefined) {
      errors.password = issue.message;
    }
  }
  return { ok: false, errors };
}
