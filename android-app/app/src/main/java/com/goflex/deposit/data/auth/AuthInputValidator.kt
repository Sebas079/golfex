package com.goflex.deposit.data.auth

import java.net.URI

/**
 * Validaciones de entrada del login/cambio de contraseña. La autorizacion y
 * la politica de contraseñas se validan igualmente en el servidor (RF-033);
 * aca solo se evita enviar peticiones mal formadas o credenciales en la URL
 * (RF-061).
 */
object AuthInputValidator {

    const val URL_REQUIRED = "Ingresá la URL del servidor."
    const val URL_SCHEME = "La URL debe empezar con http:// o https://."
    const val URL_HOST = "La URL no tiene un host válido."
    const val URL_CREDENTIALS = "La URL no debe incluir usuario ni contraseña."
    const val URL_EXTRA = "La URL base no debe incluir parámetros ni fragmentos."
    const val CREDENTIALS_REQUIRED = "Ingresá usuario y contraseña."
    const val DEV_TOKEN_REQUIRED = "Ingresá el token de desarrollo."
    const val DEV_MODE_DISABLED = "El modo de desarrollo no está disponible en este build."
    const val PASSWORD_FIELDS_REQUIRED = "Completá la contraseña actual y la nueva."
    const val PASSWORD_MISMATCH = "Las contraseñas nuevas no coinciden."

    data class UrlCheck(val normalized: String? = null, val error: String? = null) {
        val isValid: Boolean get() = error == null
    }

    fun validateBaseUrl(raw: String): UrlCheck {
        val trimmed = raw.trim()
        if (trimmed.isEmpty()) return UrlCheck(error = URL_REQUIRED)
        val uri = runCatching { URI(trimmed) }.getOrNull()
            ?: return UrlCheck(error = URL_HOST)
        val scheme = uri.scheme?.lowercase()
        if (scheme != "http" && scheme != "https") return UrlCheck(error = URL_SCHEME)
        if (!uri.userInfo.isNullOrBlank()) return UrlCheck(error = URL_CREDENTIALS)
        if (uri.rawQuery != null || uri.rawFragment != null) return UrlCheck(error = URL_EXTRA)
        if (uri.host.isNullOrBlank()) return UrlCheck(error = URL_SCHEME)
        val normalized = if (trimmed.endsWith("/")) trimmed else "$trimmed/"
        return UrlCheck(normalized = normalized)
    }

    /** RF-007: el servidor normaliza; el cliente solo quita espacios exteriores. */
    fun normalizeUsername(raw: String): String = raw.trim()

    fun validateCredentials(username: String, password: String): String? {
        if (normalizeUsername(username).isEmpty() || password.isEmpty()) {
            return CREDENTIALS_REQUIRED
        }
        return null
    }

    fun validatePasswordChange(current: String, newPassword: String, confirm: String): String? {
        if (current.isEmpty() || newPassword.isEmpty() || confirm.isEmpty()) {
            return PASSWORD_FIELDS_REQUIRED
        }
        if (newPassword != confirm) return PASSWORD_MISMATCH
        return null
    }
}
