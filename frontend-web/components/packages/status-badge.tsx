import { cn } from "@/lib/utils";

/**
 * Estados documentados en DESIGN_SYSTEM.md §3.3.
 *
 * Nota de contrato: el backend de SPEC-001 solo persiste `received`
 * (`CheckConstraint("status IN ('received')")`). Se mapea a "En depósito"
 * porque describe el mismo momento del ciclo; queda pendiente alinear el enum
 * de `packages.status` con esta tabla (ver hallazgo para @auditor-agent).
 */
export type PackageStatus =
  | "pending_inbound"
  | "in_warehouse"
  | "assigned"
  | "in_transit"
  | "delivered"
  | "failed"
  | "returned";

interface StatusStyle {
  readonly label: string;
  readonly className: string;
}

const STATUS_STYLES: Record<PackageStatus, StatusStyle> = {
  pending_inbound: {
    label: "Pendiente ingreso",
    className: "bg-[rgba(100,116,139,0.15)] text-[#475569] dark:text-slate-300",
  },
  in_warehouse: {
    label: "En depósito",
    className: "bg-[rgba(124,58,237,0.15)] text-[#5B21B6] dark:text-violet-300",
  },
  assigned: {
    label: "Asignado",
    className: "bg-[rgba(6,182,212,0.15)] text-[#155E75] dark:text-cyan-300",
  },
  in_transit: {
    label: "En ruta",
    className: "bg-[rgba(245,158,11,0.15)] text-[#92400E] dark:text-amber-300",
  },
  delivered: {
    label: "Entregado",
    className: "bg-[rgba(16,185,129,0.15)] text-[#065F46] dark:text-emerald-300",
  },
  failed: {
    label: "Fallido / Ausente",
    className: "bg-[rgba(239,68,68,0.15)] text-[#991B1B] dark:text-red-300",
  },
  returned: {
    label: "Devuelto",
    className: "bg-[rgba(220,38,38,0.15)] text-[#7F1D1D] dark:text-red-200",
  },
};

/** Alias transitorios entre el enum actual del backend y el design system. */
const STATUS_ALIASES: Record<string, PackageStatus> = {
  received: "in_warehouse",
};

function resolveStatus(status: string): PackageStatus | null {
  if (status in STATUS_STYLES) {
    return status as PackageStatus;
  }
  return STATUS_ALIASES[status] ?? null;
}

export interface StatusBadgeProps {
  status: string;
  className?: string;
}

/** Badge de estado de paquete con la codificación cromática oficial. */
export function StatusBadge({ status, className }: StatusBadgeProps) {
  const resolved = resolveStatus(status);
  const style = resolved ? STATUS_STYLES[resolved] : null;

  return (
    <span
      className={cn(
        "inline-flex items-center rounded px-2 py-0.5 text-xs font-medium",
        style?.className ?? "bg-surface-elevated text-content-secondary",
        className,
      )}
    >
      {style?.label ?? status}
    </span>
  );
}
