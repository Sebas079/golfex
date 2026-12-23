"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/scan", label: "Escanear" },
  { href: "/manual", label: "Carga manual" },
  { href: "/packages", label: "Paquetes" },
] as const;

/**
 * Navegacion principal con indicador de pagina activa (DESIGN_SYSTEM.md §3.1:
 * cian para rutas activas). `aria-current` mantiene el estado accesible.
 */
export function SiteNav() {
  const pathname = usePathname();

  return (
    <nav aria-label="Principal" className="flex gap-1 text-sm">
      {NAV_ITEMS.map((item) => {
        const active = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={[
              "rounded-md px-3 py-2 transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-goflex-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-goflex-navy",
              active
                ? "bg-goflex-navy-light font-medium text-goflex-cyan"
                : "text-slate-300 hover:bg-goflex-navy-light hover:text-white",
            ].join(" ")}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
