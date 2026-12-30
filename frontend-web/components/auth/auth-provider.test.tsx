import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider, useAuth } from "@/components/auth/auth-provider";
import {
  loginWeb,
  logoutWeb,
  refreshWebSession,
  type ApiResult,
} from "@/lib/api/client";
import type { UserRole, WebSessionResponse } from "@/lib/api/schemas";
import {
  getCsrfToken,
  notifySessionExpired,
  setCsrfToken,
} from "@/lib/api/session";
import { AUTH_MESSAGES } from "@/lib/auth/messages";

const replaceMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: replaceMock }),
}));

vi.mock("@/lib/api/client", () => ({
  loginWeb: vi.fn(),
  logoutWeb: vi.fn(),
  refreshWebSession: vi.fn(),
}));

const loginMock = vi.mocked(loginWeb);
const logoutMock = vi.mocked(logoutWeb);
const refreshMock = vi.mocked(refreshWebSession);

const NOW = new Date("2026-12-27T12:00:00.000Z");

function makeSession(options: {
  user?: string;
  role?: UserRole;
  accessInMs: number;
  absoluteInMs: number;
  csrf?: string;
}): WebSessionResponse {
  const basis = Date.now();
  return {
    user: {
      id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
      username: options.user ?? "admin",
      display_name: "Admin General",
      role: options.role ?? "admin",
      must_change_password: false,
    },
    access_token_expires_at: new Date(basis + options.accessInMs).toISOString(),
    absolute_expires_at: new Date(basis + options.absoluteInMs).toISOString(),
    csrf_token: options.csrf ?? "csrf-123",
  };
}

function ok<T>(data: T): ApiResult<T> {
  return { ok: true, status: 200, data };
}

function Probe() {
  const auth = useAuth();
  return (
    <div>
      <span data-testid="status">{auth.status}</span>
      <span data-testid="user">{auth.session?.user.username ?? ""}</span>
      <span data-testid="message">{auth.sessionMessage ?? ""}</span>
      <button
        type="button"
        onClick={() => {
          void auth.logout();
        }}
      >
        Cerrar sesion
      </button>
    </div>
  );
}

async function flush(): Promise<void> {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.resetAllMocks();
  replaceMock.mockReset();
  setCsrfToken(null);
});

afterEach(() => {
  vi.useRealTimers();
  setCsrfToken(null);
});

