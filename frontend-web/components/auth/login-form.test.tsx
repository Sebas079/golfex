import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/components/auth/auth-provider";
import { LoginForm } from "@/components/auth/login-form";
import {
  loginWeb,
  refreshWebSession,
  type ApiResult,
} from "@/lib/api/client";
import type { WebSessionResponse } from "@/lib/api/schemas";
import { notifySessionExpired } from "@/lib/api/session";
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
const refreshMock = vi.mocked(refreshWebSession);

const SESSION: WebSessionResponse = {
  user: {
    id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
    username: "admin",
    display_name: "Admin General",
    role: "admin",
    must_change_password: false,
  },
  access_token_expires_at: "2026-12-27T12:15:00.000Z",
  absolute_expires_at: "2027-01-03T12:00:00.000Z",
  csrf_token: "csrf-123",
};

const ANONYMOUS: ApiResult<WebSessionResponse> = {
  ok: false,
  status: 401,
  problem: { code: "refresh_token_invalid" },
};

async function renderLogin(): Promise<void> {
  render(
    <AuthProvider>
      <LoginForm />
    </AuthProvider>,
  );
  await waitFor(() => expect(refreshMock).toHaveBeenCalledTimes(1));
  await act(async () => {
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.resetAllMocks();
  replaceMock.mockReset();
  refreshMock.mockResolvedValue(ANONYMOUS);
});

describe("LoginForm", () => {
  it("muestra los campos vacios como errores sin llamar a la API", async () => {
    const user = userEvent.setup();
    await renderLogin();

    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    expect(await screen.findByText("Ingresá tu usuario.")).toBeInTheDocument();
    expect(screen.getByText("Ingresá tu contraseña.")).toBeInTheDocument();
    expect(loginMock).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Usuario")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });

  it("inicia sesion, redirige al portal y limpia la contrasena", async () => {
    loginMock.mockResolvedValue({ ok: true, status: 200, data: SESSION });
    const user = userEvent.setup();
    await renderLogin();

    await user.type(screen.getByLabelText("Usuario"), "  admin  ");
    await user.type(screen.getByLabelText("Contraseña"), "Clave#1234");
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    await waitFor(() =>
      expect(loginMock).toHaveBeenCalledWith({
        username: "admin",
        password: "Clave#1234",
      }),
    );
    expect(replaceMock).toHaveBeenCalledWith("/users");
    expect(await screen.findByText("Sesión iniciada")).toBeInTheDocument();
    expect(screen.getByText("Redirigiendo al portal…")).toBeInTheDocument();
    expect(screen.getByLabelText("Contraseña")).toHaveValue("");
  });

  it("redirige al deposito cuando el rol es operador", async () => {
    loginMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: {
        ...SESSION,
        user: {
          ...SESSION.user,
          username: "operador1",
          display_name: "Operador Uno",
          role: "operador",
        },
      },
    });
    const user = userEvent.setup();
    await renderLogin();

    await user.type(screen.getByLabelText("Usuario"), "operador1");
    await user.type(screen.getByLabelText("Contraseña"), "Clave#1234");
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/scan"));
    expect(await screen.findByText("Sesión iniciada")).toBeInTheDocument();
  });

  it.each([
    "El usuario no existe.",
    "La cuenta está inactiva.",
    "La cuenta está bloqueada temporalmente.",
  ])(
    "muestra el mensaje generico aunque el backend detalle: %s",
    async (detail) => {
      loginMock.mockResolvedValue({
        ok: false,
        status: 401,
        problem: { code: "invalid_credentials", detail },
      });
      const user = userEvent.setup();
      await renderLogin();

      await user.type(screen.getByLabelText("Usuario"), "operador");
      await user.type(screen.getByLabelText("Contraseña"), "incorrecta");
      await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

      expect(
        await screen.findByText(AUTH_MESSAGES.invalidCredentials),
      ).toBeInTheDocument();
      expect(screen.queryByText(detail)).not.toBeInTheDocument();
      expect(screen.queryByText("Sesión iniciada")).not.toBeInTheDocument();
      expect(replaceMock).not.toHaveBeenCalledWith("/users");
      expect(screen.getByText(AUTH_MESSAGES.lockoutHint)).toBeInTheDocument();
    },
  );

  it("avisa el bloqueo temporal y el limite de intentos", async () => {
    loginMock.mockResolvedValue({
      ok: false,
      status: 429,
      problem: {
        code: "rate_limited",
        title: "Demasiados intentos",
        detail: "Se excedió el límite de intentos.",
      },
    });
    const user = userEvent.setup();
    await renderLogin();

    await user.type(screen.getByLabelText("Usuario"), "admin");
    await user.type(screen.getByLabelText("Contraseña"), "Clave#1234");
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    expect(await screen.findByText("Demasiados intentos")).toBeInTheDocument();
    expect(
      screen.getByText(AUTH_MESSAGES.rateLimited),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(AUTH_MESSAGES.invalidCredentials),
    ).not.toBeInTheDocument();
  });

  it("muestra el error de CSRF sin redirigir", async () => {
    loginMock.mockResolvedValue({
      ok: false,
      status: 403,
      problem: {
        code: "csrf_invalid",
        detail:
          "La operación requiere un token CSRF válido para la sesión actual.",
      },
    });
    const user = userEvent.setup();
    await renderLogin();

    await user.type(screen.getByLabelText("Usuario"), "admin");
    await user.type(screen.getByLabelText("Contraseña"), "Clave#1234");
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    expect(
      await screen.findByText("Token de seguridad inválido"),
    ).toBeInTheDocument();
    expect(screen.getByText(AUTH_MESSAGES.csrfInvalid)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalledWith("/users");
  });

  it("bloquea el formulario mientras envia el login", async () => {
    let resolveLogin: ((value: ApiResult<WebSessionResponse>) => void) | undefined;
    loginMock.mockImplementation(
      () =>
        new Promise<ApiResult<WebSessionResponse>>((resolve) => {
          resolveLogin = resolve;
        }),
    );
    const user = userEvent.setup();
    await renderLogin();

    await user.type(screen.getByLabelText("Usuario"), "admin");
    await user.type(screen.getByLabelText("Contraseña"), "Clave#1234");
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    const pendingButton = await screen.findByRole("button", {
      name: "Ingresando…",
    });
    expect(pendingButton).toBeDisabled();
    expect(screen.getByLabelText("Usuario")).toBeDisabled();

    resolveLogin?.({ ok: true, status: 200, data: SESSION });
    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/users"));
    expect(await screen.findByText("Sesión iniciada")).toBeInTheDocument();
  });

  it("avisa cuando la sesion anterior vencio o fue revocada", async () => {
    await renderLogin();

    act(() => {
      notifySessionExpired();
    });

    expect(await screen.findByText("Sesión finalizada")).toBeInTheDocument();
    expect(
      screen.getByText(AUTH_MESSAGES.sessionExpired),
    ).toBeInTheDocument();
    expect(replaceMock).toHaveBeenCalledWith("/login");
  });
});
