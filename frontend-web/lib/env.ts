import { z } from "zod";

/** Nombre de la cookie httpOnly que emitira SPEC-006. */
export const TOKEN_COOKIE = "goflex_token";

const httpUrlSchema = z
  .string()
  .trim()
  .url()
  .refine(
    (value) => value.startsWith("http://") || value.startsWith("https://"),
    { message: "La URL del backend debe usar http o https." },
  );

/**
 * URL base del backend (`GOFLEX_API_URL`), sin barra final.
 * Devuelve `null` si falta o es invalida: el BFF responde 500 explicito
 * en lugar de intentar una llamada a una URL arbitraria.
 */
export function getBackendBaseUrl(): string | null {
  const raw = process.env.GOFLEX_API_URL?.trim();
  if (!raw) {
    return null;
  }
  const parsed = httpUrlSchema.safeParse(raw.replace(/\/+$/, ""));
  return parsed.success ? parsed.data : null;
}

/** Compone la URL destino del BFF. `null` si falta configuracion. */
export function resolveBackendUrl(path: string, search = ""): string | null {
  const base = getBackendBaseUrl();
  if (!base) {
    return null;
  }
  const suffix = path.startsWith("/") ? path : `/${path}`;
  return `${base}${suffix}${search}`;
}

/**
 * Token de desarrollo para el BFF. Nunca se expone al navegador y se
 * ignora en produccion. Se reemplaza por la cookie httpOnly de SPEC-006.
 */
export function getDevToken(): string | null {
  if (process.env.NODE_ENV === "production") {
    return null;
  }
  const token = process.env.GOFLEX_DEV_TOKEN?.trim();
  return token ? token : null;
}
