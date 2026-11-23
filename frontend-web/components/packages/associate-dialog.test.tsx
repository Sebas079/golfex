import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AssociateDialog } from "@/components/packages/associate-dialog";
import {
  associateExistingClient,
  associateExternalClient,
  searchClients,
} from "@/lib/api/client";
import type {
  ClientRead,
  PackageDetail,
  PackageSummary,
} from "@/lib/api/schemas";

vi.mock("@/lib/api/client", () => ({
  searchClients: vi.fn(),
  associateExistingClient: vi.fn(),
  associateExternalClient: vi.fn(),
}));

const searchMock = vi.mocked(searchClients);
const associateExistingMock = vi.mocked(associateExistingClient);
const associateExternalMock = vi.mocked(associateExternalClient);

const CLIENT: ClientRead = {
  id: "c-1",
  name: "Distribuidora Sur",
  external_id: "EXT-4471",
  client_kind: "external",
  created_at: "2026-10-31T13:00:00.000Z",
};

const PACK: PackageSummary = {
  id: "p-1",
  tracking_code: "4212345678",
  ml_id: "4212345678",
  status: "received",
  client_id: null,
  is_external: true,
  created_at: "2026-11-08T10:00:00.000Z",
};

function detail(client: ClientRead | null): PackageDetail {
  return {
    ...PACK,
    client_id: client?.id ?? null,
    is_external: client === null,
    recipient_name: null,
    address: null,
    phone: null,
    weight_grams: null,
    length_cm: null,
    width_cm: null,
    height_cm: null,
    description: null,
    client,
    receptions: [],
  };
}

function renderDialog(onAssociated = vi.fn()) {
  render(
    <AssociateDialog
      open
      pack={PACK}
      onClose={vi.fn()}
      onAssociated={onAssociated}
    />,
  );
  return onAssociated;
}

beforeEach(() => {
  searchMock.mockReset();
  associateExistingMock.mockReset();
  associateExternalMock.mockReset();
});

describe("AssociateDialog", () => {
  it("exige elegir un cliente existente", async () => {
    const user = userEvent.setup();
    renderDialog();

    await user.click(screen.getByRole("button", { name: "Asociar" }));

    expect(
      screen.getByText("Elige un cliente de la lista."),
    ).toBeInTheDocument();
    expect(associateExistingMock).not.toHaveBeenCalled();
    expect(associateExternalMock).not.toHaveBeenCalled();
  });

  it("crea un cliente externo nuevo con nombre e ID", async () => {
    const user = userEvent.setup();
    const onAssociated = renderDialog();
    associateExternalMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: detail(CLIENT),
    });

    await user.click(
      screen.getByRole("button", { name: "Cliente externo nuevo" }),
    );
    await user.type(
      screen.getByLabelText("Nombre del cliente *"),
      "Distribuidora Sur",
    );
    await user.type(
      screen.getByLabelText("ID de cliente (opcional)"),
      "EXT-4471",
    );
    await user.click(screen.getByRole("button", { name: "Asociar" }));

    expect(associateExternalMock).toHaveBeenCalledWith(PACK.id, {
      client_name: "Distribuidora Sur",
      client_external_id: "EXT-4471",
    });
    expect(onAssociated).toHaveBeenCalledWith(detail(CLIENT));
  });

  it("exige el nombre cuando no se provee ID", async () => {
    const user = userEvent.setup();
    renderDialog();

    await user.click(
      screen.getByRole("button", { name: "Cliente externo nuevo" }),
    );
    await user.click(screen.getByRole("button", { name: "Asociar" }));

    expect(
      screen.getByText("El nombre del cliente es obligatorio."),
    ).toBeInTheDocument();
    expect(associateExternalMock).not.toHaveBeenCalled();
  });

  it("envia ID nulo cuando se asocia al generico EXTERNO", async () => {
    const user = userEvent.setup();
    renderDialog();
    associateExternalMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: detail(null),
    });

    await user.click(
      screen.getByRole("button", { name: "Cliente externo nuevo" }),
    );
    await user.type(
      screen.getByLabelText("Nombre del cliente *"),
      "Consumidor final",
    );
    await user.click(screen.getByRole("button", { name: "Asociar" }));

    expect(associateExternalMock).toHaveBeenCalledWith(PACK.id, {
      client_name: "Consumidor final",
      client_external_id: null,
    });
  });

  it("muestra el conflicto cuando el paquete ya tiene cliente", async () => {
    const user = userEvent.setup();
    renderDialog();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: { items: [CLIENT], page: 1, page_size: 5, total: 1 },
    });
    associateExistingMock.mockResolvedValue({
      ok: false,
      status: 409,
      problem: {
        title: "Paquete ya asociado",
        detail: "El paquete ya tiene un cliente asociado.",
        code: "package_already_associated",
        correlation_id: "corr-409",
      },
    });

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");
    await user.click(
      await screen.findByRole("button", { name: "Usar" }, { timeout: 3000 }),
    );
    await user.click(screen.getByRole("button", { name: "Asociar" }));

    expect(
      await screen.findByText("El paquete ya tiene un cliente asociado."),
    ).toBeInTheDocument();
    expect(screen.getByText(/corr-409/i)).toBeInTheDocument();
  });
});