describe("AuthProvider", () => {
  it("restaura la sesion con la cookie de renovacion al recargar", async () => {
    refreshMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 7 * 86_400_000 })),
    );
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    expect(screen.getByTestId("status")).toHaveTextContent("loading");
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(screen.getByTestId("user")).toHaveTextContent("admin");
    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(replaceMock).not.toHaveBeenCalled();
  });

  it("queda anonimo sin aviso si no hay sesion renovable", async () => {
    refreshMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: { code: "refresh_token_invalid" },
    });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(screen.getByTestId("message")).toHaveTextContent("");
    expect(replaceMock).not.toHaveBeenCalled();
  });

  it("renueva automaticamente antes de que venza el access token", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    refreshMock
      .mockResolvedValueOnce(
        ok(
          makeSession({
            user: "operador1",
            accessInMs: 100_000,
            absoluteInMs: 3_600_000,
          }),
        ),
      )
      .mockResolvedValueOnce(
        ok(
          makeSession({
            user: "admin2",
            accessInMs: 15 * 60_000,
            absoluteInMs: 3_600_000,
          }),
        ),
      );
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await flush();
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(screen.getByTestId("user")).toHaveTextContent("operador1");
    expect(refreshMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(49_000);
    });
    expect(refreshMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_000);
    });
    expect(refreshMock).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("user")).toHaveTextContent("admin2");
  });

  it("no renueva mas alla de la vigencia absoluta y fuerza re-login", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    refreshMock.mockResolvedValue(
      ok(
        makeSession({
          accessInMs: 2 * 3_600_000,
          absoluteInMs: 3_600_000,
        }),
      ),
    );
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await flush();
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(refreshMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(3_600_000);
    });

    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("message")).toHaveTextContent(
      AUTH_MESSAGES.sessionExpired,
    );
    expect(replaceMock).toHaveBeenCalledWith("/login");
  });

  it("fuerza re-login cuando la renovacion es rechazada por sesion revocada", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    setCsrfToken("csrf-1");
    refreshMock
      .mockResolvedValueOnce(
        ok(
          makeSession({
            accessInMs: 100_000,
            absoluteInMs: 3_600_000,
          }),
        ),
      )
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        problem: { code: "refresh_token_invalid" },
      });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await flush();
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(50_000);
    });

    expect(refreshMock).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("message")).toHaveTextContent(
      AUTH_MESSAGES.sessionExpired,
    );
    expect(replaceMock).toHaveBeenCalledWith("/login");
    expect(getCsrfToken()).toBeNull();
  });

  it("reintenta la renovacion ante un error transitorio", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    refreshMock
      .mockResolvedValueOnce(
        ok(
          makeSession({
            user: "operador1",
            accessInMs: 100_000,
            absoluteInMs: 3_600_000,
          }),
        ),
      )
      .mockResolvedValueOnce({
        ok: false,
        status: 500,
        problem: { code: "internal_error" },
      })
      .mockResolvedValueOnce(
        ok(
          makeSession({
            user: "admin2",
            accessInMs: 15 * 60_000,
            absoluteInMs: 3_600_000,
          }),
        ),
      );
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await flush();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(50_000);
    });
    expect(refreshMock).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(screen.getByTestId("user")).toHaveTextContent("operador1");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000);
    });
    expect(refreshMock).toHaveBeenCalledTimes(3);
    expect(screen.getByTestId("user")).toHaveTextContent("admin2");
  });

  it("logout limpia el estado, redirige al login y borra el CSRF en memoria", async () => {
    setCsrfToken("csrf-1");
    refreshMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 86_400_000 })),
    );
    logoutMock.mockResolvedValue(ok(null));
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesion" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(replaceMock).toHaveBeenCalledWith("/login");
    expect(getCsrfToken()).toBeNull();
    expect(screen.getByTestId("user")).toHaveTextContent("");
  });

  it("logout con 401 igualmente vuelve al login", async () => {
    refreshMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 86_400_000 })),
    );
    logoutMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: { code: "unauthorized" },
    });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesion" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(replaceMock).toHaveBeenCalledWith("/login");
  });

  it("renueva antes de cerrar sesion si el access token ya vencio", async () => {
    setCsrfToken("csrf-old");
    refreshMock
      .mockResolvedValueOnce(
        ok(
          makeSession({
            accessInMs: -1_000,
            absoluteInMs: 3_600_000,
            csrf: "csrf-old",
          }),
        ),
      )
      .mockResolvedValueOnce(
        ok(
          makeSession({
            accessInMs: 15 * 60_000,
            absoluteInMs: 3_600_000,
            csrf: "csrf-rotado",
          }),
        ),
      );
    logoutMock.mockResolvedValue(ok(null));
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesion" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(refreshMock).toHaveBeenCalledTimes(2);
    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(replaceMock).toHaveBeenCalledWith("/login");
    expect(getCsrfToken()).toBeNull();
  });

  it("cierra sesion aunque la renovacion previa al logout sea rechazada", async () => {
    setCsrfToken("csrf-old");
    refreshMock
      .mockResolvedValueOnce(
        ok(makeSession({ accessInMs: -1_000, absoluteInMs: 3_600_000 })),
      )
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        problem: { code: "refresh_token_invalid" },
      });
    logoutMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: { code: "unauthorized" },
    });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesion" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(refreshMock).toHaveBeenCalledTimes(2);
    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(replaceMock).toHaveBeenCalledWith("/login");
    expect(getCsrfToken()).toBeNull();
  });

  it("mantiene la sesion si el logout falla por permisos", async () => {
    refreshMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 86_400_000 })),
    );
    logoutMock.mockResolvedValue({
      ok: false,
      status: 403,
      problem: { code: "csrf_invalid" },
    });
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesion" }));

    await waitFor(() => expect(logoutMock).toHaveBeenCalledTimes(1));
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(replaceMock).not.toHaveBeenCalledWith("/login");
  });

  it("una notificacion de sesion vencida fuerza un unico re-login", async () => {
    setCsrfToken("csrf-1");
    refreshMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 86_400_000 })),
    );
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    act(() => {
      notifySessionExpired();
      notifySessionExpired();
    });

    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("message")).toHaveTextContent(
      AUTH_MESSAGES.sessionExpired,
    );
    expect(replaceMock).toHaveBeenCalledTimes(1);
    expect(replaceMock).toHaveBeenCalledWith("/login");
    expect(getCsrfToken()).toBeNull();
  });

  it("expone el login del proveedor para el formulario", async () => {
    refreshMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: null,
    });
    loginMock.mockResolvedValue(
      ok(makeSession({ accessInMs: 15 * 60_000, absoluteInMs: 86_400_000 })),
    );

    function LoginButton() {
      const auth = useAuth();
      return (
        <button
          type="button"
          onClick={() => {
            void auth.login("admin", "Clave#1234");
          }}
        >
          Ingresar
        </button>
      );
    }

    render(
      <AuthProvider>
        <LoginButton />
        <Probe />
      </AuthProvider>,
    );
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(loginMock).toHaveBeenCalledWith({
      username: "admin",
      password: "Clave#1234",
    });
    expect(replaceMock).toHaveBeenCalledWith("/users");
  });

  it("redirige a /scan cuando el usuario autenticado es operador", async () => {
    refreshMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: null,
    });
    loginMock.mockResolvedValue(
      ok(
        makeSession({
          user: "operador1",
          role: "operador",
          accessInMs: 15 * 60_000,
          absoluteInMs: 86_400_000,
        }),
      ),
    );

    function LoginButton() {
      const auth = useAuth();
      return (
        <button
          type="button"
          onClick={() => {
            void auth.login("operador1", "Clave#1234");
          }}
        >
          Ingresar
        </button>
      );
    }

    render(
      <AuthProvider>
        <LoginButton />
        <Probe />
      </AuthProvider>,
    );
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(replaceMock).toHaveBeenCalledWith("/scan");
  });

  it("useAuth falla fuera del AuthProvider", () => {
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => undefined);
    try {
      expect(() => render(<Probe />)).toThrow(
        "useAuth debe usarse dentro de <AuthProvider>.",
      );
    } finally {
      consoleError.mockRestore();
    }
  });
});
