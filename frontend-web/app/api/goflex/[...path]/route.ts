import { NextResponse, type NextRequest } from "next/server";

import { isAllowedRequest } from "@/lib/api/allowlist";
import {
  buildCsrfCookie,
  buildForwardCookieHeader,
  clearCsrfCookie,
  clearSessionCookies,
  hasSensitiveQuery,
  isAuthPath,
  parseWebSessionCookieInfo,
  resolveCsrfHeader,
  rewriteSetCookie,
  type WebSessionCookieInfo,
} from "@/lib/api/bff";
import {
  CSRF_COOKIE,
  CSRF_HEADER,
  getDevToken,
  resolveBackendUrl,
} from "@/lib/env";

export const dynamic = "force-dynamic";

/** Cabeceras del navegador que tiene sentido reenviar al backend. */
const FORWARDED_HEADERS = ["accept", "content-type"] as const;

interface RouteContext {
  params: { path: string[] };
}

function problemResponse(
  status: number,
  code: string,
  title: string,
  detail: string,
): NextResponse {
  const body = {
    type: `https://goflex.local/problems/${code.replace(/_/g, "-")}`,
    title,
    status,
    code,
    detail,
  };
  return new NextResponse(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/problem+json",
      "cache-control": "no-store",
    },
  });
}

function parseJsonBody(text: string): unknown {
  try {
    const payload: unknown = JSON.parse(text);
    return payload;
  } catch {
    return null;
  }
}

async function handle(
  request: NextRequest,
  context: RouteContext,
): Promise<NextResponse> {
  const path = `/${context.params.path.join("/")}`;
  const search = request.nextUrl.search;

  // RF-061: tokens y credenciales nunca viajan en la URL.
  if (hasSensitiveQuery(search)) {
    return problemResponse(
      400,
      "credentials_in_url",
      "Credenciales en la URL no permitidas",
      "No se aceptan tokens ni credenciales en la URL.",
    );
  }

  if (!isAllowedRequest(request.method, path)) {
    return problemResponse(
      404,
      "proxy_route_not_allowed",
      "Ruta no permitida",
      "El panel solo puede llamar a los endpoints definidos en el contrato.",
    );
  }

  const target = resolveBackendUrl(path, search);
  if (!target) {
    return problemResponse(
      500,
      "backend_not_configured",
      "Backend no configurado",
      "Falta GOFLEX_API_URL en el entorno del servidor.",
    );
  }

  const headers = new Headers();
  for (const name of FORWARDED_HEADERS) {
    const value = request.headers.get(name);
    if (value) {
      headers.set(name, value);
    }
  }

  // Las cookies de sesion viajan como cookies al backend para que se apliquen
  // el canal web, la revocacion y la validacion CSRF de SPEC-006.
  const cookieHeader = buildForwardCookieHeader(
    (name) => request.cookies.get(name)?.value,
  );
  if (cookieHeader) {
    headers.set("cookie", cookieHeader);
  } else if (!isAuthPath(path)) {
    // Respaldo de desarrollo (local/dev) cuando no hay sesion por cookie.
    const devToken = getDevToken();
    if (devToken) {
      headers.set("authorization", `Bearer ${devToken}`);
    }
  }

  const csrfHeader = resolveCsrfHeader(
    request.headers.get(CSRF_HEADER),
    request.cookies.get(CSRF_COOKIE)?.value,
  );
  if (csrfHeader) {
    headers.set(CSRF_HEADER, csrfHeader);
  }

  const method = request.method.toUpperCase();
  const body =
    method === "GET" || method === "HEAD" ? undefined : await request.text();

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method,
      headers,
      body,
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    return problemResponse(
      502,
      "backend_unreachable",
      "Backend no disponible",
      "No se pudo contactar al servicio de recepcion.",
    );
  }

  const responseHeaders = new Headers();
  const contentType = upstream.headers.get("content-type");
  if (contentType) {
    responseHeaders.set("content-type", contentType);
  }
  const location = upstream.headers.get("location");
  if (location) {
    responseHeaders.set("location", location);
  }
  for (const name of ["retry-after", "x-correlation-id"] as const) {
    const value = upstream.headers.get(name);
    if (value) {
      responseHeaders.set(name, value);
    }
  }
  responseHeaders.set("cache-control", "no-store");

  // Relaya las cookies del backend reescribiendo `Path=/api/v1` a `/`.
  for (const cookie of upstream.headers.getSetCookie()) {
    responseHeaders.append("set-cookie", rewriteSetCookie(cookie));
  }

  let responseBody: BodyInit | null = upstream.body;
  let sessionCookieInfo: WebSessionCookieInfo | null = null;
  const captureSession =
    upstream.ok && (path === "/auth/web/login" || path === "/auth/web/refresh");
  if (captureSession) {
    const text = await upstream.text();
    responseBody = text;
    sessionCookieInfo = parseWebSessionCookieInfo(parseJsonBody(text));
  }

  if (sessionCookieInfo) {
    responseHeaders.append(
      "set-cookie",
      buildCsrfCookie(
        sessionCookieInfo.csrfToken,
        sessionCookieInfo.maxAgeSeconds,
      ),
    );
  } else if (
    path === "/auth/logout" &&
    (upstream.status === 204 || upstream.status === 401)
  ) {
    if (upstream.status === 401) {
      // Sesion ya no autenticable: no deben quedar cookies de sesion en el
      // navegador aunque el backend no haya podido revocar el refresh token.
      for (const cookie of clearSessionCookies()) {
        responseHeaders.append("set-cookie", cookie);
      }
    }
    responseHeaders.append("set-cookie", clearCsrfCookie());
  } else if (
    path === "/auth/web/refresh" &&
    (upstream.status === 401 || upstream.status === 403)
  ) {
    responseHeaders.append("set-cookie", clearCsrfCookie());
  }

  return new NextResponse(responseBody, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
