import type { Metadata } from "next";

import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { PortalShell } from "@/components/layout/portal-shell";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Cambiar contraseña · GoFlex",
};

export default function ChangePasswordPage() {
  return (
    <PortalShell>
      <div className="mx-auto max-w-md">
        <Card>
          <CardHeader>
            <CardTitle>Cambiar contraseña</CardTitle>
            <CardDescription>
              Validamos tu contraseña actual y la política de seguridad. Al
              completar el cambio se cierran todas tus sesiones y debés iniciar
              sesión nuevamente.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ChangePasswordForm />
          </CardContent>
        </Card>
      </div>
    </PortalShell>
  );
}
