import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

export type AlertTone = "success" | "error" | "info" | "warning";

/**
 * Fondos al 15% sobre el color base del DESIGN_SYSTEM.md §3.3, con texto en un
 * tono oscuro del mismo matiz para mantener el contraste AA.
 */
const TONES: Record<AlertTone, string> = {
  success:
    "border-goflex-emerald/30 bg-goflex-emerald/10 text-[#065F46] dark:text-emerald-200",
  error: "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#991B1B] dark:text-red-200",
  info: "border-goflex-cyan/30 bg-goflex-cyan/10 text-[#155E75] dark:text-cyan-200",
  warning:
    "border-goflex-amber/30 bg-goflex-amber/10 text-[#92400E] dark:text-amber-200",
};

export interface AlertProps extends HTMLAttributes<HTMLDivElement> {
  tone?: AlertTone;
  title?: string;
  children: ReactNode;
}

export function Alert({
  tone = "info",
  title,
  className,
  children,
  ...props
}: AlertProps) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "rounded-md border px-4 py-3 text-sm",
        TONES[tone],
        className,
      )}
      {...props}
    >
      {title ? <p className="font-semibold">{title}</p> : null}
      <div className={title ? "mt-1" : undefined}>{children}</div>
    </div>
  );
}
