import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UsersAdmin } from "@/components/admin/users-admin";
import {
  createUser,
  deactivateUser,
  fetchUsers,
  resetUserPassword,
  type ApiResult,
} from "@/lib/api/client";
import type { UserPage, UserRead } from "@/lib/api/schemas";

vi.mock("@/components/auth/auth-provider", () => ({
  useAuth: () => ({
    session: {
      user: {
        id: "self-id",
        username: "admin",
        display_name: "Admin",
        role: "admin",
        must_change_password: false,
      },
    },
  }),
}));

vi.mock("@/lib/api/client", () => ({
  fetchUsers: vi.fn(),
  createUser: vi.fn(),
  updateUser: vi.fn(),
  activateUser: vi.fn(),
  deactivateUser: vi.fn(),
  unlockUser: vi.fn(),
  resetUserPassword: vi.fn(),
}));

const fetchMock = vi.mocked(fetchUsers);
const createMock = vi.mocked(createUser);
const deactivateMock = vi.mocked(deactivateUser);
const resetMock = vi.mocked(resetUserPassword);

const SELF: UserRead = {
  id: "self-id",
  username: "admin",
  display_name: "Admin General",
  role: "admin",
  is_active: true,
  must_change_password: false,
  is_locked: false,
  locked_until: null,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const OPERADOR: UserRead = {
  ...SELF,
  id: "op-id",
  username: "operador1",
  display_name: "Operador Uno",
  role: "operador",
  is_locked: true,
};

const PAGE: ApiResult<UserPage> = {
  ok: true,
  status: 200,
  data: { items: [SELF, OPERADOR], page: 1, page_size: 100, total: 2 },
};

beforeEach(() => {
  vi.resetAllMocks();
  fetchMock.mockResolvedValue(PAGE);
});

describe("UsersAdmin (SPEC-006 T-019)", () => {
  it("lista usuarios sin datos sensibles y protege la cuenta propia", async () => {
    render(<UsersAdmin />);

    expect(await screen.findByText("operador1")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Operador Uno")).toBeInTheDocument();
    expect(screen.getByText("Bloqueado")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("password_hash");
    // La propia cuenta no ofrece desactivar ni restablecer.
    const selfRow = screen.getByText("(tu cuenta)").closest("li") as HTMLElement;
    expect(within(selfRow).getByText("(tu cuenta)")).toBeInTheDocument();
    expect(
      within(selfRow).getByRole("button", { name: "Desactivar" }),
    ).toBeDisabled();
    expect(
      within(selfRow).queryByRole("button", { name: "Restablecer" }),
    ).not.toBeInTheDocument();
  });

  it("valida el alta en el formulario sin llamar a la API", async () => {
    const user = userEvent.setup();
    render(<UsersAdmin />);
    await screen.findByText("operador1");

    await user.type(screen.getByLabelText("Contraseña inicial"), "débil");
    await user.click(screen.getByRole("button", { name: "Crear usuario" }));

    expect(createMock).not.toHaveBeenCalled();
    expect(
      screen.getByText(
        "La contraseña debe tener entre 12 y 128 caracteres y contener minúscula, mayúscula, dígito y carácter especial.",
      ),
    ).toBeInTheDocument();
  });

  it("desactiva a otro usuario y recarga el listado", async () => {
    deactivateMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: { ...OPERADOR, is_active: false },
    });
    const user = userEvent.setup();
    render(<UsersAdmin />);
    await screen.findByText("operador1");

    const row = screen.getByText("operador1").closest("li") as HTMLElement;
    await user.click(within(row).getByRole("button", { name: "Desactivar" }));

    await waitFor(() => expect(deactivateMock).toHaveBeenCalledWith("op-id"));
    await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThan(1));
  });

  it("restablece con temporal y el servidor puede rechazarla", async () => {
    resetMock.mockResolvedValue({
      ok: false,
      status: 422,
      problem: {
        code: "password_policy_violation",
        title: "Contraseña débil",
        detail: "La contraseña temporal no cumple la política.",
      },
    });
    const user = userEvent.setup();
    render(<UsersAdmin />);
    await screen.findByText("operador1");

    const row = screen.getByText("operador1").closest("li") as HTMLElement;
    await user.type(
      within(row).getByLabelText(/Contraseña temporal/),
      "Temporal#123",
    );
    await user.click(within(row).getByRole("button", { name: "Restablecer" }));

    await waitFor(() =>
      expect(resetMock).toHaveBeenCalledWith("op-id", {
        temporary_password: "Temporal#123",
      }),
    );
    expect(
      await screen.findByText("La contraseña temporal no cumple la política."),
    ).toBeInTheDocument();
  });
});
