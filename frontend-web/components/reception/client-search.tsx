"use client";

import { useEffect, useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { searchClients } from "@/lib/api/client";
import type { ClientRead } from "@/lib/api/schemas";
import { clientKindLabel } from "@/lib/format";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { problemMessage } from "@/lib/http/problem";

export interface ClientSearchProps {
  /** Cliente elegido; `null` cuando el operador escribe los datos a mano. */
  selected: ClientRead | null;
  onSelect: (client: ClientRead | null) => void;
  disabled?: boolean;
}

type SearchState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; clients: ClientRead[] }
  | { status: "error"; message: string };

/** Con una sola letra habria demasiados resultados y requests inutiles. */
const MIN_TERM_LENGTH = 2;
const PAGE_SIZE = 5;

/**
 * Busqueda de clientes por nombre o ID externo durante la carga manual
 * (RF-009). El contrato compara `search` contra `name` y `external_id`.
 */
export function ClientSearch({
  selected,
  onSelect,
  disabled = false,
}: ClientSearchProps) {
  const [term, setTerm] = useState("");
  const debouncedTerm = useDebouncedValue(term, 300);
  const [state, setState] = useState<SearchState>({ status: "idle" });

  useEffect(() => {
    const search = debouncedTerm.trim();

    if (search.length < MIN_TERM_LENGTH) {
      setState({ status: "idle" });
      return;
    }

    let cancelled = false;
    setState({ status: "loading" });

    void searchClients({ search, page_size: PAGE_SIZE }).then((result) => {
      if (cancelled) {
        return;
      }

      if (result.ok) {
        setState({ status: "success", clients: result.data.items });
        return;
      }

      setState({ status: "error", message: problemMessage(result.problem) });
    });

    return () => {
      cancelled = true;
    };
  }, [debouncedTerm]);

  function choose(client: ClientRead): void {
    onSelect(client);
    setTerm("");
    setState({ status: "idle" });
  }

  return (
    <div className="space-y-2">
      <Label htmlFor="client-search">Buscar cliente</Label>
      <Input
        id="client-search"
        value={term}
        onChange={(event) => setTerm(event.target.value)}
        placeholder="Nombre o ID externo"
        autoComplete="off"
        spellCheck={false}
        disabled={disabled}
        aria-describedby="client-search-help"
      />
      <p id="client-search-help" className="text-xs text-content-secondary">
        Busca por nombre o ID (RF-009). Podes elegir un cliente existente o
        escribir los datos a mano.
      </p>

      <div className="space-y-2" aria-live="polite">
        {selected ? (
          <div className="flex items-center justify-between gap-3 rounded-md border border-goflex-cyan/30 bg-goflex-cyan/10 px-3 py-2 text-sm">
            <span>
              <strong>{selected.name}</strong>
              {selected.external_id ? ` · ${selected.external_id}` : ""} ·{" "}
              {clientKindLabel(selected.client_kind)}
            </span>
            <Button
              variant="ghost"
              disabled={disabled}
              onClick={() => onSelect(null)}
            >
              Quitar
            </Button>
          </div>
        ) : null}

        {state.status === "loading" ? (
          <p className="text-sm text-content-secondary">Buscando…</p>
        ) : null}

        {state.status === "error" ? (
          <Alert tone="error" title="No se pudo buscar">
            {state.message}
          </Alert>
        ) : null}

        {state.status === "success" && state.clients.length === 0 ? (
          <p className="text-sm text-content-secondary">
            Sin resultados. Podés cargar el cliente a mano.
          </p>
        ) : null}

        {state.status === "success" && state.clients.length > 0 ? (
          <ul className="divide-y divide-border-subtle rounded-md border border-border-subtle">
            {state.clients.map((client) => (
              <li
                key={client.id}
                className="flex items-center justify-between gap-3 px-3 py-2 text-sm"
              >
                <span>
                  <span className="font-medium">{client.name}</span>
                  <span className="text-content-secondary">
                    {client.external_id ? ` · ${client.external_id}` : ""} ·{" "}
                    {clientKindLabel(client.client_kind)}
                  </span>
                </span>
                <Button
                  variant="secondary"
                  disabled={disabled}
                  onClick={() => choose(client)}
                >
                  Usar
                </Button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  );
}
