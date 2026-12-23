import { forwardRef, type ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

/**
 * DESIGN_SYSTEM.md §3.1/§5.1: la accion primaria usa cian electrico. El texto
 * va en navy oscuro porque blanco sobre #06B6D4 no alcanza WCAG AA.
 */
const BASE =
  "inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-goflex-cyan focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-goflex-cyan text-goflex-navy-dark hover:bg-[#22D3EE]",
  secondary:
    "border border-border-subtle bg-surface text-content-primary hover:bg-surface-elevated",
  ghost: "text-content-secondary hover:bg-surface-elevated hover:text-content-primary",
  danger: "bg-[#DC2626] text-white hover:bg-[#B91C1C]",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    { className, variant = "primary", type = "button", ...props },
    ref,
  ) {
    return (
      <button
        ref={ref}
        type={type}
        className={cn(BASE, VARIANTS[variant], className)}
        {...props}
      />
    );
  },
);
