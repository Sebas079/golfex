import { loginRequestSchema, type LoginRequest } from "@/lib/api/schemas";

export interface LoginFieldErrors {
  readonly username?: string;
  readonly password?: string;
}

export type LoginValidation =
  | { readonly ok: true; readonly data: LoginRequest }
  | { readonly ok: false; readonly errors: LoginFieldErrors };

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
