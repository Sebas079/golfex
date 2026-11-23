import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ManualForm } from "@/components/reception/manual-form";
import { createManualReception, searchClients } from "@/lib/api/client";
import type { ClientRead, ReceptionResponse } from "@/lib/api/schemas";

vi.mock("@/lib/api/client", () => ({
  createManualReception: vi.fn(),
  searchClients: vi.fn(),
}));

const createMock = vi.mocked(createManualReception);
const searchMock = vi.mocked(searchClients);

type User = ReturnType<typeof userEvent.setup>;

const EXTERNAL_CLIENT: ClientRead = {
  id: "c-1",
  name: "Distribuidora Sur",
  external_id: "EXT-4471",
  client_kind: "external",
  created_at: "2026-10-31T13:00:00.000Z",
};

const MANUAL_RECEPTION: ReceptionResponse = {
  id: "r-2",
  package: {
    id: "p-2",
    tracking_code: "GF-2026-000123",
    ml_id: null,
    status: "received",
    client_id: EXTERNAL_CLIENT.id,
    is_external: true,
    created_at: "2026-11-08T12:00:00.000Z",
  },
  client: EXTERNAL_CLIENT,
  is_external: true,
  source: "manual",
  occurred_at: "2026-11-08T12:00:00.000Z",
  created_at: "2026-11-08T12:00:00.000Z",
  duplicate_confirmed: false,
  previous_reception_id: null,
  registered_by: { id: "u-1", display_name: "Operador Deposito" },
};

async function fillRequired(user: User): Promise<void> {
  await user.type(
    screen.getByLabelText(/codigo de seguimiento/i),
    "GF-2026-000123",
  );
  await user.type(
    screen.getByLabelText(/nombre del cliente/i),
    "Distribuidora Sur",
  );
  await user.type(screen.getByLabelText(/destinatario/i), "Maria Lopez");
  await user.type(
    screen.getByLabelText(/direccion/i),
    "Av. Rivadavia 1234",
  );
  await user.type(screen.getByLabelText(/^telefono/i), "1144556677");
}

function submitButton(): HTMLElement {
  return screen.getByRole("button", { name: "Registrar ingreso" });
}

beforeEach(() => {
  createMock.mockReset();
  searchMock.mockReset();
});

describe("ManualForm", () => {
  it("bloquea el envio y muestra los campos obligatorios vacios", async () => {
    const user = userEvent.setup();
    render(<ManualForm />);

    await user.click(submitButton());

    expect(
      await screen.findByText("Codigo de seguimiento es obligatorio."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Nombre del cliente es obligatorio."),
    ).toBeInTheDocument();
    expect(screen.getByText("Destinatario es obligatorio.")).toBeInTheDocument();
    expect(screen.getByText("Direccion es obligatorio.")).toBeInTheDocument();
    expect(screen.getByText("Telefono es obligatorio.")).toBeInTheDocument();
    expect(createMock).not.toHaveBeenCalled();
  });

  it("valida el largo maximo del codigo de seguimiento", async () => {
    const user = userEvent.setup();
    render(<ManualForm />);

    await fillRequired(user);
    const tracking = screen.getByLabelText(/codigo de seguimiento/i);
    await user.clear(tracking);
    await user.type(tracking, "A".repeat(65));
    await user.click(submitButton());

    expect(
      await screen.findByText(
        "Codigo de seguimiento no puede superar 64 caracteres.",
      ),
    ).toBeInTheDocument();
    expect(createMock).not.toHaveBeenCalled();
  });

  it("valida los numeros opcionales fuera de rango", async () => {
    const user = userEvent.setup();
    render(<ManualForm />);

    await fillRequired(user);
    await user.type(screen.getByLabelText(/peso/i), "0");
    await user.type(screen.getByLabelText(/largo/i), "0");
    await user.click(submitButton());

    expect(
      await screen.findByText("Peso debe ser al menos 1."),
    ).toBeInTheDocument();
    expect(screen.getByText("Largo debe ser mayor que 0.")).toBeInTheDocument();
    expect(createMock).not.toHaveBeenCalled();
  });

  it("registra la carga manual y muestra la confirmacion", async () => {
    const user = userEvent.setup();
    createMock.mockResolvedValue({
      ok: true,
      status: 201,
      data: MANUAL_RECEPTION,
    });
    render(<ManualForm />);

    await fillRequired(user);
    await user.type(screen.getByLabelText(/peso/i), "2500");
    await user.click(submitButton());

    expect(
      await screen.findByText("Ingreso registrado"),
    ).toBeInTheDocument();
    expect(screen.getByText("GF-2026-000123")).toBeInTheDocument();
    expect(screen.getByText(/carga manual/i)).toBeInTheDocument();
    expect(createMock).toHaveBeenCalledWith({
      tracking_code: "GF-2026-000123",
      client_name: "Distribuidora Sur",
      client_external_id: null,
      recipient_name: "Maria Lopez",
      address: "Av. Rivadavia 1234",
      phone: "1144556677",
      weight_grams: 2500,
      length_cm: null,
      width_cm: null,
      height_cm: null,
      description: null,
    });
  });

  it("informa el conflicto de codigo duplicado", async () => {
    const user = userEvent.setup();
    createMock.mockResolvedValue({
      ok: false,
      status: 409,
      problem: {
        title: "Codigo de seguimiento duplicado",
        detail: "Ya existe un paquete con el codigo GF-2026-000123.",
        code: "duplicate_tracking_code",
        correlation_id: "corr-409",
      },
    });
    render(<ManualForm />);

    await fillRequired(user);
    await user.click(submitButton());

    expect(
      await screen.findByText(
        "Ya existe un paquete con el codigo GF-2026-000123.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(/corr-409/i)).toBeInTheDocument();
  });

  it("muestra el error cuando no hay conexion con la API", async () => {
    const user = userEvent.setup();
    createMock.mockResolvedValue({ ok: false, status: 0, problem: null });
    render(<ManualForm />);

    await fillRequired(user);
    await user.click(submitButton());

    expect(
      await screen.findByText("Ocurrio un error inesperado."),
    ).toBeInTheDocument();
  });

  it("completa nombre e ID al elegir un cliente de la busqueda", async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: { items: [EXTERNAL_CLIENT], page: 1, page_size: 5, total: 1 },
    });
    render(<ManualForm />);

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");
    const useButton = await screen.findByRole(
      "button",
      { name: "Usar" },
      { timeout: 3000 },
    );
    await user.click(useButton);

    expect(screen.getByLabelText(/nombre del cliente/i)).toHaveValue(
      "Distribuidora Sur",
    );
    expect(screen.getByLabelText(/id de cliente/i)).toHaveValue("EXT-4471");
  });

  it("limpia el cliente al quitarlo", async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: { items: [EXTERNAL_CLIENT], page: 1, page_size: 5, total: 1 },
    });
    render(<ManualForm />);

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");
    await user.click(
      await screen.findByRole("button", { name: "Usar" }, { timeout: 3000 }),
    );
    await user.click(screen.getByRole("button", { name: "Quitar" }));

    expect(screen.getByLabelText(/nombre del cliente/i)).toHaveValue("");
    expect(screen.getByLabelText(/id de cliente/i)).toHaveValue("");
  });
});
