import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ScanForm } from "@/components/reception/scan-form";
import { scanReception } from "@/lib/api/client";
import type { ReceptionResponse } from "@/lib/api/schemas";
import type { Problem } from "@/lib/http/problem";

vi.mock("@/lib/api/client", () => ({
  scanReception: vi.fn(),
}));

const scanMock = vi.mocked(scanReception);

const USER = {
  id: "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
  display_name: "Operador Deposito",
};

const CLIENT = {
  id: "9b8c7d6e-5f40-4a3b-9c2d-1e0f9a8b7c6d",
  name: "Mercado Libre",
  external_id: "ML-SENDER-99887",
  client_kind: "regular" as const,
  created_at: "2026-10-20T09:00:00.000Z",
};

const PACKAGE = {
  id: "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607",
  tracking_code: "4212345678",
  ml_id: "4212345678",
  status: "received" as const,
  client_id: CLIENT.id,
  is_external: false,
  created_at: "2026-10-31T13:04:11.482Z",
};

const RECEPTION: ReceptionResponse = {
  id: "7d1f3c9a-1b2c-4f5e-8a9b-0c1d2e3f4a5b",
  package: PACKAGE,
  client: CLIENT,
  is_external: false,
  source: "qr",
  occurred_at: "2026-10-31T13:04:11.480Z",
  created_at: "2026-10-31T13:04:11.482Z",
  duplicate_confirmed: false,
  previous_reception_id: null,
  registered_by: USER,
};

const DUPLICATE_PROBLEM: Problem = {
  title: "El paquete ya fue ingresado",
  status: 409,
  detail: "El paquete 4212345678 ya tiene un ingreso registrado.",
  code: "duplicate_package",
  correlation_id: "corr-409",
  requires_confirmation: true,
  previous_reception: {
    id: "r-anterior",
    source: "qr",
    occurred_at: "2026-10-31T13:04:11.480Z",
    created_at: "2026-10-31T13:04:11.482Z",
    duplicate_confirmed: false,
    previous_reception_id: null,
    registered_by: {
      id: "u-anterior",
      display_name: "Operador Anterior",
    },
  },
};

function typeQr(value: string): void {
  fireEvent.change(screen.getByLabelText("Contenido del QR"), {
    target: { value },
  });
}

beforeEach(() => {
  scanMock.mockReset();
});

describe("ScanForm", () => {
  it("bloquea el envio mientras el QR esta vacio", () => {
    render(<ScanForm />);

    expect(
      screen.getByRole("button", { name: "Registrar ingreso" }),
    ).toBeDisabled();
  });

  it("muestra el motivo de un QR invalido sin llamar a la API", async () => {
    const user = userEvent.setup();
    render(<ScanForm />);

    typeQr("sender_id: ML-1");
    await user.click(screen.getByRole("button", { name: "Registrar ingreso" }));

    expect(
      await screen.findByText(/no contiene un identificador de paquete/i),
    ).toBeInTheDocument();
    expect(scanMock).not.toHaveBeenCalled();
  });

  it("registra un QR valido y muestra la confirmacion", async () => {
    const user = userEvent.setup();
    scanMock.mockResolvedValue({ ok: true, status: 201, data: RECEPTION });
    render(<ScanForm />);

    typeQr('{"id":"4212345678","sender_id":"ML-SENDER-99887"}');
    await user.click(screen.getByRole("button", { name: "Registrar ingreso" }));

    expect(await screen.findByText("Ingreso registrado")).toBeInTheDocument();
    expect(screen.getByText("4212345678")).toBeInTheDocument();
    expect(
      screen.getByText("Mercado Libre · Cliente regular"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Contenido del QR")).toHaveValue("");
    expect(scanMock).toHaveBeenCalledWith({
      id: "4212345678",
      sender_id: "ML-SENDER-99887",
      hash_code: null,
      security_digit: null,
    });
  });

  it("abre el modal de duplicado y confirma el reingreso", async () => {
    const user = userEvent.setup();
    scanMock
      .mockResolvedValueOnce({
        ok: false,
        status: 409,
        problem: DUPLICATE_PROBLEM,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        data: { ...RECEPTION, duplicate_confirmed: true },
      });
    render(<ScanForm />);

    typeQr('{"id":"4212345678"}');
    await user.click(screen.getByRole("button", { name: "Registrar ingreso" }));

    expect(
      await screen.findByText("El paquete ya fue ingresado"),
    ).toBeInTheDocument();
    expect(screen.getByText("Operador Anterior")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Ingresar igual" }));

    await waitFor(() => expect(scanMock).toHaveBeenCalledTimes(2));
    expect(scanMock).toHaveBeenLastCalledWith(
      expect.objectContaining({ confirm_duplicate: true }),
    );
    expect(await screen.findByText("Reingreso registrado")).toBeInTheDocument();
  });

  it("rechaza el duplicado sin escribir nada", async () => {
    const user = userEvent.setup();
    scanMock.mockResolvedValue({
      ok: false,
      status: 409,
      problem: DUPLICATE_PROBLEM,
    });
    render(<ScanForm />);

    typeQr('{"id":"4212345678"}');
    await user.click(screen.getByRole("button", { name: "Registrar ingreso" }));
    await screen.findByText("El paquete ya fue ingresado");

    await user.click(screen.getByRole("button", { name: "Rechazar" }));

    await waitFor(() =>
      expect(
        screen.queryByText("El paquete ya fue ingresado"),
      ).not.toBeInTheDocument(),
    );
    expect(scanMock).toHaveBeenCalledTimes(1);
  });

  it("muestra el mensaje y la correlacion de un error de autenticacion", async () => {
    const user = userEvent.setup();
    scanMock.mockResolvedValue({
      ok: false,
      status: 401,
      problem: {
        title: "No autenticado",
        detail: "Se requiere un token de acceso valido.",
        correlation_id: "corr-401",
      },
    });
    render(<ScanForm />);

    typeQr('{"id":"4212345678"}');
    await user.click(screen.getByRole("button", { name: "Registrar ingreso" }));

    expect(
      await screen.findByText("Se requiere un token de acceso valido."),
    ).toBeInTheDocument();
    expect(screen.getByText(/corr-401/i)).toBeInTheDocument();
  });
});
