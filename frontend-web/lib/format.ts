import type { ClientKind } from "@/lib/api/schemas";

const DATE_FORMATTER = new Intl.DateTimeFormat("es-AR", {
  dateStyle: "short",
  timeStyle: "short",
});

/** Formatea un ISO 8601 en hora local; `—` si falta o es invalido. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "—";
  }
  return DATE_FORMATTER.format(date);
}

const CLIENT_KIND_LABELS: Record<ClientKind, string> = {
  regular: "Cliente regular",
  external: "Cliente externo",
  generic: "Cliente genérico",
};

/** Etiqueta legible del tipo de cliente (RF-011). */
export function clientKindLabel(kind: ClientKind): string {
  return CLIENT_KIND_LABELS[kind];
}
