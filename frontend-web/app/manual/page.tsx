import type { Metadata } from "next";

import { PortalShell } from "@/components/layout/portal-shell";
import { ManualForm } from "@/components/reception/manual-form";

export const metadata: Metadata = {
  title: "Carga manual · GoFlex",
};

export default function ManualPage() {
  return (
    <PortalShell allowedRoles={["operador", "supervisor"]}>
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold text-content-primary">
            Carga manual
          </h1>
          <p className="text-sm text-content-secondary">
            Registrá un paquete sin QR o con QR ilegible (RF-008). Los campos
            con * son obligatorios.
          </p>
        </header>
        <ManualForm />
      </div>
    </PortalShell>
  );
}
