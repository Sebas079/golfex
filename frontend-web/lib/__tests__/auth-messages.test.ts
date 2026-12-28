import { describe, expect, it } from "vitest";

import {
  AUTH_MESSAGES,
  describeApiFailure,
  describeLoginFailure,
} from "@/lib/auth/messages";

describe("describeLoginFailure", () => {
  it("usa el mensaje generico ante credenciales invalidas", () => {
    const feedback = describeLoginFailure(401, {
      code: "invalid_credentials",
      detail: "El usuario no existe",
      correlation_id: "corr-1",
    });

    expect(feedback.tone).toBe("error");
    expect(feedback.title).toBe("No se pudo iniciar sesión");
    expect(feedback.message).toBe(AUTH_MESSAGES.invalidCredentials);
    expect(feedback.correlationId).toBe("corr-1");
    expect(feedback.message).not.toContain("no existe");
  });

  it("mantiene el mensaje generico para cuenta inactiva o bloqueada", () => {
    const inactive = describeLoginFailure(401, {
      code: "invalid_credentials",
      detail: "La cuenta está inactiva.",
    });
    const locked = describeLoginFailure(401, {
      code: "invalid_credentials",
      detail: "La cuenta está bloqueada temporalmente.",
    });

    expect(inactive.message).toBe(AUTH_MESSAGES.invalidCredentials);
    expect(locked.message).toBe(AUTH_MESSAGES.invalidCredentials);
    expect(inactive.correlationId).toBeNull();
  });

  it("avisa el limite de tasa con un tono de advertencia", () => {
    const feedback = describeLoginFailure(429, {
      code: "rate_limited",
      title: "Demasiados intentos",
      correlation_id: "corr-429",
    });

    expect(feedback.tone).toBe("warning");
    expect(feedback.title).toBe("Demasiados intentos");
    expect(feedback.message).toBe(AUTH_MESSAGES.rateLimited);
    expect(feedback.correlationId).toBe("corr-429");
  });

  it("tambien reconoce rate_limited aunque el status no sea 429", () => {
    const feedback = describeLoginFailure(400, { code: "rate_limited" });
    expect(feedback.tone).toBe("warning");
    expect(feedback.message).toBe(AUTH_MESSAGES.rateLimited);
  });

  it("delega errores restantes en describeApiFailure", () => {
    const csrf = describeLoginFailure(403, { code: "csrf_invalid" });
    expect(csrf.title).toBe("Token de seguridad inválido");
    expect(csrf.message).toBe(AUTH_MESSAGES.csrfInvalid);

    const network = describeLoginFailure(0, null);
    expect(network.title).toBe("Sin conexión");
    expect(network.message).toBe(AUTH_MESSAGES.network);
  });
});

describe("describeApiFailure", () => {
  it("informa el error de red con status 0", () => {
    const feedback = describeApiFailure(0, null);
    expect(feedback).toEqual({
      tone: "error",
      title: "Sin conexión",
      message: AUTH_MESSAGES.network,
      correlationId: null,
    });
  });

  it("informa token CSRF invalido sin modificar datos", () => {
    const feedback = describeApiFailure(403, {
      code: "csrf_invalid",
      detail: "La operación requiere un token CSRF válido para la sesión actual.",
      correlation_id: "  corr-csrf  ",
    });

    expect(feedback.title).toBe("Token de seguridad inválido");
    expect(feedback.message).toBe(AUTH_MESSAGES.csrfInvalid);
    expect(feedback.correlationId).toBe("corr-csrf");
  });

  it("traduce el rechazo de origen CORS no permitido", () => {
    const feedback = describeApiFailure(403, {
      code: "forbidden",
      detail: "El origen de la solicitud no está permitido.",
    });

    expect(feedback.title).toBe("Acceso denegado");
    expect(feedback.message).toBe(AUTH_MESSAGES.originNotAllowed);
  });

  it("muestra el detalle de permiso denegado o el fallback", () => {
    const detail = describeApiFailure(403, {
      code: "forbidden",
      detail: "El usuario no tiene permiso para realizar esta operación.",
    });
    expect(detail.message).toBe(
      "El usuario no tiene permiso para realizar esta operación.",
    );

    const fallback = describeApiFailure(403, { code: "forbidden" });
    expect(fallback.message).toBe(AUTH_MESSAGES.forbidden);
  });

  it("trata el 401 como sesion vencida o revocada", () => {
    const feedback = describeApiFailure(401, { code: "unauthorized" });
    expect(feedback.title).toBe("Sesión no válida");
    expect(feedback.message).toBe(AUTH_MESSAGES.sessionExpired);
  });

  it("usa el detalle del problema para el resto de errores", () => {
    const withDetail = describeApiFailure(500, {
      code: "internal_error",
      detail: "No se pudo completar la operación.",
      correlation_id: "   ",
    });
    expect(withDetail.title).toBe("No se pudo completar la operación");
    expect(withDetail.message).toBe("No se pudo completar la operación.");
    expect(withDetail.correlationId).toBeNull();

    const withoutProblem = describeApiFailure(500, null);
    expect(withoutProblem.message).toBe(AUTH_MESSAGES.unexpected);
  });
});
