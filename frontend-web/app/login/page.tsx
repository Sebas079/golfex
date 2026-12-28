import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";

import { LoginForm } from "@/components/auth/login-form";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Iniciar sesión · GoFlex",
};

export default function LoginPage() {
  return (
    <>
      {/* DESIGN_SYSTEM.md §2: el isologotipo va siempre sobre fondo oscuro. */}
      <header className="border-b border-goflex-navy-light bg-goflex-navy">
        <div className="mx-auto flex max-w-5xl items-center gap-2 px-4 py-3">
          <Link
            href="/login"
            aria-label="GoFlex — inicio de sesión"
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
            <span className="text-base font-semibold tracking-tight">
              <span className="text-goflex-cyan">Go</span>
              <span className="text-goflex-violet">Flex</span>
            </span>
          </Link>
        </div>
      </header>

      <main
        id="contenido"
        className="mx-auto flex max-w-md flex-col justify-center px-4 py-12"
      >
        <Card>
          <CardHeader>
            <CardTitle>Iniciar sesión</CardTitle>
            <CardDescription>
              Accedé al portal de recepción con tu usuario y contraseña.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <LoginForm />
          </CardContent>
        </Card>
      </main>
    </>
  );
}
