import type { ScanReceptionRequest } from "@/lib/api/schemas";

/**
 * Interpreta el contenido crudo del QR de Mercado Libre y lo convierte en el
 * cuerpo que espera `POST /receptions/scan`.
 *
 * Formatos aceptados:
 * - JSON: `{"id":"4212345678","sender_id":"ML-1", ...}`
 * - Lineas `clave:valor` o `clave=valor` separadas por salto de linea, `;` o `&`
 * - URL con query string (`?id=...&sender_id=...`)
 *
 * La confirmacion de duplicados nunca se toma del QR: es una decision
 * explicita del operador (RF-005/RF-006).
 */

export type QrParseResult =
  | { readonly ok: true; readonly value: ScanReceptionRequest }
  | { readonly ok: false; readonly message: string };

const FIELD_LIMITS = {
  id: 128,
  sender_id: 128,
  hash_code: 256,
  security_digit: 16,
} as const;

type QrField = keyof typeof FIELD_LIMITS;

const FIELDS = Object.keys(FIELD_LIMITS) as QrField[];

const INVALID_MESSAGE = "El codigo escaneado no corresponde a un paquete valido.";
const MISSING_ID_MESSAGE =
  "El codigo no contiene un identificador de paquete valido.";

interface FieldResult {
  readonly ok: boolean;
  readonly value: string | null;
}

function isQrField(key: string): key is QrField {
  return (FIELDS as readonly string[]).includes(key);
}

function hasControlChars(value: string): boolean {
  return Array.from(value).some((char) => {
    const code = char.codePointAt(0) ?? 0;
    return code < 32 || code === 127;
  });
}

function readField(field: QrField, raw: unknown): FieldResult {
  if (raw === undefined || raw === null) {
    return { ok: true, value: null };
  }
  if (typeof raw !== "string") {
    return { ok: false, value: null };
  }
  const value = raw.trim();
  if (!value) {
    return { ok: true, value: null };
  }
  if (value.length > FIELD_LIMITS[field] || hasControlChars(value)) {
    return { ok: false, value: null };
  }
  return { ok: true, value };
}

function build(
  values: Partial<Record<QrField, string | null>>,
): QrParseResult {
  const id = values.id ?? null;
  if (!id || !/[a-zA-Z0-9]/.test(id)) {
    return { ok: false, message: MISSING_ID_MESSAGE };
  }
  return {
    ok: true,
    value: {
      id,
      sender_id: values.sender_id ?? null,
      hash_code: values.hash_code ?? null,
      security_digit: values.security_digit ?? null,
    },
  };
}

function fromObject(source: Record<string, unknown>): QrParseResult {
  const values: Partial<Record<QrField, string | null>> = {};
  for (const field of FIELDS) {
    const result = readField(field, source[field]);
    if (!result.ok) {
      return { ok: false, message: INVALID_MESSAGE };
    }
    values[field] = result.value;
  }
  return build(values);
}

function fromUrl(url: URL): QrParseResult {
  const values: Partial<Record<QrField, string | null>> = {};
  for (const field of FIELDS) {
    const result = readField(field, url.searchParams.get(field));
    if (!result.ok) {
      return { ok: false, message: INVALID_MESSAGE };
    }
    values[field] = result.value;
  }
  return build(values);
}

function fromDelimited(text: string): QrParseResult {
  const pairs = text
    .split(/[\n\r;&]+/)
    .map((pair) => pair.trim())
    .filter(Boolean);

  const values: Partial<Record<QrField, string | null>> = {};
  for (const pair of pairs) {
    const equalsAt = pair.indexOf("=");
    const colonAt = pair.indexOf(":");
    const separator = equalsAt >= 0 ? equalsAt : colonAt;
    if (separator <= 0) {
      continue;
    }
    const key = pair.slice(0, separator).trim().toLowerCase();
    if (!isQrField(key)) {
      continue;
    }
    const result = readField(key, pair.slice(separator + 1).trim());
    if (!result.ok) {
      return { ok: false, message: INVALID_MESSAGE };
    }
    values[key] = result.value;
  }
  return build(values);
}

export function parseQrPayload(raw: string): QrParseResult {
  const text = raw.trim();
  if (!text) {
    return { ok: false, message: "Escanea o pega el contenido del QR." };
  }
  if (text.includes("\u0000")) {
    return { ok: false, message: INVALID_MESSAGE };
  }

  if (text.startsWith("{")) {
    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
    } catch {
      return { ok: false, message: INVALID_MESSAGE };
    }
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return { ok: false, message: INVALID_MESSAGE };
    }
    return fromObject(parsed as Record<string, unknown>);
  }

  if (text.startsWith("[")) {
    return { ok: false, message: INVALID_MESSAGE };
  }

  if (/^https?:\/\//i.test(text)) {
    try {
      return fromUrl(new URL(text));
    } catch {
      return { ok: false, message: INVALID_MESSAGE };
    }
  }

  return fromDelimited(text);
}
