package com.goflex.deposit.ui

import java.time.Instant
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException
import java.util.Locale

private val TIMESTAMP_FORMAT =
    DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm", Locale.forLanguageTag("es-AR"))

/** SQLite/UTC en el backend: se muestra en la zona horaria del teléfono. */
fun formatTimestamp(iso: String?): String {
    if (iso.isNullOrBlank()) return "—"
    val formatter = TIMESTAMP_FORMAT.withZone(ZoneId.systemDefault())
    return try {
        formatter.format(Instant.parse(iso))
    } catch (e: DateTimeParseException) {
        try {
            formatter.format(OffsetDateTime.parse(iso))
        } catch (e2: DateTimeParseException) {
            iso
        }
    }
}

fun sourceLabel(source: String?): String = when (source) {
    "qr" -> "Escaneo QR"
    "manual" -> "Carga manual"
    else -> source ?: "—"
}

fun statusLabel(status: String?): String = when (status) {
    "received", "in_warehouse" -> "En depósito"
    "pending_inbound" -> "Pendiente ingreso"
    "assigned" -> "Asignado"
    "in_transit" -> "En ruta"
    "delivered" -> "Entregado"
    "failed" -> "Fallido"
    "returned" -> "Devuelto"
    else -> status ?: "—"
}
