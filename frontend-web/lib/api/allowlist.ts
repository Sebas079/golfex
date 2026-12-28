/**
 * Lista blanca del BFF.
 *
 * El panel nunca habla con el backend directamente: pasa por
 * `/api/goflex/...`. Esta funcion evita que ese endpoint se convierta en un
 * proxy abierto hacia cualquier ruta del backend.
 */

const UUID_PATTERN =
  "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";

interface AllowRule {
  readonly method: "GET" | "POST" | "PUT" | "PATCH";
  readonly pattern: RegExp;
}

const ALLOW_RULES: readonly AllowRule[] = [
  { method: "POST", pattern: /^\/auth\/web\/login$/ },
  { method: "POST", pattern: /^\/auth\/web\/refresh$/ },
  { method: "POST", pattern: /^\/auth\/logout$/ },
  { method: "PUT", pattern: /^\/auth\/password$/ },
  { method: "GET", pattern: /^\/users$/ },
  { method: "POST", pattern: /^\/users$/ },
  {
    method: "PATCH",
    pattern: new RegExp(`^/users/${UUID_PATTERN}$`),
  },
  {
    method: "POST",
    pattern: new RegExp(`^/users/${UUID_PATTERN}/activate$`),
  },
  {
    method: "POST",
    pattern: new RegExp(`^/users/${UUID_PATTERN}/deactivate$`),
  },
  {
    method: "POST",
    pattern: new RegExp(`^/users/${UUID_PATTERN}/unlock$`),
  },
  {
    method: "POST",
    pattern: new RegExp(`^/users/${UUID_PATTERN}/reset-password$`),
  },
  { method: "POST", pattern: /^\/receptions\/scan$/ },
  { method: "POST", pattern: /^\/receptions\/manual$/ },
  { method: "GET", pattern: /^\/clients$/ },
  { method: "GET", pattern: /^\/packages$/ },
  { method: "GET", pattern: new RegExp(`^/packages/${UUID_PATTERN}$`) },
  {
    method: "POST",
    pattern: new RegExp(`^/packages/${UUID_PATTERN}/associate-client$`),
  },
];

const SUSPICIOUS_PATH = /\.\.|\\|\/\/|%2e%2e|%2f|%5c/i;

/** Normaliza la ruta: empieza con `/` y no termina en `/` (salvo la raiz). */
export function normalizePath(path: string): string {
  const withLeadingSlash = path.startsWith("/") ? path : `/${path}`;
  return withLeadingSlash.length > 1
    ? withLeadingSlash.replace(/\/+$/, "")
    : withLeadingSlash;
}

/** Indica si el BFF puede reenviar `method path` al backend. */
export function isAllowedRequest(method: string, path: string): boolean {
  const normalized = normalizePath(path);
  if (SUSPICIOUS_PATH.test(normalized)) {
    return false;
  }
  const upperMethod = method.toUpperCase();
  return ALLOW_RULES.some(
    (rule) => rule.method === upperMethod && rule.pattern.test(normalized),
  );
}
