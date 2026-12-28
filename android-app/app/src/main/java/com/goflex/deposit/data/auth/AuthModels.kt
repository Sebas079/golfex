package com.goflex.deposit.data.auth

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.time.OffsetDateTime

/**
 * Contratos de autenticacion Android (SPEC-006, openapi v2.0.0).
 * Los nombres y campos replican `docs/architecture/openapi.yaml`; nunca se
 * declara el canal desde el cliente (RF-014): lo determina el endpoint.
 */

@Serializable
data class AuthUser(
    val id: String,
    val username: String,
    @SerialName("display_name") val displayName: String,
    val role: String,
    @SerialName("must_change_password") val mustChangePassword: Boolean,
)

@Serializable
data class LoginRequest(
    val username: String,
    val password: String,
)

@Serializable
data class RefreshTokenRequest(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class ChangePasswordRequest(
    @SerialName("current_password") val currentPassword: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class TokenPairResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("access_token_expires_at") val accessTokenExpiresAt: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("refresh_token_expires_at") val refreshTokenExpiresAt: String,
    @SerialName("absolute_expires_at") val absoluteExpiresAt: String,
    val user: AuthUser,
)

/** Sesion Android validada con expiraciones en epoch segundos (UTC). */
data class AuthSession(
    val accessToken: String,
    val refreshToken: String,
    val accessExpiresAt: Long,
    val refreshExpiresAt: Long,
    val absoluteExpiresAt: Long,
    val user: AuthUser,
)

/**
 * Convierte el par de tokens del servidor en una sesion local. Devuelve null
 * si el cuerpo no cumple el contrato o las fechas no son ISO-8601 validas.
 */
fun TokenPairResponse.toAuthSession(): AuthSession? {
    if (accessToken.isBlank() || refreshToken.isBlank()) return null
    val accessExpires = parseEpochSeconds(accessTokenExpiresAt) ?: return null
    val refreshExpires = parseEpochSeconds(refreshTokenExpiresAt) ?: return null
    val absoluteExpires = parseEpochSeconds(absoluteExpiresAt) ?: return null
    return AuthSession(
        accessToken = accessToken,
        refreshToken = refreshToken,
        accessExpiresAt = accessExpires,
        refreshExpiresAt = refreshExpires,
        absoluteExpiresAt = absoluteExpires,
        user = user,
    )
}

/** Acepta `...Z` y offsets `+00:00`/`-03:00` que emite el backend. */
fun parseEpochSeconds(value: String): Long? =
    runCatching { OffsetDateTime.parse(value.trim()).toInstant().epochSecond }.getOrNull()
