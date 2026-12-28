import { describe, expect, it } from "vitest";

import {
  computeRefreshDelayMs,
  isAbsoluteExpiryReached,
  REFRESH_LEAD_MS,
} from "@/lib/auth/session-schedule";

const NOW = Date.parse("2026-12-27T12:00:00.000Z");

function expiry(offsetMs: number): string {
  return new Date(NOW + offsetMs).toISOString();
}

function session(accessOffsetMs: number, absoluteOffsetMs: number) {
  return {
    access_token_expires_at: expiry(accessOffsetMs),
    absolute_expires_at: expiry(absoluteOffsetMs),
  };
}

describe("isAbsoluteExpiryReached", () => {
  it("devuelve false si la vigencia absoluta aun no se cumplio", () => {
    expect(isAbsoluteExpiryReached(session(600_000, 3_600_000), NOW)).toBe(false);
  });

  it("devuelve true cuando se alcanza o supera la vigencia absoluta", () => {
    expect(isAbsoluteExpiryReached(session(600_000, 0), NOW)).toBe(true);
    expect(isAbsoluteExpiryReached(session(600_000, -1_000), NOW)).toBe(true);
  });

  it("considera vencida una sesion con fecha absoluta invalida", () => {
    expect(
      isAbsoluteExpiryReached(
        { access_token_expires_at: expiry(600_000), absolute_expires_at: "x" },
        NOW,
      ),
    ).toBe(true);
  });
});

describe("computeRefreshDelayMs", () => {
  it("renueva antes del vencimiento del access token con el margen configurado", () => {
    const delay = computeRefreshDelayMs(session(15 * 60_000, 7 * 86_400_000), NOW);
    expect(delay).toBe(15 * 60_000 - REFRESH_LEAD_MS);
  });

  it("renueva a mitad de camino cuando el access token es muy corto", () => {
    expect(computeRefreshDelayMs(session(10_000, 3_600_000), NOW)).toBe(5_000);
  });

  it("renueva de inmediato si el access token ya vencio", () => {
    expect(computeRefreshDelayMs(session(-1_000, 3_600_000), NOW)).toBe(0);
  });

  it("no renueva cuando la sesion alcanzo su vigencia absoluta", () => {
    expect(computeRefreshDelayMs(session(600_000, 0), NOW)).toBeNull();
    expect(computeRefreshDelayMs(session(600_000, -60_000), NOW)).toBeNull();
  });

  it("no agenda la renovacion mas alla de la vigencia absoluta", () => {
    expect(
      computeRefreshDelayMs(session(60 * 60_000, 2 * 60_000), NOW),
    ).toBe(2 * 60_000);
  });

  it("renueva de inmediato si las fechas no se pueden interpretar", () => {
    expect(
      computeRefreshDelayMs(
        { access_token_expires_at: "x", absolute_expires_at: expiry(3_600_000) },
        NOW,
      ),
    ).toBe(0);
    expect(
      computeRefreshDelayMs(
        { access_token_expires_at: expiry(600_000), absolute_expires_at: "x" },
        NOW,
      ),
    ).toBe(0);
  });
});
