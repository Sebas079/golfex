import { forwardRef, type InputHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export type InputProps = InputHTMLAttributes<HTMLInputElement>;

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      className={cn(
        "w-full rounded-md border border-border-subtle bg-surface px-3 py-2 text-sm text-content-primary placeholder:text-content-secondary focus:border-goflex-cyan focus:outline-none focus:ring-2 focus:ring-goflex-cyan/30 disabled:bg-surface-elevated",
        className,
      )}
      {...props}
    />
  );
});
