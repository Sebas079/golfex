package com.goflex.deposit.domain

import com.goflex.deposit.data.api.ScanRequest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import java.net.URI
import java.net.URLDecoder

/**
 * Portado de `frontend-web/lib/qr/parse.ts`: misma semantica en web y mobile
 * para que un QR valido en el panel tambien lo sea en la app.
 *
 * Formatos aceptados:
 *  - JSON: {"id":"4212345678","sender_id":"ML-1", ...}
 *  - Lineas clave:valor o clave=valor separadas por \n, ; o &
 *  - URL con query string (?id=...&sender_id=...)
 *
 * La confirmacion de duplicados nunca sale del QR: la decide el operador.
 */
sealed interface QrParseResult {
    data class Valid(val payload: ScanRequest) : QrParseResult
    data class Invalid(val message: String) : QrParseResult
}

object QrParser {

    private const val MAX_ID = 128
    private const val MAX_SENDER = 128
    private const val MAX_HASH = 256
    private const val MAX_SECURITY = 16

    private val FIELDS = mapOf(
        "id" to MAX_ID,
        "sender_id" to MAX_SENDER,
        "hash_code" to MAX_HASH,
        "security_digit" to MAX_SECURITY,
    )

    private val ALPHANUMERIC = Regex("[A-Za-z0-9]")

    const val EMPTY_MESSAGE = "Escaneá o pegá el contenido del QR."
    const val INVALID_MESSAGE = "El código escaneado no corresponde a un paquete válido."
    const val MISSING_ID_MESSAGE = "El código no contiene un identificador de paquete válido."

    private val json = Json { ignoreUnknownKeys = true }

    fun parse(raw: String?): QrParseResult {
        val text = raw?.trim().orEmpty()
        if (text.isEmpty()) return QrParseResult.Invalid(EMPTY_MESSAGE)
        if (text.contains('\u0000')) return QrParseResult.Invalid(INVALID_MESSAGE)

        return when {
            text.startsWith("{") -> fromJson(text)
            text.startsWith("[") -> QrParseResult.Invalid(INVALID_MESSAGE)
            text.startsWith("http://", ignoreCase = true) ||
                text.startsWith("https://", ignoreCase = true) -> fromUrl(text)
            else -> fromDelimited(text)
        }
    }

    private fun fromJson(text: String): QrParseResult {
        val element = runCatching { json.parseToJsonElement(text) }.getOrNull()
            ?: return QrParseResult.Invalid(INVALID_MESSAGE)
        val obj = runCatching { element.jsonObject }.getOrNull()
            ?: return QrParseResult.Invalid(INVALID_MESSAGE)
        return fromObject(obj)
    }

    private fun fromObject(obj: JsonObject): QrParseResult {
        val values = mutableMapOf<String, String?>()
        for ((field, limit) in FIELDS) {
            val element = obj[field]
            val value = when {
                element == null || element is JsonNull -> null
                element is JsonPrimitive && element.isString -> element.content
                else -> return QrParseResult.Invalid(INVALID_MESSAGE)
            }
            val checked = readField(value, limit)
            if (checked.invalid) return QrParseResult.Invalid(INVALID_MESSAGE)
            values[field] = checked.value
        }
        return build(values)
    }

    private fun fromUrl(raw: String): QrParseResult {
        val uri = runCatching { URI(raw) }.getOrNull()
            ?: return QrParseResult.Invalid(INVALID_MESSAGE)
        val params = parseQuery(uri.rawQuery)
        val values = mutableMapOf<String, String?>()
        for ((field, limit) in FIELDS) {
            val checked = readField(params[field], limit)
            if (checked.invalid) return QrParseResult.Invalid(INVALID_MESSAGE)
            values[field] = checked.value
        }
        return build(values)
    }

    private fun fromDelimited(text: String): QrParseResult {
        val values = mutableMapOf<String, String?>()
        for (pair in text.split(Regex("[\\n\\r;&]+"))) {
            val trimmed = pair.trim()
            if (trimmed.isEmpty()) continue
            val separator = when {
                trimmed.indexOf('=') > 0 -> trimmed.indexOf('=')
                trimmed.indexOf(':') > 0 -> trimmed.indexOf(':')
                else -> -1
            }
            if (separator <= 0) continue
            val key = trimmed.substring(0, separator).trim().lowercase()
            val limit = FIELDS[key] ?: continue
            val checked = readField(trimmed.substring(separator + 1).trim(), limit)
            if (checked.invalid) return QrParseResult.Invalid(INVALID_MESSAGE)
            values[key] = checked.value
        }
        return build(values)
    }

    private fun build(values: Map<String, String?>): QrParseResult {
        val id = values["id"]?.takeIf { it.isNotEmpty() }
        if (id == null || !ALPHANUMERIC.containsMatchIn(id)) {
            return QrParseResult.Invalid(MISSING_ID_MESSAGE)
        }
        return QrParseResult.Valid(
            ScanRequest(
                id = id,
                senderId = values["sender_id"],
                hashCodeValue = values["hash_code"],
                securityDigit = values["security_digit"],
            ),
        )
    }

    /** Ausente o vacio es valido (nulo); fuera de limite o con controles no. */
    private fun readField(raw: String?, limit: Int): Field {
        if (raw == null) return Field(null)
        val value = raw.trim()
        if (value.isEmpty()) return Field(null)
        if (value.length > limit) return Field(null, invalid = true)
        if (value.any { it.code < 32 || it.code == 127 }) return Field(null, invalid = true)
        return Field(value)
    }

    private data class Field(val value: String?, val invalid: Boolean = false)

    private fun parseQuery(rawQuery: String?): Map<String, String> {
        if (rawQuery.isNullOrBlank()) return emptyMap()
        return rawQuery.split("&").mapNotNull { part ->
            val index = part.indexOf('=')
            if (index <= 0) null
            else decode(part.substring(0, index)) to decode(part.substring(index + 1))
        }.toMap()
    }

    private fun decode(value: String): String =
        runCatching { URLDecoder.decode(value, "UTF-8") }.getOrDefault(value)
}
