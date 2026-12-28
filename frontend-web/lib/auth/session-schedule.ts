/**
 * Planificacion de la renovacion automatica de la sesion web (SPEC-006
 * T-016, RF-010, RF-013, RF-015).
 */

/** Margen con el que se renueva el access token antes de que venza. */
export const REFRESH_LEAD_MS = 60_000;

export interface SessionExpiryInput {
  readonly access_token_expires_at: string;
  readonly absolute_expires_at: string;
}

function parseTimestamp(value: string): number | null {
  const parsed = Date.parse(value);
  return Number.isFinite(parsed) ? parsed : null;
}

/** `true` cuando la vigencia absoluta de la sesion ya se cumplio (RF-013). */
export function isAbsoluteExpiryReached(
  session: SessionExpiryInput,
  nowMs: number = Date.now(),
): boolean {
  const absolute = parseTimestamp(session.absolute_expires_at);
  if (absolute === null) {
    return true;
  }
  return absolute <= nowMs;
}

/**
 * Milisegundos hasta la proxima renovacion. Devuelve `null` si la sesion
 * alcanzo su vigencia absoluta (no debe renovarse: exige re-login) y `0` si
 * el access token ya vencio (renovar ya).
 */
export function computeRefreshDelayMs(
  session: SessionExpiryInput,
  nowMs: number = Date.now(),
): number | null {
  const absolute = parseTimestamp(session.absolute_expires_at);
  const access = parseTimestamp(session.access_token_expires_at);
  if (absolute === null || access === null) {
    return 0;
  }
  if (absolute <= nowMs) {
    return null;
  }
  const remaining = access - nowMs;
  if (remaining <= 0) {
    return 0;
  }
  // Para access TTL muy cortos se renueva a mitad de camino.
  const lead = Math.min(REFRESH_LEAD_MS, Math.floor(remaining / 2));
  const delay = remaining - lead;
  const untilAbsolute = absolute - nowMs;
  return Math.max(0, Math.min(delay, untilAbsolute));
}
