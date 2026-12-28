import { z } from "zod";

/** Cookies de sesión web emitidas por el backend (SPEC-006 RF-055). */
export const ACCESS_COOKIE = "goflex_access";
export const REFRESH_COOKIE = "goflex_refresh";
/** Cookie httpOnly gestionada por el BFF para conservar el token CSRF. */
export const CSRF_COOKIE = "goflex_csrf";
/** Cabecera exigida por el backend en toda mutación con sesión de cookie (RF-056). */
export const CSRF_HEADER = "X-CSRF-Token";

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
 * ignora en produccion. Con SPEC-006 el acceso normal usa la cookie de
 * sesion `goflex_access`; este token queda solo como respaldo local.
 */
export function getDevToken(): string | null {
  if (process.env.NODE_ENV === "production") {
    return null;
  }
  const token = process.env.GOFLEX_DEV_TOKEN?.trim();
  return token ? token : null;
}
