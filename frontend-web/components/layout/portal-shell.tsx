"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { SiteNav } from "@/components/layout/site-nav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { UserRole } from "@/lib/api/schemas";
import { homePathForRole } from "@/lib/auth/home";
import { AUTH_MESSAGES, describeApiFailure } from "@/lib/auth/messages";

/**
 * Shell de las pantallas autenticadas del portal (SPEC-006 T-016).
 * Mientras no hay sesion redirige al login; ofrece el cierre de sesion que
 * limpia las cookies en el backend e invalida la sesion.
 */
export function PortalShell({
  children,
  allowedRoles,
}: {
  children: ReactNode;
  /** Roles habilitados para esta pantalla (T-020); sin valor, cualquier rol. */
  allowedRoles?: readonly UserRole[];
}) {
  const router = useRouter();
  const pathname = usePathname();
  const { status, session, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  useEffect(() => {
    if (status === "anonymous") {
      router.replace("/login");
    }
  }, [status, router]);

  // Con cambio de contraseña pendiente solo se permite esa pantalla (T-018).
  const mustChange = session?.user.must_change_password ?? false;
  useEffect(() => {
    if (mustChange && pathname !== "/change-password") {
      router.replace("/change-password");
    }
  }, [mustChange, pathname, router]);

  async function handleLogout(): Promise<void> {
    if (loggingOut) {
      return;
    }
    setLoggingOut(true);
    setLogoutError(null);
    const result = await logout();
    setLoggingOut(false);
    if (!result.ok && result.status !== 401) {
      setLogoutError(describeApiFailure(result.status, result.problem).message);
    }
  }

  if (status === "loading") {
    return (
      <div className="mx-auto flex min-h-screen max-w-5xl items-center justify-center px-4">
        <p role="status" className="text-sm text-content-secondary">
          Verificando sesión…
        </p>
      </div>
    );
  }

  if (status === "anonymous" || session === null) {
    return (
      <div className="mx-auto flex min-h-screen max-w-5xl items-center justify-center px-4">
        <p role="status" className="text-sm text-content-secondary">
          Redirigiendo al inicio de sesión…
        </p>
      </div>
    );
  }

  return (
    <>
      <header className="border-b border-goflex-navy-light bg-goflex-navy">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-3 px-4 py-3 sm:gap-6">
          <Link
            href={homePathForRole(session.user.role)}
            aria-label="GoFlex — inicio"
            className="flex items-center gap-2 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-goflex-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-goflex-navy"
          >
            <Image
              src="/brand/goflex-mark.svg"
              alt=""
              width={36}
              height={36}
              priority
              className="rounded-md"
            />
            <span className="hidden text-base font-semibold tracking-tight sm:inline">
              <span className="text-goflex-cyan">Go</span>
              <span className="text-goflex-violet">Flex</span>
            </span>
          </Link>
          <SiteNav />
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden max-w-[12rem] truncate text-sm text-slate-200 sm:inline">
              {session.user.display_name}
            </span>
            <Link
              href="/change-password"
              className="rounded-md px-3 py-2 text-sm text-slate-300 transition-colors hover:bg-goflex-navy-light hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-goflex-cyan"
            >
              Cambiar contraseña
            </Link>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                void handleLogout();
              }}
              disabled={loggingOut}
            >
              {loggingOut ? "Cerrando sesión…" : "Cerrar sesión"}
            </Button>
          </div>
        </div>
      </header>

      {logoutError ? (
        <div className="mx-auto max-w-5xl px-4 pt-4">
          <Alert tone="error" title="No se pudo cerrar sesión">
            <p>{logoutError}</p>
          </Alert>
        </div>
      ) : null}

      <main id="contenido" className="mx-auto max-w-5xl px-4 py-8">
        {mustChange && pathname !== "/change-password" ? (
          <p role="status" className="text-sm text-content-secondary">
            Redirigiendo al cambio de contraseña…
          </p>
        ) : allowedRoles && !allowedRoles.includes(session.user.role) ? (
          <Alert tone="error" title="Acceso denegado">
            <p>{AUTH_MESSAGES.forbidden}</p>
          </Alert>
        ) : (
          children
        )}
      </main>
    </>
  );
}
