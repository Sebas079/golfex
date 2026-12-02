import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PackageList } from "@/components/packages/package-list";
import {
  associateExistingClient,
  fetchPackages,
  searchClients,
} from "@/lib/api/client";
import type {
  ClientRead,
  PackageDetail,
  PackageSummary,
} from "@/lib/api/schemas";

vi.mock("@/lib/api/client", () => ({
  fetchPackages: vi.fn(),
  searchClients: vi.fn(),
  associateExistingClient: vi.fn(),
  associateExternalClient: vi.fn(),
}));

const fetchMock = vi.mocked(fetchPackages);
const searchMock = vi.mocked(searchClients);
const associateMock = vi.mocked(associateExistingClient);

const CLIENT: ClientRead = {
  id: "c-1",
  name: "Distribuidora Sur",
  external_id: "EXT-4471",
  client_kind: "external",
  created_at: "2026-10-31T13:00:00.000Z",
};

const EXTERNAL: PackageSummary = {
  id: "p-1",
  tracking_code: "4212345678",
  ml_id: "4212345678",
  status: "received",
  client_id: null,
  is_external: true,
  created_at: "2026-11-08T10:00:00.000Z",
};

const ASSOCIATED: PackageSummary = {
  id: "p-2",
  tracking_code: "GF-2026-000124",
  ml_id: null,
  status: "received",
  client_id: CLIENT.id,
  is_external: false,
  created_at: "2026-11-08T11:00:00.000Z",
};

function detail(
  pkg: PackageSummary,
  client: ClientRead | null,
): PackageDetail {
  return {
    ...pkg,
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

function packagePage(items: PackageSummary[]) {
  return { items, page: 1, page_size: 20, total: items.length };
}

beforeEach(() => {
  fetchMock.mockReset();
  searchMock.mockReset();
  associateMock.mockReset();
});

describe("PackageList", () => {
  it("carga los ultimos paquetes al montar", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: packagePage([EXTERNAL, ASSOCIATED]),
    });
    render(<PackageList />);

    expect(await screen.findByText("4212345678")).toBeInTheDocument();
    expect(screen.getByText("GF-2026-000124")).toBeInTheDocument();
    expect(screen.getAllByText("Externo")).toHaveLength(1);
    expect(screen.getAllByText("Asociado")).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledWith({ page_size: 20 });
  });

  it("solo ofrece asociar para los paquetes externos", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: packagePage([EXTERNAL, ASSOCIATED]),
    });
    render(<PackageList />);

    await screen.findByText("4212345678");
    expect(
      screen.getAllByRole("button", {
        name: /asociar cliente al paquete/i,
      }),
    ).toHaveLength(1);
  });

  it("busca por codigo con debounce", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: packagePage([EXTERNAL]),
    });
    render(<PackageList />);

    await user.type(screen.getByLabelText("Buscar por código"), "4212");

    await waitFor(
      () =>
        expect(fetchMock).toHaveBeenCalledWith({
          tracking_code: "4212",
          page_size: 20,
        }),
      { timeout: 3000 },
    );
  });

  it("asocia un cliente existente y actualiza la fila", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: packagePage([EXTERNAL]),
    });
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: { items: [CLIENT], page: 1, page_size: 5, total: 1 },
    });
    associateMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: detail(EXTERNAL, CLIENT),
    });
    render(<PackageList />);

    await screen.findByText("4212345678");
    await user.click(
      screen.getByRole("button", {
        name: /asociar cliente al paquete 4212345678/i,
      }),
    );

    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Buscar cliente"), "distri");
    await user.click(
      await within(dialog).findByRole(
        "button",
        { name: "Usar" },
        { timeout: 3000 },
      ),
    );
    await user.click(within(dialog).getByRole("button", { name: "Asociar" }));

    expect(
      await screen.findByText(/asociado a Distribuidora Sur/i),
    ).toBeInTheDocument();
    expect(screen.queryByText("Externo")).not.toBeInTheDocument();
    expect(screen.getByText("Asociado")).toBeInTheDocument();
    expect(associateMock).toHaveBeenCalledWith(EXTERNAL.id, {
      client_id: CLIENT.id,
    });
  });

  it("muestra el error cuando la busqueda falla", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 500,
      problem: { detail: "El servicio no esta disponible." },
    });
    render(<PackageList />);

    expect(
      await screen.findByText("El servicio no esta disponible."),
    ).toBeInTheDocument();
  });
});
