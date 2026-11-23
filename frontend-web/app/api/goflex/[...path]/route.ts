import { NextResponse, type NextRequest } from "next/server";

import { isAllowedRequest } from "@/lib/api/allowlist";
import { getDevToken, resolveBackendUrl, TOKEN_COOKIE } from "@/lib/env";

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
    type: `https://goflex.local/problems/${code}`,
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

/**
 * Devuelve el `Authorization` sin exponer el token al navegador:
 * primero la cookie httpOnly de SPEC-006 y, solo en desarrollo,
 * `GOFLEX_DEV_TOKEN`.
 */
function resolveAuthorization(request: NextRequest): string | null {
  const cookieToken = request.cookies.get(TOKEN_COOKIE)?.value;
  if (cookieToken) {
    return `Bearer ${cookieToken}`;
  }
  const devToken = getDevToken();
  return devToken ? `Bearer ${devToken}` : null;
}

async function handle(
  request: NextRequest,
  context: RouteContext,
): Promise<NextResponse> {
  const path = `/${context.params.path.join("/")}`;

  if (!isAllowedRequest(request.method, path)) {
    return problemResponse(
      404,
      "proxy_route_not_allowed",
      "Ruta no permitida",
      "El panel solo puede llamar a los endpoints definidos en SPEC-001.",
    );
  }

  const target = resolveBackendUrl(path, request.nextUrl.search);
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

  const authorization = resolveAuthorization(request);
  if (authorization) {
    headers.set("authorization", authorization);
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
  responseHeaders.set("cache-control", "no-store");

  return new NextResponse(upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = handle;
export const POST = handle;
