import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { changeOwnPassword } from "@/lib/api/client";

const completeMock = vi.hoisted(() => vi.fn());

vi.mock("@/components/auth/auth-provider", () => ({
  useAuth: () => ({ completePasswordChange: completeMock }),
}));

vi.mock("@/lib/api/client", () => ({
  changeOwnPassword: vi.fn(),
}));

const changeMock = vi.mocked(changeOwnPassword);

beforeEach(() => {
  vi.resetAllMocks();
  completeMock.mockReset();
});

async function fillAndSubmit(
  user: ReturnType<typeof userEvent.setup>,
  current: string,
  next: string,
  confirm: string,
): Promise<void> {
  await user.type(screen.getByLabelText("Contraseña actual"), current);
  await user.type(screen.getByLabelText("Nueva contraseña"), next);
  await user.type(screen.getByLabelText("Confirmar nueva contraseña"), confirm);
  await user.click(screen.getByRole("button", { name: "Cambiar contraseña" }));
}

describe("ChangePasswordForm (SPEC-006 T-018)", () => {
  it("muestra errores de validación sin llamar a la API", async () => {
    const user = userEvent.setup();
    render(<ChangePasswordForm />);

    await fillAndSubmit(user, "Clave Segura#1", "débil", "otra");

    expect(changeMock).not.toHaveBeenCalled();
    expect(
      screen.getByText(
        "La contraseña debe tener entre 12 y 128 caracteres y contener minúscula, mayúscula, dígito y carácter especial.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Las contraseñas no coinciden.")).toBeInTheDocument();
    expect(completeMock).not.toHaveBeenCalled();
  });

  it("al completar el cambio cierra el estado de sesión local", async () => {
    changeMock.mockResolvedValue({ ok: true, status: 204, data: null });
    const user = userEvent.setup();
    render(<ChangePasswordForm />);

    await fillAndSubmit(
      user,
      "Clave Segura#1",
      "Nueva Clave#22",
      "Nueva Clave#22",
    );

    await waitFor(() => expect(changeMock).toHaveBeenCalledTimes(1));
    expect(changeMock).toHaveBeenCalledWith({
      current_password: "Clave Segura#1",
      new_password: "Nueva Clave#22",
    });
    await waitFor(() => expect(completeMock).toHaveBeenCalledTimes(1));
  });

  it("muestra el rechazo de política del servidor sin cerrar sesión", async () => {
    changeMock.mockResolvedValue({
      ok: false,
      status: 422,
      problem: {
        code: "password_policy_violation",
        title: "Contraseña débil",
        detail:
          "La contraseña debe tener entre 12 y 128 caracteres y contener minúscula, mayúscula, dígito y carácter especial.",
      },
    });
    const user = userEvent.setup();
    render(<ChangePasswordForm />);

    await fillAndSubmit(
      user,
      "Clave Segura#1",
      "Nueva Clave#22",
      "Nueva Clave#22",
    );

    expect(
      await screen.findByText(
        "La contraseña debe tener entre 12 y 128 caracteres y contener minúscula, mayúscula, dígito y carácter especial.",
      ),
    ).toBeInTheDocument();
    expect(completeMock).not.toHaveBeenCalled();
  });
});
