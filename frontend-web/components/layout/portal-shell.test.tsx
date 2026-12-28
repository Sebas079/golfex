import type { AnchorHTMLAttributes, ReactNode } from "react";

import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/components/auth/auth-provider";
import { PortalShell } from "@/components/layout/portal-shell";
import {
  logoutWeb,
  refreshWebSession,
  type ApiResult,
} from "@/lib/api/client";
import type { WebSessionResponse } from "@/lib/api/schemas";
import { AUTH_MESSAGES } from "@/lib/auth/messages";

const replaceMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: replaceMock }),
  usePathname: () => "/scan",
}));

vi.mock("next/image", () => ({
  default: () => null,
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: AnchorHTMLAttributes<HTMLAnchorElement> & {
    href: string;
    children?: ReactNode;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("@/lib/api/client", () => ({
  loginWeb: vi.fn(),
  logoutWeb: vi.fn(),
  refreshWebSession: vi.fn(),
}));

const logoutMock = vi.mocked(logoutWeb);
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

const OPERADOR_SESSION: WebSessionResponse = {
  ...SESSION,
  user: { ...SESSION.user, username: "operador", role: "operador" },
};

function renderShell(
  children: ReactNode = <p>Contenido del portal</p>,
  allowedRoles?: readonly ("operador" | "supervisor" | "repartidor" | "admin")[],
) {
  return render(
    <AuthProvider>
      <PortalShell allowedRoles={allowedRoles}>{children}</PortalShell>
    </AuthProvider>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  replaceMock.mockReset();
});

describe("PortalShell", () => {
  it("muestra el estado de verificacion mientras restaura la sesion", async () => {
    let resolveRefresh: ((value: ApiResult<WebSessionResponse>) => void) | undefined;
    refreshMock.mockImplementation(
      () =>
        new Promise<ApiResult<WebSessionResponse>>((resolve) => {
          resolveRefresh = resolve;
        }),
    );
    renderShell();

    expect(screen.getByRole("status")).toHaveTextContent(
      "Verificando sesión…",
    );
    expect(screen.queryByText("Contenido del portal")).not.toBeInTheDocument();

    resolveRefresh?.({ ok: true, status: 200, data: SESSION });
    expect(
      await screen.findByText("Contenido del portal"),
    ).toBeInTheDocument();
  });

  it("muestra navegacion de deposito, usuario y cierre de sesion para operador", async () => {
    refreshMock.mockResolvedValue({ ok: true, status: 200, data: OPERADOR_SESSION });
    renderShell();

    expect(
      await screen.findByText("Contenido del portal"),
    ).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Principal" });
    expect(within(nav).getByRole("link", { name: "Escanear" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(nav).getByRole("link", { name: "Carga manual" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Paquetes" })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Usuarios" })).not.toBeInTheDocument();
    expect(screen.getByText("Admin General")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Cerrar sesión" }),
    ).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
  });

  it("muestra solo Usuarios en la navegacion para admin (T-020)", async () => {
    refreshMock.mockResolvedValue({ ok: true, status: 200, data: SESSION });
    renderShell();

    expect(
      await screen.findByText("Contenido del portal"),
    ).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Principal" });
    expect(within(nav).getByRole("link", { name: "Usuarios" })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Escanear" })).not.toBeInTheDocument();
  });

  it("oculta el contenido cuando el rol no esta permitido (T-020)", async () => {
    refreshMock.mockResolvedValue({ ok: true, status: 200, data: OPERADOR_SESSION });
    renderShell(<p>Contenido del portal</p>, ["admin"]);

    expect(
      await screen.findByText("Acceso denegado"),
    ).toBeInTheDocument();
    expect(screen.getByText(AUTH_MESSAGES.forbidden)).toBeInTheDocument();
    expect(screen.queryByText("Contenido del portal")).not.toBeInTheDocument();
  });

  it("redirige al cambio de contraseña cuando hay cambio pendiente (T-018)", async () => {
    refreshMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: {
        ...OPERADOR_SESSION,
        user: { ...OPERADOR_SESSION.user, must_change_password: true },
      },
    });
    renderShell();

    await waitFor(() =>
      expect(replaceMock).toHaveBeenCalledWith("/change-password"),
    );
    expect(screen.queryByText("Contenido del portal")).not.toBeInTheDocument();
  });

  it("redirige al login cuando no hay sesion", async () => {
    refreshMock.mockResolvedValue(ANONYMOUS);
    renderShell();

    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/login"));
    expect(screen.queryByText("Contenido del portal")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Redirigiendo al inicio de sesión…",
    );
  });

  it("cierra sesion y vuelve al login tras un logout exitoso", async () => {
    refreshMock.mockResolvedValue({ ok: true, status: 200, data: SESSION });
    logoutMock.mockResolvedValue({ ok: true, status: 204, data: null });
    const user = userEvent.setup();
    renderShell();

    await screen.findByText("Contenido del portal");
    await user.click(screen.getByRole("button", { name: "Cerrar sesión" }));

    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/login"));
    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Contenido del portal")).not.toBeInTheDocument();
  });

  it("muestra el error de cierre de sesion sin descartar la sesion", async () => {
    refreshMock.mockResolvedValue({ ok: true, status: 200, data: SESSION });
    logoutMock.mockResolvedValue({
      ok: false,
      status: 403,
      problem: { code: "csrf_invalid" },
    });
    const user = userEvent.setup();
    renderShell();

    await screen.findByText("Contenido del portal");
    await user.click(screen.getByRole("button", { name: "Cerrar sesión" }));

    expect(
      await screen.findByText("No se pudo cerrar sesión"),
    ).toBeInTheDocument();
    expect(screen.getByText(AUTH_MESSAGES.csrfInvalid)).toBeInTheDocument();
    expect(screen.getByText("Contenido del portal")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Cerrar sesión" }),
    ).not.toBeDisabled();
    expect(replaceMock).not.toHaveBeenCalledWith("/login");
  });
});
