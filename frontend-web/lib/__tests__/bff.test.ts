import { describe, expect, it } from "vitest";

import {
  buildCsrfCookie,
  buildForwardCookieHeader,
  clearCsrfCookie,
  clearSessionCookies,
  hasSensitiveQuery,
  isAuthPath,
  parseWebSessionCookieInfo,
  resolveCsrfHeader,
  rewriteSetCookie,
} from "@/lib/api/bff";

describe("buildForwardCookieHeader", () => {
  it("solo reenvia las cookies de sesion de GoFlex", () => {
    const cookies = new Map<string, string>([
      ["goflex_access", "access-1"],
      ["goflex_refresh", "refresh-1"],
      ["goflex_csrf", "csrf-1"],
      ["otra", "valor"],
    ]);
    expect(buildForwardCookieHeader((name) => cookies.get(name))).toBe(
      "goflex_access=access-1; goflex_refresh=refresh-1",
    );
  });

  it("devuelve null cuando no hay cookies de sesion", () => {
    expect(buildForwardCookieHeader(() => undefined)).toBeNull();
  });

  it("omite cookies vacias", () => {
    const cookies = new Map<string, string>([["goflex_access", ""]]);
    expect(buildForwardCookieHeader((name) => cookies.get(name))).toBeNull();
  });
});

describe("rewriteSetCookie", () => {
  it("reescribe Path=/api/v1 a / conservando atributos", () => {
    expect(
      rewriteSetCookie(
        "goflex_access=abc; Path=/api/v1; Max-Age=900; Secure; HttpOnly; SameSite=strict",
      ),
    ).toBe(
      "goflex_access=abc; Max-Age=900; Secure; HttpOnly; SameSite=strict; Path=/",
    );
  });

  it("agrega Path=/ si el backend no lo envio", () => {
    expect(rewriteSetCookie("goflex_refresh=xyz; HttpOnly")).toBe(
      "goflex_refresh=xyz; HttpOnly; Path=/",
    );
  });

  it("devuelve sin cambios una cabecera invalida", () => {
    expect(rewriteSetCookie("invalida")).toBe("invalida");
    expect(rewriteSetCookie("")).toBe("");
  });
});

describe("parseWebSessionCookieInfo", () => {
  const now = Date.parse("2026-12-27T00:00:00.000Z");

  it("extrae el token CSRF y la vigencia desde absolute_expires_at", () => {
    expect(
      parseWebSessionCookieInfo(
        {
          csrf_token: "csrf-1",
          absolute_expires_at: "2026-12-27T00:10:00.000Z",
        },
        now,
      ),
    ).toEqual({ csrfToken: "csrf-1", maxAgeSeconds: 600 });
  });

  it("rechaza payloads que no son objetos o sin token CSRF", () => {
    expect(parseWebSessionCookieInfo(null, now)).toBeNull();
    expect(parseWebSessionCookieInfo([], now)).toBeNull();
    expect(parseWebSessionCookieInfo({ csrf_token: "" }, now)).toBeNull();
    expect(parseWebSessionCookieInfo({ csrf_token: 123 }, now)).toBeNull();
  });

  it("deja la vigencia nula si la fecha es invalida o falta", () => {
    expect(
      parseWebSessionCookieInfo(
        { csrf_token: "csrf-1", absolute_expires_at: "no-es-fecha" },
        now,
      ),
    ).toEqual({ csrfToken: "csrf-1", maxAgeSeconds: null });
    expect(
      parseWebSessionCookieInfo(
        { csrf_token: "csrf-1", absolute_expires_at: 123 },
        now,
      ),
    ).toEqual({ csrfToken: "csrf-1", maxAgeSeconds: null });
    expect(parseWebSessionCookieInfo({ csrf_token: "csrf-1" }, now)).toEqual({
      csrfToken: "csrf-1",
      maxAgeSeconds: null,
    });
  });

  it("limita la vigencia a cero cuando la sesion ya vencio", () => {
    expect(
      parseWebSessionCookieInfo(
        {
          csrf_token: "csrf-1",
          absolute_expires_at: "2026-12-26T23:59:59.000Z",
        },
        now,
      ),
    ).toEqual({ csrfToken: "csrf-1", maxAgeSeconds: 0 });
  });
});

