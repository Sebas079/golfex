import type { ZodType } from "zod";

import type {
  AssociateExternalClientRequest,
  AssociateExistingClientRequest,
  ClientPage,
  ManualReceptionRequest,
  PackageDetail,
  PackagePage,
  ReceptionResponse,
  ScanReceptionRequest,
} from "@/lib/api/schemas";
import {
  clientPageSchema,
  packageDetailSchema,
  packagePageSchema,
  receptionResponseSchema,
} from "@/lib/api/schemas";
import { parseProblem, type Problem } from "@/lib/http/problem";

export type ApiResult<T> =
  | { readonly ok: true; readonly status: number; readonly data: T }
  | { readonly ok: false; readonly status: number; readonly problem: Problem | null };

const BASE_PATH = "/api/goflex";

async function request<T>(
  path: string,
  init: RequestInit,
  schema: ZodType<T>,
): Promise<ApiResult<T>> {
  let response: Response;
  try {
    response = await fetch(`${BASE_PATH}${path}`, { ...init, cache: "no-store" });
  } catch {
    return { ok: false, status: 0, problem: null };
  }

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    return { ok: false, status: response.status, problem: parseProblem(payload) };
  }

  const parsed = schema.safeParse(payload);
  if (!parsed.success) {
    return { ok: false, status: response.status, problem: null };
  }

  return { ok: true, status: response.status, data: parsed.data };
}

function jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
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
