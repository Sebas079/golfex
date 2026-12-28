import { z } from "zod";

/**
 * Esquemas de respuesta derivados de `docs/architecture/openapi.yaml`.
 * Validar en el borde evita que un cambio del backend rompa la UI en
 * silencio: si el contrato no coincide, se trata como error de API.
 */

export const userSummarySchema = z.object({
  id: z.string(),
  display_name: z.string(),
});

export const clientKindSchema = z.enum(["regular", "external", "generic"]);
export const receptionSourceSchema = z.enum(["qr", "manual"]);

export const clientReadSchema = z.object({
  id: z.string(),
  name: z.string(),
  external_id: z.string().nullable(),
  client_kind: clientKindSchema,
  created_at: z.string(),
});

export const packageSummarySchema = z.object({
  id: z.string(),
  tracking_code: z.string(),
  ml_id: z.string().nullable(),
  status: z.literal("received"),
  client_id: z.string().nullable(),
  is_external: z.boolean(),
  created_at: z.string(),
});

export const receptionReadSchema = z.object({
  id: z.string(),
  source: receptionSourceSchema,
  occurred_at: z.string(),
  created_at: z.string(),
  duplicate_confirmed: z.boolean(),
  previous_reception_id: z.string().nullable(),
  registered_by: userSummarySchema,
});

export const receptionResponseSchema = z.object({
  id: z.string(),
  package: packageSummarySchema,
  client: clientReadSchema.nullable(),
  is_external: z.boolean(),
  source: receptionSourceSchema,
  occurred_at: z.string(),
  created_at: z.string(),
  duplicate_confirmed: z.boolean(),
  previous_reception_id: z.string().nullable(),
  registered_by: userSummarySchema,
});

export const packageDetailSchema = packageSummarySchema.extend({
  recipient_name: z.string().nullable(),
  address: z.string().nullable(),
  phone: z.string().nullable(),
  weight_grams: z.number().int().nullable(),
  length_cm: z.number().nullable(),
  width_cm: z.number().nullable(),
  height_cm: z.number().nullable(),
  description: z.string().nullable(),
  client: clientReadSchema.nullable(),
  receptions: z.array(receptionReadSchema),
});

export const clientPageSchema = z.object({
  items: z.array(clientReadSchema),
  page: z.number().int(),
  page_size: z.number().int(),
  total: z.number().int(),
});

export const packagePageSchema = z.object({
  items: z.array(packageSummarySchema),
  page: z.number().int(),
  page_size: z.number().int(),
  total: z.number().int(),
});

/** Contratos de acceso y sesion web de SPEC-006 (OpenAPI v2.0.0). */
export const userRoleSchema = z.enum([
  "operador",
  "supervisor",
  "repartidor",
  "admin",
]);

export const authenticatedUserSchema = z.object({
  id: z.string(),
  username: z.string(),
  display_name: z.string(),
  role: userRoleSchema,
  must_change_password: z.boolean(),
});

export const loginRequestSchema = z.object({
  username: z
    .string()
    .trim()
    .min(1, "Ingresá tu usuario.")
    .max(64, "El usuario no puede superar los 64 caracteres."),
  password: z
    .string()
    .min(1, "Ingresá tu contraseña.")
    .max(128, "La contraseña no puede superar los 128 caracteres."),
});

export const webSessionResponseSchema = z.object({
  user: authenticatedUserSchema,
  access_token_expires_at: z.string(),
  absolute_expires_at: z.string(),
  csrf_token: z.string().min(1),
});

/** Usuario administrado (RF-039: sin hashes, tokens ni sesiones). */
export const userReadSchema = z.object({
  id: z.string(),
  username: z.string(),
  display_name: z.string(),
  role: userRoleSchema,
  is_active: z.boolean(),
  must_change_password: z.boolean(),
  is_locked: z.boolean(),
  locked_until: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const userPageSchema = z.object({
  items: z.array(userReadSchema),
  page: z.number().int(),
  page_size: z.number().int(),
  total: z.number().int(),
});

export type UserSummary = z.infer<typeof userSummarySchema>;
export type ClientKind = z.infer<typeof clientKindSchema>;
export type ReceptionSource = z.infer<typeof receptionSourceSchema>;
export type ClientRead = z.infer<typeof clientReadSchema>;
export type PackageSummary = z.infer<typeof packageSummarySchema>;
export type ReceptionRead = z.infer<typeof receptionReadSchema>;
export type ReceptionResponse = z.infer<typeof receptionResponseSchema>;
export type PackageDetail = z.infer<typeof packageDetailSchema>;
export type ClientPage = z.infer<typeof clientPageSchema>;
export type PackagePage = z.infer<typeof packagePageSchema>;
export type UserRole = z.infer<typeof userRoleSchema>;
export type AuthenticatedUser = z.infer<typeof authenticatedUserSchema>;
export type LoginRequest = z.infer<typeof loginRequestSchema>;
export type WebSessionResponse = z.infer<typeof webSessionResponseSchema>;
export type UserRead = z.infer<typeof userReadSchema>;
export type UserPage = z.infer<typeof userPageSchema>;

/** Cuerpos de las operaciones de gestión de usuarios y contraseña propia. */
export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface CreateUserRequest {
  username: string;
  display_name: string;
  role: UserRole;
  initial_password: string;
}

export interface UpdateUserRequest {
  display_name?: string;
  role?: UserRole;
}

export interface AdminPasswordResetRequest {
  temporary_password: string;
}

/** Cuerpos de peticion definidos por el contrato (aun sin validar). */
export interface ScanReceptionRequest {
  id: string;
  sender_id?: string | null;
  hash_code?: string | null;
  security_digit?: string | null;
  confirm_duplicate?: boolean;
}

export interface ManualReceptionRequest {
  tracking_code: string;
  client_name: string;
  client_external_id?: string | null;
  recipient_name: string;
  address: string;
  phone: string;
  weight_grams?: number | null;
  length_cm?: number | null;
  width_cm?: number | null;
  height_cm?: number | null;
  description?: string | null;
}

export interface AssociateExistingClientRequest {
  client_id: string;
}

export interface AssociateExternalClientRequest {
  client_name: string;
  client_external_id?: string | null;
}
