import type { Metadata } from "next";

import { PortalShell } from "@/components/layout/portal-shell";
import { UsersAdmin } from "@/components/admin/users-admin";

export const metadata: Metadata = {
  title: "Usuarios · GoFlex",
};

export default function UsersPage() {
  return (
    <PortalShell allowedRoles={["admin"]}>
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="text-2xl font-semibold text-content-primary">
            Usuarios
          </h1>
          <p className="text-sm text-content-secondary">
            Alta, edición, activación y restablecimiento de contraseñas. El
            listado no muestra hashes ni tokens.
          </p>
        </header>
        <UsersAdmin />
      </div>
    </PortalShell>
  );
}
