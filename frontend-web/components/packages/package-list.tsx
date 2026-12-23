"use client";

import { useEffect, useState } from "react";

import { AssociateDialog } from "@/components/packages/associate-dialog";
import { StatusBadge } from "@/components/packages/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fetchPackages } from "@/lib/api/client";
import type { PackageDetail, PackageSummary } from "@/lib/api/schemas";
import { formatDateTime } from "@/lib/format";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { problemMessage } from "@/lib/http/problem";

type ListState =
  | { status: "loading" }
  | { status: "success"; packages: PackageSummary[] }
  | { status: "error"; message: string };

const PAGE_SIZE = 20;

/**
 * T-012: listado de paquetes con busqueda por codigo. Los paquetes externos se
 * marcan y permiten asociarlos a un cliente despues del ingreso (RF-004).
 */
export function PackageList() {
  const [term, setTerm] = useState("");
  const debouncedTerm = useDebouncedValue(term, 300);
  const [state, setState] = useState<ListState>({ status: "loading" });
  const [target, setTarget] = useState<PackageSummary | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    const trackingCode = debouncedTerm.trim();
    let cancelled = false;

    setState({ status: "loading" });

    void fetchPackages(
      trackingCode.length > 0
        ? { tracking_code: trackingCode, page_size: PAGE_SIZE }
        : { page_size: PAGE_SIZE },
    ).then((result) => {
      if (cancelled) {
        return;
      }

      if (result.ok) {
        setState({ status: "success", packages: result.data.items });
        return;
      }

      setState({ status: "error", message: problemMessage(result.problem) });
    });

    return () => {
      cancelled = true;
    };
  }, [debouncedTerm]);

  function handleAssociated(updated: PackageDetail): void {
    setState((current) => {
      if (current.status !== "success") {
        return current;
      }

      return {
        ...current,
        packages: current.packages.map((item) =>
          item.id === updated.id
            ? {
                ...item,
                client_id: updated.client_id,
                is_external: updated.is_external,
              }
            : item,
        ),
      };
    });

    setSuccessMessage(
      updated.client
        ? `Paquete ${updated.tracking_code} asociado a ${updated.client.name}.`
        : `Paquete ${updated.tracking_code} actualizado.`,
    );
    setTarget(null);
  }

  return (
    <div className="space-y-4">
      <div className="max-w-md space-y-1">
        <Label htmlFor="package-search">Buscar por código</Label>
        <Input
          id="package-search"
          value={term}
          onChange={(event) => setTerm(event.target.value)}
          placeholder="Código de seguimiento"
          autoComplete="off"
          spellCheck={false}
          aria-describedby="package-search-help"
        />
        <p id="package-search-help" className="text-xs text-content-secondary">
          Coincidencia parcial sobre el código de seguimiento. Sin texto se
          muestran los últimos paquetes.
        </p>
      </div>

      <div className="space-y-2" aria-live="polite">
        {successMessage ? (
          <Alert tone="success" title="Paquete actualizado">
            {successMessage}
          </Alert>
        ) : null}

        {state.status === "error" ? (
          <Alert tone="error" title="No se pudieron cargar los paquetes">
            {state.message}
          </Alert>
        ) : null}

        {state.status === "loading" ? (
          <p className="text-sm text-content-secondary">Cargando paquetes…</p>
        ) : null}

        {state.status === "success" && state.packages.length === 0 ? (
          <p className="text-sm text-content-secondary">
            No hay paquetes que coincidan con la búsqueda.
          </p>
        ) : null}

        {state.status === "success" && state.packages.length > 0 ? (
          <div className="overflow-x-auto rounded-md border border-border-subtle">
            <table className="w-full min-w-[600px] text-left text-sm">
              <caption className="sr-only">
                Paquetes ingresados, con estado, fecha y cliente asociado.
              </caption>
              <thead className="bg-surface-elevated text-xs uppercase text-content-secondary">
                <tr>
                  <th scope="col" className="px-3 py-2">
                    Código
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Estado
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Ingreso
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Cliente
                  </th>
                  <th scope="col" className="px-3 py-2">
                    Acción
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {state.packages.map((pkg) => (
                  <tr key={pkg.id}>
                    <td className="whitespace-nowrap px-3 py-2 font-mono tabular-nums">
                      {pkg.tracking_code}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <StatusBadge status={pkg.status} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 tabular-nums">
                      {formatDateTime(pkg.created_at)}
                    </td>
                    <td className="px-3 py-2">
                      {pkg.is_external ? (
                        <span className="rounded bg-[rgba(245,158,11,0.15)] px-2 py-0.5 text-xs font-medium text-[#92400E] dark:text-amber-300">
                          Externo
                        </span>
                      ) : (
                        <span className="rounded bg-[rgba(16,185,129,0.15)] px-2 py-0.5 text-xs font-medium text-[#065F46] dark:text-emerald-300">
                          Asociado
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      {pkg.is_external ? (
                        <Button
                          variant="secondary"
                          aria-label={`Asociar cliente al paquete ${pkg.tracking_code}`}
                          onClick={() => {
                            setSuccessMessage(null);
                            setTarget(pkg);
                          }}
                        >
                          Asociar
                        </Button>
                      ) : (
                        <span className="text-xs text-content-secondary">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>

      <AssociateDialog
        open={target !== null}
        pack={target}
        onClose={() => setTarget(null)}
        onAssociated={handleAssociated}
      />
    </div>
  );
}
