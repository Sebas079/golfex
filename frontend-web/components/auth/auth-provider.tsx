"use client";

import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import {
  loginWeb,
  logoutWeb,
  refreshWebSession,
  type ApiResult,
} from "@/lib/api/client";
import type { WebSessionResponse } from "@/lib/api/schemas";
import { setCsrfToken, subscribeSessionExpired } from "@/lib/api/session";
import { homePathForRole } from "@/lib/auth/home";
import { AUTH_MESSAGES } from "@/lib/auth/messages";
import {
  computeRefreshDelayMs,
  isAbsoluteExpiryReached,
} from "@/lib/auth/session-schedule";

export type AuthState =
  | { readonly status: "loading"; readonly session: null; readonly message: null }
  | {
      readonly status: "authenticated";
      readonly session: WebSessionResponse;
      readonly message: null;
    }
  | {
      readonly status: "anonymous";
      readonly session: null;
      readonly message: string | null;
    };

export interface AuthContextValue {
  readonly status: AuthState["status"];
  readonly session: WebSessionResponse | null;
  /** Aviso para el login tras una sesion vencida o revocada (T-016). */
  readonly sessionMessage: string | null;
  login(username: string, password: string): Promise<ApiResult<WebSessionResponse>>;
  logout(): Promise<ApiResult<null>>;
  /** Tras un cambio de contraseña exitoso: el backend revocó las sesiones. */
  completePasswordChange(): void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const RETRY_REFRESH_DELAY_MS = 15_000;
/** Evita un bucle de renovaciones si el reloj del navegador esta adelantado. */
const MIN_REFRESH_INTERVAL_MS = 5_000;

/**
 * Sesion del portal web (SPEC-006 T-015/T-016).
 *
 * Los tokens viven en cookies httpOnly gestionadas por el backend y el BFF:
 * aqui solo se conserva en memoria el estado de sesion y el token CSRF.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<AuthState>({
    status: "loading",
    session: null,
    message: null,
  });
  const expirationHandledRef = useRef(false);
  const revisionRef = useRef(0);
  const lastRefreshAtRef = useRef(0);

  const expire = useCallback(() => {
    if (expirationHandledRef.current) {
      return;
    }
    expirationHandledRef.current = true;
    revisionRef.current += 1;
    setCsrfToken(null);
    setState({
      status: "anonymous",
      session: null,
      message: AUTH_MESSAGES.sessionExpired,
    });
    router.replace("/login");
  }, [router]);

  // Recarga de pagina: renueva con la cookie goflex_refresh y la cookie CSRF
  // del BFF. Si no hay sesion valida queda anonimo sin mostrar error.
  useEffect(() => {
    let cancelled = false;
    const revision = revisionRef.current;
    async function restore(): Promise<void> {
      lastRefreshAtRef.current = Date.now();
      const result = await refreshWebSession();
      if (cancelled || revision !== revisionRef.current) {
        return;
      }
      if (result.ok) {
        expirationHandledRef.current = false;
        setState({ status: "authenticated", session: result.data, message: null });
      } else {
        setState({ status: "anonymous", session: null, message: null });
      }
    }
    void restore();
    return () => {
      cancelled = true;
    };
  }, []);

  // Un 401 irrecuperable en cualquier peticion fuerza el re-login (RF-015/016).
  useEffect(() => subscribeSessionExpired(expire), [expire]);

  // Renovacion automatica antes de que venza el access token (RF-010/RF-015)
  // sin superar la vigencia absoluta de la sesion (RF-013).
  useEffect(() => {
    if (state.status !== "authenticated") {
      return;
    }
    const session = state.session;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const scheduleRetry = (delayMs: number): void => {
      if (cancelled) {
        return;
      }
      timer = setTimeout(() => {
        void renew();
      }, delayMs);
    };

    const renew = async (): Promise<void> => {
      if (cancelled) {
        return;
      }
      if (isAbsoluteExpiryReached(session, Date.now())) {
        expire();
        return;
      }
      lastRefreshAtRef.current = Date.now();
      const result = await refreshWebSession();
      if (cancelled) {
        return;
      }
      if (result.ok) {
        setState({
          status: "authenticated",
          session: result.data,
          message: null,
        });
        return;
      }
      if (result.status === 401 || result.status === 403) {
        expire();
        return;
      }
      const remaining = Date.parse(session.absolute_expires_at) - Date.now();
      if (!Number.isFinite(remaining) || remaining <= 0) {
        expire();
        return;
      }
      scheduleRetry(Math.min(RETRY_REFRESH_DELAY_MS, remaining));
    };

    const delay = computeRefreshDelayMs(session, Date.now());
    if (delay === null) {
      expire();
    } else {
      const elapsedSinceRefresh = Date.now() - lastRefreshAtRef.current;
      const safeDelay =
        delay === 0 && elapsedSinceRefresh < MIN_REFRESH_INTERVAL_MS
          ? MIN_REFRESH_INTERVAL_MS - elapsedSinceRefresh
          : delay;
      timer = setTimeout(() => {
        void renew();
      }, safeDelay);
    }

    return () => {
      cancelled = true;
      if (timer !== null) {
        clearTimeout(timer);
      }
    };
  }, [state, expire]);

  const login = useCallback(
    async (
      username: string,
      password: string,
    ): Promise<ApiResult<WebSessionResponse>> => {
      revisionRef.current += 1;
      setState((current) =>
        current.status === "anonymous"
          ? { status: "anonymous", session: null, message: null }
          : current,
      );
      const result = await loginWeb({ username, password });
      if (result.ok) {
        expirationHandledRef.current = false;
        lastRefreshAtRef.current = Date.now();
        setState({ status: "authenticated", session: result.data, message: null });
        // Con cambio obligatorio solo se permite cambiar la contraseña (T-018).
        router.replace(
          result.data.user.must_change_password
            ? "/change-password"
            : homePathForRole(result.data.user.role),
        );
      }
      return result;
    },
    [router],
  );

  const logout = useCallback(async (): Promise<ApiResult<null>> => {
    // Si el access token ya vencio (p. ej. pestana inactiva), renovar primero
    // permite que el backend revoque la sesion (RF-008, RF-015). El BFF expira
    // las cookies aunque el logout responda 401.
    const currentSession = state.status === "authenticated" ? state.session : null;
    if (currentSession !== null) {
      const accessExpiresAt = Date.parse(currentSession.access_token_expires_at);
      if (!Number.isFinite(accessExpiresAt) || accessExpiresAt <= Date.now()) {
        const refreshed = await refreshWebSession();
        if (refreshed.ok) {
          lastRefreshAtRef.current = Date.now();
          setState({
            status: "authenticated",
            session: refreshed.data,
            message: null,
          });
        }
      }
    }

    const result = await logoutWeb();
    if (result.ok || result.status === 401) {
      revisionRef.current += 1;
      expirationHandledRef.current = false;
      setCsrfToken(null);
      setState({ status: "anonymous", session: null, message: null });
      router.replace("/login");
    }
    return result;
  }, [router, state]);

  const completePasswordChange = useCallback((): void => {
    revisionRef.current += 1;
    expirationHandledRef.current = false;
    setCsrfToken(null);
    setState({
      status: "anonymous",
      session: null,
      message: AUTH_MESSAGES.passwordChanged,
    });
    router.replace("/login");
  }, [router]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status: state.status,
      session: state.session,
      sessionMessage: state.message,
      login,
      logout,
      completePasswordChange,
    }),
    [state, login, logout, completePasswordChange],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error("useAuth debe usarse dentro de <AuthProvider>.");
  }
  return context;
}
