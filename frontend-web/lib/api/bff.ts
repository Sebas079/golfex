/**
 * Utilidades puras del BFF (SPEC-006).
 *
 * El navegador solo habla con Next.js (`/api/goflex/...`): las cookies
 * `goflex_access` y `goflex_refresh` las emite el backend con
 * `Path=/api/v1`, por lo que el BFF reescribe el `Path` a `/` para que el
 * navegador las envie de vuelta al BFF en las siguientes peticiones.
 * El BFF tambien guarda el token CSRF en una cookie `httpOnly` propia para
 * poder reenviarlo en `X-CSRF-Token` (incluso tras recargar la pagina).
 */
import {
  ACCESS_COOKIE,
  CSRF_COOKIE,
  CSRF_HEADER,
  REFRESH_COOKIE,
} from "@/lib/env";

export type CookieReader = (name: string) => string | undefined;

const SESSION_COOKIES = [ACCESS_COOKIE, REFRESH_COOKIE] as const;

/** Devuelve la cabecera `Cookie` con solo las cookies de sesion de GoFlex. */
export function buildForwardCookieHeader(readCookie: CookieReader): string | null {
  const pairs: string[] = [];
  for (const name of SESSION_COOKIES) {
    const value = readCookie(name);
    if (value) {
      pairs.push(`${name}=${value}`);
    }
  }
  return pairs.length > 0 ? pairs.join("; ") : null;
}

/**
 * Reescribe `Set-Cookie` del backend para que la cookie quede disponible en
 * todo el origen del BFF (no solo bajo `/api/v1`). Conserva HttpOnly, Secure,
 * SameSite, Max-Age y Expires.
 */
export function rewriteSetCookie(header: string): string {
  const parts = header
    .split(";")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
  const pair = parts[0];
  if (!pair || !pair.includes("=")) {
    return header;
  }
  const attributes = parts
    .slice(1)
    .filter((attribute) => !/^path=/i.test(attribute));
  return [pair, ...attributes, "Path=/"].join("; ");
}

/**
 * Relaya el `Set-Cookie` de sesion agregando la cookie CSRF httpOnly del BFF.
 * El body de login/refresh trae `csrf_token` y `absolute_expires_at`; si no
 * cumple el contrato, no se fija la cookie.
 */
export interface WebSessionCookieInfo {
  readonly csrfToken: string;
  readonly maxAgeSeconds: number | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Extrae `csrf_token` y vigencia maxima de la respuesta `WebSessionResponse`. */
export function parseWebSessionCookieInfo(
  payload: unknown,
  nowMs: number = Date.now(),
): WebSessionCookieInfo | null {
  if (!isRecord(payload)) {
    return null;
  }
  const csrfToken = payload.csrf_token;
  if (typeof csrfToken !== "string" || csrfToken.length === 0) {
    return null;
  }
  let maxAgeSeconds: number | null = null;
  const absolute = payload.absolute_expires_at;
  if (typeof absolute === "string") {
    const absoluteMs = Date.parse(absolute);
    if (Number.isFinite(absoluteMs)) {
      const remaining = Math.floor((absoluteMs - nowMs) / 1000);
      maxAgeSeconds = remaining > 0 ? remaining : 0;
    }
  }
  return { csrfToken, maxAgeSeconds };
}

function secureCookieAttributes(maxAgeSeconds: number | null): string[] {
  const attributes = ["Path=/", "HttpOnly", "SameSite=Strict", "Secure"];
  if (maxAgeSeconds !== null) {
    attributes.push(`Max-Age=${Math.max(0, maxAgeSeconds)}`);
  }
  return attributes;
}

/** Cookie httpOnly con el token CSRF de la sesion web actual. */
export function buildCsrfCookie(
  csrfToken: string,
  maxAgeSeconds: number | null,
): string {
  return [
    `${CSRF_COOKIE}=${csrfToken}`,
    ...secureCookieAttributes(maxAgeSeconds),
  ].join("; ");
}

/** Expira la cookie CSRF del BFF. */
export function clearCsrfCookie(): string {
  return [
    `${CSRF_COOKIE}=`,
    "Path=/",
    "HttpOnly",
    "SameSite=Strict",
    "Secure",
    "Max-Age=0",
    "Expires=Thu, 01 Jan 1970 00:00:00 GMT",
  ].join("; ");
}

/**
 * Expira las cookies httpOnly de sesion desde el BFF. Se usa cuando el logout
 * recibe 401 (sesion ya no autenticable): el navegador no debe conservar la
 * cookie de refresh aunque el backend no haya podido revocarla.
 */
export function clearSessionCookies(): string[] {
  return SESSION_COOKIES.map((name) =>
    [
      `${name}=`,
      "Path=/",
      "HttpOnly",
      "SameSite=Strict",
      "Secure",
      "Max-Age=0",
      "Expires=Thu, 01 Jan 1970 00:00:00 GMT",
    ].join("; "),
  );
}

const SENSITIVE_QUERY_FRAGMENTS = [
  "token",
  "password",
  "passwd",
  "secret",
  "credential",
  "authorization",
  "api_key",
  "apikey",
  "jwt",
  "csrf",
  "session",
] as const;

const SENSITIVE_QUERY_KEYS = new Set([
  "user",
  "username",
  "usuario",
  "clave",
  "contrasena",
]);

/**
 * RF-061: no se aceptan tokens ni credenciales en la URL. El BFF rechaza
 * cualquier peticion cuya query contenga claves sensibles, con independencia
 * de que el cliente las evite.
 */
export function hasSensitiveQuery(search: string): boolean {
  const trimmed = search.startsWith("?") ? search.slice(1) : search;
  if (!trimmed) {
    return false;
  }
  for (const [rawKey] of new URLSearchParams(trimmed)) {
    const key = rawKey.trim().toLowerCase();
    if (!key) {
      continue;
    }
    if (SENSITIVE_QUERY_KEYS.has(key)) {
      return true;
    }
    if (SENSITIVE_QUERY_FRAGMENTS.some((fragment) => key.includes(fragment))) {
      return true;
    }
  }
  return false;
}

function isValidCsrfValue(value: string | null): value is string {
  if (!value) {
    return false;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 && trimmed.length <= 256;
}

/**
 * Token CSRF a reenviar al backend: prioriza `X-CSRF-Token` del cliente y usa
 * la cookie httpOnly del BFF como respaldo (p. ej. refresh tras recargar).
 */
export function resolveCsrfHeader(
  requestHeader: string | null,
  csrfCookie: string | null | undefined,
): string | null {
  if (isValidCsrfValue(requestHeader)) {
    return requestHeader.trim();
  }
  if (isValidCsrfValue(csrfCookie ?? null)) {
    return (csrfCookie ?? "").trim();
  }
  return null;
}

/** Rutas de sesion: no reciben el token de desarrollo como respaldo. */
export function isAuthPath(normalizedPath: string): boolean {
  return normalizedPath.startsWith("/auth/");
}

export { CSRF_HEADER };
