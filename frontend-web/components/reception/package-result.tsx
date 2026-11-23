import type { ReceptionResponse } from "@/lib/api/schemas";
import { clientKindLabel, formatDateTime } from "@/lib/format";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export interface PackageResultProps {
  reception: ReceptionResponse;
}

/**
 * Confirmacion visible del ingreso (RF-014): codigo del paquete, cliente
 * asociado, fecha/hora y operador. Marca los paquetes externos (RF-004).
 */
export function PackageResult({ reception }: PackageResultProps) {
  const { package: pkg, client } = reception;
  const confirmed = reception.duplicate_confirmed;

  return (
    <section className="space-y-3">
      <Alert
        tone="success"
        title={confirmed ? "Reingreso registrado" : "Ingreso registrado"}
      >
        {confirmed
          ? "Se conservo el ingreso anterior en el historial (RF-006)."
          : "El paquete quedo registrado en el deposito."}
      </Alert>

      <Card>
        <CardHeader>
          <CardTitle>
            Codigo:{" "}
            <span className="font-mono">{pkg.tracking_code}</span>
          </CardTitle>
          <p className="text-sm text-slate-600">
            {pkg.is_external
              ? "Paquete externo, sin cliente asociado."
              : "Paquete asociado a un cliente."}
          </p>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="font-medium text-slate-600">Cliente</dt>
              <dd>
                {client
                  ? `${client.name} · ${clientKindLabel(client.client_kind)}`
                  : "Sin cliente (externo)"}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-slate-600">Fecha y hora</dt>
              <dd>{formatDateTime(reception.occurred_at)}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-600">Registrado por</dt>
              <dd>{reception.registered_by.display_name}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-600">Origen</dt>
              <dd>{reception.source === "qr" ? "Escaneo QR" : "Carga manual"}</dd>
            </div>
          </dl>

          {reception.is_external ? (
            <p className="mt-4 text-sm text-amber-800">
              Podes asociarlo a un cliente despues desde la seccion Paquetes
              (RF-004).
            </p>
          ) : null}
        </CardContent>
      </Card>
    </section>
  );
}
