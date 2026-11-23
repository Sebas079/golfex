import type { Metadata } from "next";

import { PackageList } from "@/components/packages/package-list";

export const metadata: Metadata = {
  title: "Paquetes · GoFlex",
};

export default function PackagesPage() {
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">Paquetes</h1>
        <p className="text-sm text-slate-600">
          Busca un paquete por codigo y asocia los que ingresaron como externos
          (RF-004).
        </p>
      </header>
      <PackageList />
    </div>
  );
}
