import type { ZodType } from "zod";

import { hasSensitiveQuery } from "@/lib/api/bff";
import {
  getCsrfToken,
  notifySessionExpired,
  setCsrfToken,
} from "@/lib/api/session";
import type {
  AdminPasswordResetRequest,
  AssociateExternalClientRequest,
  AssociateExistingClientRequest,
  ChangePasswordRequest,
  ClientPage,
  CreateUserRequest,
  LoginRequest,
  ManualReceptionRequest,
  PackageDetail,
  PackagePage,
  ReceptionResponse,
  ScanReceptionRequest,
  UpdateUserRequest,
  UserPage,
  UserRead,
  WebSessionResponse,
} from "@/lib/api/schemas";
import {
  clientPageSchema,
  packageDetailSchema,
  packagePageSchema,
  receptionResponseSchema,
  userPageSchema,
  userReadSchema,
  webSessionResponseSchema,
} from "@/lib/api/schemas";
import { CSRF_HEADER } from "@/lib/env";
import { parseProblem, type Problem } from "@/lib/http/problem";

export type ApiResult<T> =
  | { readonly ok: true; readonly status: number; readonly data: T }
  | { readonly ok: false; readonly status: number; readonly problem: Problem | null };

const BASE_PATH = "/api/goflex";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);

interface RequestOptions {
  /** Renueva la sesion y reintenta una vez ante 401 (T-016). */
  readonly refreshOnUnauthorized?: boolean;
}

function hasSensitiveQueryInPath(path: string): boolean {
  const queryIndex = path.indexOf("?");
  if (queryIndex < 0) {
    return false;
  }
  return hasSensitiveQuery(path.slice(queryIndex));
}

/**
 * Envia la peticion al BFF con la cookie de sesion (same-origin) y el token
 * CSRF en `X-CSRF-Token` para toda mutacion (T-017). Nunca agrega tokens ni
 * credenciales a la URL (RF-061): si la ruta trae una query sensible, no se
 * envia la peticion.
 */
async function send(path: string, init: RequestInit): Promise<Response | null> {
  if (hasSensitiveQueryInPath(path)) {
    return null;
  }

  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (!SAFE_METHODS.has(method)) {
    const csrfToken = getCsrfToken();
    if (csrfToken && !headers.has(CSRF_HEADER)) {
      headers.set(CSRF_HEADER, csrfToken);
    }
  }

  try {
    return await fetch(`${BASE_PATH}${path}`, {
      ...init,
      headers,
      credentials: "same-origin",
      cache: "no-store",
    });
  } catch {
    return null;
  }
}

async function readPayload(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return null;
  }
  return response.json().catch(() => null);
}

async function request<T>(
  path: string,
  init: RequestInit,
  schema: ZodType<T>,
  options: RequestOptions = {},
): Promise<ApiResult<T>> {
  const response = await send(path, init);
  if (!response) {
    return { ok: false, status: 0, problem: null };
  }
  const payload = await readPayload(response);

  if (response.status === 401 && options.refreshOnUnauthorized !== false) {
    const refreshed = await refreshWebSession();
    if (refreshed.ok) {
      const retried = await request(path, init, schema, {
        refreshOnUnauthorized: false,
      });
      if (!retried.ok && retried.status === 401) {
        setCsrfToken(null);
        notifySessionExpired();
      }
      return retried;
    }
    if (refreshed.status === 401 || refreshed.status === 403) {
      notifySessionExpired();
    }
    return { ok: false, status: response.status, problem: parseProblem(payload) };
  }

  if (!response.ok) {
    return { ok: false, status: response.status, problem: parseProblem(payload) };
  }

  const parsed = schema.safeParse(payload);
  if (!parsed.success) {
    return { ok: false, status: response.status, problem: null };
  }

  return { ok: true, status: response.status, data: parsed.data };
}

async function requestNoContent(
  path: string,
  init: RequestInit,
): Promise<ApiResult<null>> {
  const response = await send(path, init);
  if (!response) {
    return { ok: false, status: 0, problem: null };
  }
  const payload = await readPayload(response);

  if (!response.ok) {
    return { ok: false, status: response.status, problem: parseProblem(payload) };
  }

  return { ok: true, status: response.status, data: null };
}

function jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  };
}

function jsonInitWithMethod(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  };
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const serialized = search.toString();
  return serialized ? `?${serialized}` : "";
}

/* -------------------------------------------------------------------------- */
/* Sesion web (SPEC-006 T-015/T-016/T-017)                                     */
/* -------------------------------------------------------------------------- */

/**
 * Inicia sesion en el portal web. Las cookies httpOnly las fija el backend a
 * traves del BFF; en el cliente solo se conserva el token CSRF en memoria.
 * RF-002, RF-005, RF-006, RF-024, RF-055.
 */
export async function loginWeb(
  body: LoginRequest,
): Promise<ApiResult<WebSessionResponse>> {
  setCsrfToken(null);
  const result = await request(
    "/auth/web/login",
    jsonInit(body),
    webSessionResponseSchema,
    { refreshOnUnauthorized: false },
  );
  if (result.ok) {
    setCsrfToken(result.data.csrf_token);
  }
  return result;
}