describe("cookies CSRF del BFF", () => {
  it("construye la cookie httpOnly con atributos de seguridad", () => {
    expect(buildCsrfCookie("csrf-1", 600)).toBe(
      "goflex_csrf=csrf-1; Path=/; HttpOnly; SameSite=Strict; Secure; Max-Age=600",
    );
  });

  it("omite Max-Age cuando no hay vigencia conocida", () => {
    const cookie = buildCsrfCookie("csrf-1", null);
    expect(cookie).toBe("goflex_csrf=csrf-1; Path=/; HttpOnly; SameSite=Strict; Secure");
  });

  it("expira la cookie CSRF al cerrar la sesion", () => {
    const cookie = clearCsrfCookie();
    expect(cookie).toContain("goflex_csrf=;");
    expect(cookie).toContain("Max-Age=0");
    expect(cookie).toContain("Path=/");
    expect(cookie).toContain("HttpOnly");
  });

  it("expira las cookies httpOnly de sesion", () => {
    const cookies = clearSessionCookies();
    expect(cookies).toHaveLength(2);
    expect(cookies[0]).toContain("goflex_access=;");
    expect(cookies[1]).toContain("goflex_refresh=;");
    for (const cookie of cookies) {
      expect(cookie).toContain("Path=/");
      expect(cookie).toContain("HttpOnly");
      expect(cookie).toContain("SameSite=Strict");
      expect(cookie).toContain("Secure");
      expect(cookie).toContain("Max-Age=0");
    }
  });
});

describe("hasSensitiveQuery", () => {
  it("acepta consultas sin datos sensibles", () => {
    expect(hasSensitiveQuery("")).toBe(false);
    expect(hasSensitiveQuery("?page=1&tracking_code=4212345678")).toBe(false);
    expect(hasSensitiveQuery("?search=distribuidora+sur&external_id=EXT-1")).toBe(
      false,
    );
  });

  it("detecta tokens y credenciales en la query", () => {
    expect(hasSensitiveQuery("?token=abc")).toBe(true);
    expect(hasSensitiveQuery("?access_token=abc")).toBe(true);
    expect(hasSensitiveQuery("?csrf=abc")).toBe(true);
    expect(hasSensitiveQuery("?password=secreta")).toBe(true);
    expect(hasSensitiveQuery("?api_key=123")).toBe(true);
    expect(hasSensitiveQuery("?session_id=123")).toBe(true);
    expect(hasSensitiveQuery("?jwt=abc")).toBe(true);
    expect(hasSensitiveQuery("?authorization=Bearer+x")).toBe(true);
    expect(hasSensitiveQuery("?secret=123")).toBe(true);
    expect(hasSensitiveQuery("?passwd=123")).toBe(true);
    expect(hasSensitiveQuery("?credential=123")).toBe(true);
    expect(hasSensitiveQuery("?apikey=123")).toBe(true);
  });

  it("detecta claves de usuario o contrasena sin distinguir mayusculas", () => {
    expect(hasSensitiveQuery("?USER=ana")).toBe(true);
    expect(hasSensitiveQuery("?username=ana")).toBe(true);
    expect(hasSensitiveQuery("?usuario=ana")).toBe(true);
    expect(hasSensitiveQuery("?clave=123")).toBe(true);
    expect(hasSensitiveQuery("?contrasena=123")).toBe(true);
  });

  it("ignora parametros con clave vacia", () => {
    expect(hasSensitiveQuery("?=valor&page=1")).toBe(false);
  });
});

describe("resolveCsrfHeader", () => {
  it("prioriza la cabecera enviada por el cliente", () => {
    expect(resolveCsrfHeader("  header-token  ", "cookie-token")).toBe(
      "header-token",
    );
  });

  it("usa la cookie httpOnly como respaldo", () => {
    expect(resolveCsrfHeader(null, "cookie-token")).toBe("cookie-token");
    expect(resolveCsrfHeader("   ", "cookie-token")).toBe("cookie-token");
    expect(resolveCsrfHeader("x".repeat(257), "cookie-token")).toBe(
      "cookie-token",
    );
  });

  it("devuelve null si no hay un token valido", () => {
    expect(resolveCsrfHeader(null, null)).toBeNull();
    expect(resolveCsrfHeader("", undefined)).toBeNull();
    expect(resolveCsrfHeader("x".repeat(257), "y".repeat(300))).toBeNull();
  });
});

describe("isAuthPath", () => {
  it("identifica las rutas de sesion", () => {
    expect(isAuthPath("/auth/web/login")).toBe(true);
    expect(isAuthPath("/auth/web/refresh")).toBe(true);
    expect(isAuthPath("/auth/logout")).toBe(true);
    expect(isAuthPath("/packages")).toBe(false);
  });
});
