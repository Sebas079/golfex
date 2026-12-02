"use client";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { formatDateTime } from "@/lib/format";
import { problemMessage, type Problem } from "@/lib/http/problem";

export interface DuplicateDialogProps {
  open: boolean;
  problem: Problem | null;
  pending: boolean;
  onConfirm: () => void;
  onReject: () => void;
}

/**
 * Confirmacion explicita del reingreso (RF-005). Confirmar registra un nuevo
 * ingreso conservando el historial (RF-006); rechazar no modifica nada
 * (RF-007).
 */
export function DuplicateDialog({
  open,
  problem,
  pending,
  onConfirm,
  onReject,
}: DuplicateDialogProps) {
  const previous = problem?.previous_reception ?? null;

  return (
    <Dialog
      open={open}
      title="El paquete ya fue ingresado"
      description={problemMessage(
        problem,
        "Ya existe un ingreso registrado para este paquete.",
      )}
      onClose={pending ? () => undefined : onReject}
      footer={
        <>
          <Button variant="secondary" onClick={onReject} disabled={pending}>
            Rechazar
          </Button>
          <Button variant="danger" onClick={onConfirm} disabled={pending}>
            {pending ? "Registrando…" : "Ingresar igual"}
          </Button>
        </>
      }
    >
      {previous ? (
        <dl className="grid gap-2 text-sm">
          <div className="flex justify-between gap-4">
            <dt className="text-content-secondary">Ingreso anterior</dt>
            <dd>{formatDateTime(previous.occurred_at)}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-content-secondary">Origen</dt>
            <dd>{previous.source === "qr" ? "Escaneo QR" : "Carga manual"}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-content-secondary">Operador</dt>
            <dd>{previous.registered_by.display_name}</dd>
          </div>
        </dl>
      ) : (
        <p className="text-sm text-content-secondary">
          No se recibieron los datos del ingreso anterior.
        </p>
      )}

      <p className="text-sm text-content-secondary">
        Si confirmás, se registra un nuevo ingreso y el anterior se conserva en
        el historial.
      </p>
    </Dialog>
  );
}
