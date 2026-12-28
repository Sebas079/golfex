"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/components/auth/auth-provider";
import type { UserRole } from "@/lib/api/schemas";

interface NavItem {
  readonly href: string;
  readonly label: string;
  readonly roles: readonly UserRole[];
}

/**
 * Navegación según el rol (SPEC-006 T-020, matriz de permisos de la spec):
 * depósito solo `operador`/`supervisor`; usuarios solo `admin`. El servidor
 * revalida cada petición; acá solo se ocultan las rutas no permitidas.
 */
const NAV_ITEMS: readonly NavItem[] = [
  { href: "/scan", label: "Escanear", roles: ["operador", "supervisor"] },
  { href: "/manual", label: "Carga manual", roles: ["operador", "supervisor"] },
  { href: "/packages", label: "Paquetes", roles: ["operador", "supervisor"] },
  { href: "/users", label: "Usuarios", roles: ["admin"] },
];

/**
 * Navegacion principal con indicador de pagina activa (DESIGN_SYSTEM.md §3.1:
 * cian para rutas activas). `aria-current` mantiene el estado accesible.
 */
export function SiteNav() {
  const pathname = usePathname();
  const { session } = useAuth();
  const role = session?.user.role;

  if (session?.user.must_change_password) {
    return null;
  }
  const items = NAV_ITEMS.filter(
    (item) => role !== undefined && item.roles.includes(role),
  );
  if (items.length === 0) {
    return null;
  }

  return (
    <nav aria-label="Principal" className="flex gap-1 text-sm">
      {items.map((item) => {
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
