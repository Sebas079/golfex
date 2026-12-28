import { problemMessage, type Problem } from "@/lib/http/problem";

/**
 * Textos centralizados del acceso web (SPEC-006).
 * Los rechazos de login usan siempre mensajes genericos para no revelar si
 * el usuario existe, esta inactivo o bloqueado (RF-005, RF-006, RF-024).
 */
export const AUTH_MESSAGES = {
  invalidCredentials: "Usuario o contraseña incorrectos.",
  lockoutHint:
    "Tras 5 intentos fallidos consecutivos, la cuenta se bloquea temporalmente durante 15 minutos.",
  rateLimited:
    "Se excedió el límite de intentos. Esperá un minuto antes de volver a intentar.",
  sessionExpired:
    "Tu sesión expiró o fue revocada. Iniciá sesión nuevamente.",
  passwordChanged:
    "Contraseña actualizada. Iniciá sesión nuevamente con tu nueva contraseña.",
  csrfInvalid:
    "La operación requiere un token de seguridad válido. Recargá la página e intentá de nuevo.",
  forbidden: "No tenés permiso para realizar esta operación.",
  originNotAllowed: "El origen de la solicitud no está permitido.",
  network:
    "No se pudo contactar al servidor. Revisá tu conexión e intentá de nuevo.",
  unexpected: "No se pudo completar la operación. Intentá nuevamente.",
} as const;

export interface ErrorFeedback {
  readonly tone: "error" | "warning";
  readonly title: string;
  readonly message: string;
  readonly correlationId: string | null;
}

function correlationOf(problem: Problem | null): string | null {
  return problem?.correlation_id?.trim() || null;
}

/**
 * Errores de permisos, CSRF, CORS/red y sesion (T-017). Todos muestran un
 * mensaje claro sin modificar datos ni exponer detalles internos.
 */
export function describeApiFailure(
  status: number,
  problem: Problem | null,
): ErrorFeedback {
  const correlationId = correlationOf(problem);

  if (status === 0) {
    return {
      tone: "error",
      title: "Sin conexión",
      message: AUTH_MESSAGES.network,
      correlationId: null,
    };
  }

  if (problem?.code === "csrf_invalid") {
    return {
      tone: "error",
      title: "Token de seguridad inválido",
      message: AUTH_MESSAGES.csrfInvalid,
      correlationId,
    };
  }

  if (status === 403) {
    const detail = problem?.detail?.trim() ?? "";
    if (/origen/i.test(detail)) {
      return {
        tone: "error",
        title: "Acceso denegado",
        message: AUTH_MESSAGES.originNotAllowed,
        correlationId,
      };
    }
    return {
      tone: "error",
      title: "Acceso denegado",
      message: detail.length > 0 ? detail : AUTH_MESSAGES.forbidden,
      correlationId,
    };
  }

  if (status === 401) {
    return {
      tone: "error",
      title: "Sesión no válida",
      message: AUTH_MESSAGES.sessionExpired,
      correlationId,
    };
  }

  return {
    tone: "error",
    title: "No se pudo completar la operación",
    message: problemMessage(problem, AUTH_MESSAGES.unexpected),
    correlationId,
  };
}

/**
 * Respuesta del login web (T-015): 401 siempre es el mensaje generico de
 * credenciales invalidas (cubre cuenta inactiva y bloqueada), 429 avisa del
 * limite de tasa y el resto delega en `describeApiFailure`.
 */
export function describeLoginFailure(
  status: number,
  problem: Problem | null,
): ErrorFeedback {
  const correlationId = correlationOf(problem);

  if (status === 401) {
    return {
      tone: "error",
      title: "No se pudo iniciar sesión",
      message: AUTH_MESSAGES.invalidCredentials,
      correlationId,
    };
  }

  if (status === 429 || problem?.code === "rate_limited") {
    return {
      tone: "warning",
      title: "Demasiados intentos",
      message: AUTH_MESSAGES.rateLimited,
      correlationId,
    };
  }

  return describeApiFailure(status, problem);
}
