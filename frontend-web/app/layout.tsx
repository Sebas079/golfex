import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

import { SiteNav } from "@/components/layout/site-nav";

import "./globals.css";

export const metadata: Metadata = {
  title: "GoFlex · Recepción",
  description: "Panel de recepción y escaneo de paquetes",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body className="antialiased">
        <a
          href="#contenido"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-goflex-cyan focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-goflex-navy-dark"
        >
          Saltar al contenido
        </a>

        {/* DESIGN_SYSTEM.md §2: el isologotipo va siempre sobre fondo oscuro. */}
        <header className="border-b border-goflex-navy-light bg-goflex-navy">
          <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-3 px-4 py-3 sm:gap-6">
            <Link
              href="/"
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
          </div>
        </header>
        <main id="contenido" className="mx-auto max-w-5xl px-4 py-8">
          {children}
        </main>
      </body>
    </html>
  );
}
