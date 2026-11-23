import type { Metadata } from "next";
import Link from "next/link";

import { ScanForm } from "@/components/reception/scan-form";

export const metadata: Metadata = {
  title: "Escanear · GoFlex",
};

export default function ScanPage() {
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">Registro de respaldo</h1>
        <p className="text-sm text-slate-600">
          Pega el contenido del QR para registrar el ingreso cuando la app
          Android no este disponible.
        </p>
        <p className="text-sm text-slate-600">
          ¿El QR no se puede leer?{" "}
          <Link className="font-medium text-blue-700 underline" href="/manual">
            Registrar con carga manual
          </Link>
          .
        </p>
      </header>
      <ScanForm />
    </div>
  );
}
