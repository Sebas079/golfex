import { describe, expect, it } from "vitest";

import { parseQrPayload } from "@/lib/qr/parse";

describe("parseQrPayload", () => {
  it("interpreta un QR en JSON", () => {
    const result = parseQrPayload(
      JSON.stringify({
        id: "4212345678",
        sender_id: "ML-SENDER-99887",
        hash_code: "a3f1c9d2e5b7",
        security_digit: "0421",
      }),
    );

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value).toEqual({
        id: "4212345678",
        sender_id: "ML-SENDER-99887",
        hash_code: "a3f1c9d2e5b7",
        security_digit: "0421",
      });
    }
  });

  it("normaliza los campos ausentes a null", () => {
    const result = parseQrPayload('{"id":"4212345679"}');

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.sender_id).toBeNull();
      expect(result.value.hash_code).toBeNull();
      expect(result.value.security_digit).toBeNull();
    }
  });

  it("interpreta lineas clave:valor", () => {
    const result = parseQrPayload(
      "id: 4212345678\nsender_id: ML-SENDER-99887\nsecurity_digit: 0421",
    );

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.id).toBe("4212345678");
      expect(result.value.sender_id).toBe("ML-SENDER-99887");
      expect(result.value.security_digit).toBe("0421");
    }
  });

  it("interpreta clave=valor separado por punto y coma", () => {
    const result = parseQrPayload("id=4212345678;sender_id=ML-1");

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.id).toBe("4212345678");
      expect(result.value.sender_id).toBe("ML-1");
    }
  });

  it("interpreta una URL con query string", () => {
    const result = parseQrPayload(
      "https://envios.mercadolibre.com/qr?id=4212345678&sender_id=ML-1",
    );

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.id).toBe("4212345678");
      expect(result.value.sender_id).toBe("ML-1");
    }
  });

  it("ignora claves desconocidas del QR", () => {
    const result = parseQrPayload(
      "id:4212345678\nversion:2\nextra:ignorar",
    );

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.id).toBe("4212345678");
    }
  });

  it("rechaza un contenido vacio", () => {
    const result = parseQrPayload("   ");

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain("Escanea");
    }
  });

  it("rechaza un QR sin identificador", () => {
    const result = parseQrPayload("sender_id: ML-1");

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain("identificador");
    }
  });

  it("rechaza un identificador sin caracteres alfanumericos", () => {
    const result = parseQrPayload('{"id":"---"}');

    expect(result.ok).toBe(false);
  });

  it("rechaza JSON mal formado", () => {
    const result = parseQrPayload('{"id":');

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain("no corresponde");
    }
  });

  it("rechaza un JSON que no es objeto", () => {
    expect(parseQrPayload('["4212345678"]').ok).toBe(false);
    expect(parseQrPayload('"4212345678"').ok).toBe(false);
  });

  it("rechaza campos con tipo incorrecto", () => {
    const result = parseQrPayload('{"id":"4212345678","sender_id":42}');

    expect(result.ok).toBe(false);
  });

  it("rechaza caracteres de control", () => {
    const result = parseQrPayload('{"id":"4212\\u00005678"}');

    expect(result.ok).toBe(false);
  });

  it("rechaza campos que superan el largo del contrato", () => {
    const result = parseQrPayload(`{"id":"${"1".repeat(129)}"}`);

    expect(result.ok).toBe(false);
  });
});
