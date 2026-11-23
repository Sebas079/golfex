import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ClientSearch } from "@/components/reception/client-search";
import { searchClients } from "@/lib/api/client";
import type { ClientRead } from "@/lib/api/schemas";

vi.mock("@/lib/api/client", () => ({
  searchClients: vi.fn(),
}));

const searchMock = vi.mocked(searchClients);

const EXTERNAL_CLIENT: ClientRead = {
  id: "c-1",
  name: "Distribuidora Sur",
  external_id: "EXT-4471",
  client_kind: "external",
  created_at: "2026-10-31T13:00:00.000Z",
};

function clientPage(items: ClientRead[]) {
  return { items, page: 1, page_size: 5, total: items.length };
}

async function waitDebounce(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => {
      setTimeout(resolve, 450);
    });
  });
}

beforeEach(() => {
  searchMock.mockReset();
});

describe("ClientSearch", () => {
  it("no consulta la API con menos de dos caracteres", async () => {
    const user = userEvent.setup();
    render(<ClientSearch selected={null} onSelect={vi.fn()} />);

    await user.type(screen.getByLabelText("Buscar cliente"), "d");
    await waitDebounce();

    expect(searchMock).not.toHaveBeenCalled();
  });

  it("busca por nombre y muestra los resultados", async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: clientPage([EXTERNAL_CLIENT]),
    });
    render(<ClientSearch selected={null} onSelect={vi.fn()} />);

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");

    expect(
      await screen.findByText("Distribuidora Sur", {}, { timeout: 3000 }),
    ).toBeInTheDocument();
    expect(searchMock).toHaveBeenCalledWith({ search: "distri", page_size: 5 });
    expect(screen.getByText(/EXT-4471/)).toBeInTheDocument();
    expect(screen.getByText(/Cliente externo/)).toBeInTheDocument();
  });

  it("avisa cuando no hay resultados", async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: clientPage([]),
    });
    render(<ClientSearch selected={null} onSelect={vi.fn()} />);

    await user.type(screen.getByLabelText("Buscar cliente"), "zzz");

    expect(
      await screen.findByText(/sin resultados/i, {}, { timeout: 3000 }),
    ).toBeInTheDocument();
  });

  it("muestra el error cuando la busqueda falla", async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValue({
      ok: false,
      status: 500,
      problem: { detail: "La busqueda no esta disponible." },
    });
    render(<ClientSearch selected={null} onSelect={vi.fn()} />);

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");

    expect(
      await screen.findByText(
        "La busqueda no esta disponible.",
        {},
        { timeout: 3000 },
      ),
    ).toBeInTheDocument();
  });

  it("entrega el cliente elegido al formulario", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    searchMock.mockResolvedValue({
      ok: true,
      status: 200,
      data: clientPage([EXTERNAL_CLIENT]),
    });
    render(<ClientSearch selected={null} onSelect={onSelect} />);

    await user.type(screen.getByLabelText("Buscar cliente"), "distri");
    await user.click(
      await screen.findByRole("button", { name: "Usar" }, { timeout: 3000 }),
    );

    expect(onSelect).toHaveBeenCalledWith(EXTERNAL_CLIENT);
    expect(screen.getByLabelText("Buscar cliente")).toHaveValue("");
  });
});
