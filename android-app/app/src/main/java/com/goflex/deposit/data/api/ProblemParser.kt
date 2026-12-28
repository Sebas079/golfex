package com.goflex.deposit.data.api

import kotlinx.serialization.json.Json

private val problemJson = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = false
}

/** Parsea un RFC 7807 del backend sin exponer su contenido en logs. */
fun parseProblemJson(raw: String?): Problem? {
    if (raw.isNullOrBlank()) return null
    return runCatching { problemJson.decodeFromString<Problem>(raw) }.getOrNull()
}
