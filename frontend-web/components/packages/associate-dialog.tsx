"use client";

import { useEffect, useState } from "react";

import { ClientSearch } from "@/components/reception/client-search";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  associateExistingClient,
  associateExternalClient,
} from "@/lib/api/client";
import type {
  ClientRead,
  PackageDetail,
  PackageSummary,
} from "@/lib/api/schemas";
import { problemMessage } from "@/lib/http/problem";

type Mode = "existing" | "external";

interface DialogError {
  message: string;
  correlationId: string | null;
}

export interface AssociateDialogProps {
  open: boolean;
  pack: PackageSummary | null;
  onClose: () => void;
  onAssociated: (pack: PackageDetail) => void;
}

/**
 * Asociacion manual de un paquete externo (RF-004). Dos modos excluyentes:
 * cliente existente por `client_id` o cliente externo nuevo por nombre/ID
 * (RF-011).
 */
export function AssociateDialog({
  open,
  pack,
  onClose,
  onAssociated,
}: AssociateDialogProps) {
  const [mode, setMode] = useState<Mode>("existing");
  const [selected, setSelected] = useState<ClientRead | null>(null);
  const [externalName, setExternalName] = useState("");
  const [externalId, setExternalId] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<DialogError | null>(null);

  useEffect(() => {
    if (!open) {
      setMode("existing");
      setSelected(null);
      setExternalName("");
      setExternalId("");
      setPending(false);
      setError(null);
    }
  }, [open]);

  if (!pack) {
    return null;
  }

  const packageId = pack.id;

  async function submit(): Promise<void> {
    if (pending) {
      return;
    }

    setError(null);

    if (mode === "existing") {
      if (!selected) {
        setError({ message: "Elige un cliente de la lista.", correlationId: null });
        return;
      }
    } else {
      const name = externalName.trim();
      if (name.length === 0) {
        setError({
          message: "El nombre del cliente es obligatorio.",
          correlationId: null,
        });
        return;
      }
      if (name.length > 200) {
        setError({
          message: "El nombre del cliente no puede superar 200 caracteres.",
          correlationId: null,
        });
        return;
      }
      if (externalId.trim().length > 128) {
        setError({
          message: "El ID de cliente no puede superar 128 caracteres.",
          correlationId: null,
        });
        return;
      }
    }

    setPending(true);

    const result =
      mode === "existing" && selected
        ? await associateExistingClient(packageId, { client_id: selected.id })
        : await associateExternalClient(packageId, {
            client_name: externalName.trim(),
            client_external_id: externalId.trim() || null,
          });

    setPending(false);

    if (result.ok) {
      onAssociated(result.data);
      return;
    }

    setError({
      message: problemMessage(result.problem),
      correlationId: result.problem?.correlation_id ?? null,
    });
  }

  return (
    <Dialog
      open={open}
      title="Asociar cliente"
      description={`Paquete ${pack.tracking_code}. Elegi como asociarlo.`}
      onClose={pending ? () => undefined : onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={pending}>
            Cancelar
          </Button>
          <Button
            onClick={() => {
              void submit();
            }}
            disabled={pending}
          >
            {pending ? "Asociando…" : "Asociar"}
          </Button>
        </>
      }
    >
      <div className="flex gap-2" role="group" aria-label="Modo de asociacion">
        <Button
          variant={mode === "existing" ? "primary" : "secondary"}
          aria-pressed={mode === "existing"}
          disabled={pending}
          onClick={() => {
            setMode("existing");
            setError(null);
          }}
        >
          Cliente existente
        </Button>
        <Button
          variant={mode === "external" ? "primary" : "secondary"}
          aria-pressed={mode === "external"}
          disabled={pending}
          onClick={() => {
            setMode("external");
            setError(null);
          }}
        >
          Cliente externo nuevo
        </Button>
      </div>

      {mode === "existing" ? (
        <ClientSearch
          selected={selected}
          onSelect={setSelected}
          disabled={pending}
        />
      ) : (
        <div className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor="associate-client-name">Nombre del cliente *</Label>
            <Input
              id="associate-client-name"
              value={externalName}
              onChange={(event) => setExternalName(event.target.value)}
              disabled={pending}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="associate-client-external-id">
              ID de cliente (opcional)
            </Label>
            <Input
              id="associate-client-external-id"
              value={externalId}
              onChange={(event) => setExternalId(event.target.value)}
              disabled={pending}
              aria-describedby="associate-client-external-id-help"
            />
            <p
              id="associate-client-external-id-help"
              className="text-xs text-slate-500"
            >
              Sin ID se usa el cliente generico EXTERNO (RF-011).
            </p>
          </div>
        </div>
      )}

      {error ? (
        <Alert tone="error" title="No se pudo asociar">
          <p>{error.message}</p>
          {error.correlationId ? (
            <p className="mt-1 text-xs">Correlacion: {error.correlationId}</p>
          ) : null}
        </Alert>
      ) : null}
    </Dialog>
  );
}
