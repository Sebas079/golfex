import type { ReceptionResponse } from "@/lib/api/schemas";
import { clientKindLabel, formatDateTime } from "@/lib/format";
import { StatusBadge } from "@/components/packages/status-badge";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export interface PackageResultProps {
  reception: ReceptionResponse;
}

/**
 * Confirmacion visible del ingreso (RF-014): codigo del paquete, cliente
 * asociado, fecha/hora y operador. Marca los paquetes externos (RF-004).
 *
 * El estado del paquete se lee de `pkg.is_external`, no de
 * `reception.is_external`: este ultimo describe el momento del ingreso y
 * quedaba desactualizado cuando el paquete se asociaba despues.
 */
export function PackageResult({ reception }: PackageResultProps) {
  const { package: pkg, client } = reception;
  const confirmed = reception.duplicate_confirmed;
  const isExternal = pkg.is_external;

  return (
    <section className="space-y-3">
      <Alert
        tone="success"
        title={confirmed ? "Reingreso registrado" : "Ingreso registrado"}
      >
        {confirmed
          ? "Se conservó el ingreso anterior en el historial (RF-006)."
          : "El paquete quedó registrado en el depósito."}
      </Alert>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>
              Código:{" "}
              <span className="font-mono tabular-nums">{pkg.tracking_code}</span>
            </CardTitle>
            <StatusBadge status={pkg.status} />
          </div>
          <p className="text-sm text-content-secondary">
            {isExternal
              ? "Paquete externo, sin cliente asociado."
              : "Paquete asociado a un cliente."}
          </p>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="font-medium text-content-secondary">Cliente</dt>
              <dd>
                {client
                  ? `${client.name} · ${clientKindLabel(client.client_kind)}`
                  : "Sin cliente (externo)"}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-content-secondary">
                Fecha y hora
              </dt>
              <dd className="tabular-nums">
                {formatDateTime(reception.occurred_at)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-content-secondary">
                Registrado por
              </dt>
              <dd>{reception.registered_by.display_name}</dd>
            </div>
            <div>
              <dt className="font-medium text-content-secondary">Origen</dt>
              <dd>
                {reception.source === "qr" ? "Escaneo QR" : "Carga manual"}
              </dd>
            </div>
          </dl>

          {isExternal ? (
            <p className="mt-4 text-sm text-[#92400E] dark:text-amber-300">
              Podés asociarlo a un cliente después desde la sección Paquetes
              (RF-004).
            </p>
          ) : null}
        </CardContent>
      </Card>
    </section>
  );
}
