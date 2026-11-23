import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "GoFlex · Recepcion",
  description: "Panel de recepcion y escaneo de paquetes",
};

const NAV_ITEMS = [
  { href: "/scan", label: "Escanear" },
  { href: "/manual", label: "Carga manual" },
  { href: "/packages", label: "Paquetes" },
] as const;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body className="antialiased">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-6 px-4 py-3">
            <Link href="/" className="text-base font-semibold tracking-tight">
              GoFlex
            </Link>
            <nav aria-label="Principal" className="flex gap-4 text-sm">
              {NAV_ITEMS.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className="rounded text-slate-700 hover:text-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
