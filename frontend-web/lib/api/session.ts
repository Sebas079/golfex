/**
 * Estado de sesion en memoria del cliente (SPEC-006).
 *
 * Solo guarda el token CSRF en memoria: los access/refresh tokens viven en
 * cookies httpOnly y nunca pasan por JavaScript. Nada se escribe en
 * `localStorage` ni `sessionStorage`.
 */

let csrfToken: string | null = null;
const sessionExpiredListeners = new Set<() => void>();

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

/** Suscripcion para que la UI fuerce re-login ante 401/revocacion. */
export function subscribeSessionExpired(listener: () => void): () => void {
  sessionExpiredListeners.add(listener);
  return () => {
    sessionExpiredListeners.delete(listener);
  };
}

export function notifySessionExpired(): void {
  for (const listener of [...sessionExpiredListeners]) {
    listener();
  }
}
