import type { Metadata } from "next";
import Link from "next/link";

import { PortalShell } from "@/components/layout/portal-shell";
import { ScanForm } from "@/components/reception/scan-form";

export const metadata: Metadata = {
  title: "Escanear · GoFlex",
};

export default function ScanPage() {
  return (
    <PortalShell allowedRoles={["operador", "supervisor"]}>
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold text-content-primary">
            Registro de respaldo
          </h1>
          <p className="text-sm text-content-secondary">
            Pega el contenido del QR para registrar el ingreso cuando la app
            Android no esté disponible.
          </p>
          <p className="text-sm text-content-secondary">
            ¿El QR no se puede leer?{" "}
            <Link
              className="font-medium text-goflex-cyan underline underline-offset-2 hover:text-[#0891B2]"
              href="/manual"
            >
              Registrar con carga manual
            </Link>
            .
          </p>
        </header>
        <ScanForm />
      </div>
    </PortalShell>
  );
}
