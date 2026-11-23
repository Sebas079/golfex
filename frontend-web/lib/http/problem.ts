import { z } from "zod";

import { receptionReadSchema } from "@/lib/api/schemas";

/** Error por campo del formato RFC 7807 usado por el backend. */
export const fieldErrorSchema = z.object({
  field: z.string(),
  message: z.string(),
});

/**
 * Problema RFC 7807 con las extensiones `code`, `correlation_id`, `errors`,
 * `requires_confirmation` y `previous_reception` del contrato.
 */
export const problemSchema = z.object({
  type: z.string().optional(),
  title: z.string().optional(),
  status: z.number().optional(),
  detail: z.string().optional(),
  instance: z.string().optional(),
  code: z.string().optional(),
  correlation_id: z.string().optional(),
  errors: z.array(fieldErrorSchema).optional(),
  requires_confirmation: z.boolean().optional(),
  previous_reception: receptionReadSchema.nullable().optional(),
});

export type Problem = z.infer<typeof problemSchema>;
export type FieldError = z.infer<typeof fieldErrorSchema>;

/** Devuelve el problema parseado o `null` si el cuerpo no es RFC 7807. */
export function parseProblem(payload: unknown): Problem | null {
  const result = problemSchema.safeParse(payload);
  return result.success ? result.data : null;
}

/** Mensaje legible: `detail` manda, luego `title`, luego el fallback. */
export function problemMessage(
  problem: Problem | null,
  fallback = "Ocurrio un error inesperado.",
): string {
  const detail = problem?.detail?.trim();
  if (detail) {
    return detail;
  }
  const title = problem?.title?.trim();
  if (title) {
    return title;
  }
  return fallback;
}
