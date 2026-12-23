"use client";

import { useEffect, useRef, type ReactNode } from "react";

export interface DialogProps {
  open: boolean;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  onClose: () => void;
}

/**
 * Modal basado en el elemento nativo `<dialog>`, que ya aporta foco
 * atrapado, cierre con Escape y semantica accesible (WCAG 2.1 AA).
 */
export function Dialog({
  open,
  title,
  description,
  children,
  footer,
  onClose,
}: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) {
      return;
    }
    const supportsModal = typeof node.showModal === "function";
    if (open && !node.open && supportsModal) {
      node.showModal();
    }
    if (!open && node.open) {
      node.close();
    }
  }, [open]);

  if (!open) {
    return null;
  }

  return (
    <dialog
      ref={ref}
      aria-labelledby="goflex-dialog-title"
      className="w-full max-w-lg rounded-lg border border-border-subtle bg-surface p-0 text-content-primary shadow-xl backdrop:bg-goflex-navy/70"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="space-y-4 p-6">
        <header className="space-y-1">
          <h2 id="goflex-dialog-title" className="text-lg font-semibold">
            {title}
          </h2>
          {description ? (
            <p className="text-sm text-content-secondary">{description}</p>
          ) : null}
        </header>
        <div className="space-y-4">{children}</div>
        {footer ? (
          <footer className="flex justify-end gap-2">{footer}</footer>
        ) : null}
      </div>
    </dialog>
  );
}