async function performRefresh(): Promise<ApiResult<WebSessionResponse>> {
  const result = await request(
    "/auth/web/refresh",
    { method: "POST" },
    webSessionResponseSchema,
    { refreshOnUnauthorized: false },
  );
  if (result.ok) {
    setCsrfToken(result.data.csrf_token);
  } else if (result.status === 401 || result.status === 403) {
    setCsrfToken(null);
  }
  return result;
}

let refreshInFlight: Promise<ApiResult<WebSessionResponse>> | null = null;

/**
 * Renueva la sesion con la cookie `goflex_refresh` y el token CSRF. Las
 * llamadas concurrentes comparten la misma promesa para no reutilizar un
 * refresh token de un solo uso (RF-010, RF-012) y la vigencia absoluta la
 * controla el servidor (RF-013).
 */
export function refreshWebSession(): Promise<ApiResult<WebSessionResponse>> {
  if (refreshInFlight === null) {
    refreshInFlight = performRefresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

/**
 * Cierra la sesion web: el backend revoca la sesion y expira las cookies; el
 * BFF expira la cookie CSRF. Ante 401 la sesion ya no existia y se limpia el
 * estado local igualmente (RF-008).
 */
export async function logoutWeb(): Promise<ApiResult<null>> {
  const result = await requestNoContent("/auth/logout", { method: "POST" });
  if (result.ok || result.status === 401) {
    setCsrfToken(null);
  }
  return result;
}

/**
 * Cambia la contraseña propia (PUT /auth/password). El backend valida la
 * política y la contraseña actual, revoca todas las sesiones y expira las
 * cookies; acá solo se limpia el token CSRF en memoria (T-018).
 */
export async function changeOwnPassword(
  body: ChangePasswordRequest,
): Promise<ApiResult<null>> {
  const result = await requestNoContent(
    "/auth/password",
    jsonInitWithMethod("PUT", body),
  );
  if (result.ok) {
    setCsrfToken(null);
  }
  return result;
}

/* -------------------------------------------------------------------------- */
/* Gestión de usuarios por admin (SPEC-006 T-019)                              */
/* -------------------------------------------------------------------------- */

export function fetchUsers(
  params: { page?: number; page_size?: number } = {},
): Promise<ApiResult<UserPage>> {
  return request(`/users${query(params)}`, { method: "GET" }, userPageSchema);
}

export function createUser(body: CreateUserRequest): Promise<ApiResult<UserRead>> {
  return request("/users", jsonInit(body), userReadSchema);
}

export function updateUser(
  userId: string,
  body: UpdateUserRequest,
): Promise<ApiResult<UserRead>> {
  return request(
    `/users/${encodeURIComponent(userId)}`,
    jsonInitWithMethod("PATCH", body),
    userReadSchema,
  );
}

export function activateUser(userId: string): Promise<ApiResult<UserRead>> {
  return request(
    `/users/${encodeURIComponent(userId)}/activate`,
    { method: "POST" },
    userReadSchema,
  );
}

export function deactivateUser(userId: string): Promise<ApiResult<UserRead>> {
  return request(
    `/users/${encodeURIComponent(userId)}/deactivate`,
    { method: "POST" },
    userReadSchema,
  );
}

export function unlockUser(userId: string): Promise<ApiResult<UserRead>> {
  return request(
    `/users/${encodeURIComponent(userId)}/unlock`,
    { method: "POST" },
    userReadSchema,
  );
}

export function resetUserPassword(
  userId: string,
  body: AdminPasswordResetRequest,
): Promise<ApiResult<UserRead>> {
  return request(
    `/users/${encodeURIComponent(userId)}/reset-password`,
    jsonInit(body),
    userReadSchema,
  );
}

/* -------------------------------------------------------------------------- */
/* API de recepcion (SPEC-001)                                                 */
/* -------------------------------------------------------------------------- */

export function fetchPackages(
  params: { tracking_code?: string; page?: number; page_size?: number } = {},
): Promise<ApiResult<PackagePage>> {
  return request(`/packages${query(params)}`, { method: "GET" }, packagePageSchema);
}

export function fetchPackage(packageId: string): Promise<ApiResult<PackageDetail>> {
  return request(
    `/packages/${encodeURIComponent(packageId)}`,
    { method: "GET" },
    packageDetailSchema,
  );
}

export function searchClients(
  params: {
    search?: string;
    external_id?: string;
    page?: number;
    page_size?: number;
  } = {},
): Promise<ApiResult<ClientPage>> {
  return request(`/clients${query(params)}`, { method: "GET" }, clientPageSchema);
}

export function scanReception(
  body: ScanReceptionRequest,
): Promise<ApiResult<ReceptionResponse>> {
  return request("/receptions/scan", jsonInit(body), receptionResponseSchema);
}

export function createManualReception(
  body: ManualReceptionRequest,
): Promise<ApiResult<ReceptionResponse>> {
  return request("/receptions/manual", jsonInit(body), receptionResponseSchema);
}

export function associateExistingClient(
  packageId: string,
  body: AssociateExistingClientRequest,
): Promise<ApiResult<PackageDetail>> {
  return request(
    `/packages/${encodeURIComponent(packageId)}/associate-client`,
    jsonInit(body),
    packageDetailSchema,
  );
}

export function associateExternalClient(
  packageId: string,
  body: AssociateExternalClientRequest,
): Promise<ApiResult<PackageDetail>> {
  return request(
    `/packages/${encodeURIComponent(packageId)}/associate-client`,
    jsonInit(body),
    packageDetailSchema,
  );
}
