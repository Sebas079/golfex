import type { Metadata } from "next";

import { PortalShell } from "@/components/layout/portal-shell";
import { PackageList } from "@/components/packages/package-list";

export const metadata: Metadata = {
  title: "Paquetes · GoFlex",
};

export default function PackagesPage() {
  return (
    <PortalShell allowedRoles={["operador", "supervisor"]}>
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold text-content-primary">
            Paquetes
          </h1>
          <p className="text-sm text-content-secondary">
            Buscá un paquete por código y asociá los que ingresaron como
            externos (RF-004).
          </p>
        </header>
        <PackageList />
      </div>
    </PortalShell>
  );
}
