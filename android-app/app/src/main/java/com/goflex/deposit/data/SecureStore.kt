@file:Suppress("DEPRECATION")

package com.goflex.deposit.data

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.goflex.deposit.BuildConfig
import com.goflex.deposit.data.auth.AuthSession
import com.goflex.deposit.data.auth.AuthUser
import com.goflex.deposit.data.auth.SessionStore
import com.goflex.deposit.data.auth.StoredAuth

/**
 * Unico almacenamiento de tokens y URL del servidor. Usa
 * EncryptedSharedPreferences (AES-256-SIV para claves, AES-256-GCM para
 * valores) con una clave maestra respaldada por Android Keystore (RF-060).
 *
 * Nunca se escriben tokens, contraseñas ni refresh tokens en logs ni en
 * SharedPreferences sin cifrar. El archivo `goflex_secure.xml` esta excluido
 * de backup/transferencia en `data_extraction_rules.xml`.
 */
@Suppress("DEPRECATION")
class SecureStore(context: Context) : SessionStore {

    private val masterKey: MasterKey = MasterKey.Builder(context)
        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
        .build()

    private val prefs: SharedPreferences = EncryptedSharedPreferences.create(
        context,
        FILE_NAME,
        masterKey,
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )

    override val apiBaseUrl: String
        get() = prefs.getString(KEY_BASE_URL, null)
            ?.takeIf { it.isNotBlank() }
            ?: BuildConfig.DEFAULT_API_BASE_URL

    override fun saveBaseUrl(baseUrl: String) {
        prefs.edit(commit = true) { putString(KEY_BASE_URL, normalizeBaseUrl(baseUrl)) }
    }

    override fun loadAuth(): StoredAuth? {
        val access = prefs.getString(KEY_ACCESS_TOKEN, null)?.takeIf { it.isNotBlank() }
            ?: return null
        val mode = prefs.getString(KEY_AUTH_MODE, null)
        val refresh = prefs.getString(KEY_REFRESH_TOKEN, null)?.takeIf { it.isNotBlank() }
        if (mode == MODE_DEV || (mode == null && refresh == null)) {
            // Token simple de desarrollo (o token legado de SPEC-001): sin refresh.
            return StoredAuth.DevToken(access)
        }
        if (refresh == null) return null

        val accessExpires = prefs.getLong(KEY_ACCESS_EXPIRES, 0L)
        val refreshExpires = prefs.getLong(KEY_REFRESH_EXPIRES, 0L)
        val absoluteExpires = prefs.getLong(KEY_ABSOLUTE_EXPIRES, 0L)
        val userId = prefs.getString(KEY_USER_ID, null) ?: return null
        val username = prefs.getString(KEY_USERNAME, null) ?: return null
        val displayName = prefs.getString(KEY_DISPLAY_NAME, null) ?: return null
        val role = prefs.getString(KEY_ROLE, null) ?: return null
        if (accessExpires <= 0L || refreshExpires <= 0L || absoluteExpires <= 0L) return null

        return StoredAuth.Session(
            AuthSession(
                accessToken = access,
                refreshToken = refresh,
                accessExpiresAt = accessExpires,
                refreshExpiresAt = refreshExpires,
                absoluteExpiresAt = absoluteExpires,
                user = AuthUser(
                    id = userId,
                    username = username,
                    displayName = displayName,
                    role = role,
                    mustChangePassword = prefs.getBoolean(KEY_MUST_CHANGE_PASSWORD, false),
                ),
            ),
        )
    }

    override fun saveSession(session: AuthSession) {
        prefs.edit(commit = true) {
            putString(KEY_AUTH_MODE, MODE_SESSION)
            putString(KEY_ACCESS_TOKEN, session.accessToken)
            putString(KEY_REFRESH_TOKEN, session.refreshToken)
            putLong(KEY_ACCESS_EXPIRES, session.accessExpiresAt)
            putLong(KEY_REFRESH_EXPIRES, session.refreshExpiresAt)
            putLong(KEY_ABSOLUTE_EXPIRES, session.absoluteExpiresAt)
            putString(KEY_USER_ID, session.user.id)
            putString(KEY_USERNAME, session.user.username)
            putString(KEY_DISPLAY_NAME, session.user.displayName)
            putString(KEY_ROLE, session.user.role)
            putBoolean(KEY_MUST_CHANGE_PASSWORD, session.user.mustChangePassword)
        }
    }

    override fun saveDevToken(baseUrl: String, token: String) {
        prefs.edit(commit = true) {
            putString(KEY_BASE_URL, normalizeBaseUrl(baseUrl))
            clearSessionKeys()
            putString(KEY_AUTH_MODE, MODE_DEV)
            putString(KEY_ACCESS_TOKEN, token)
        }
    }

    override fun clearAuth() {
        prefs.edit(commit = true) { clearSessionKeys() }
    }

    private fun SharedPreferences.Editor.clearSessionKeys() {
        remove(KEY_AUTH_MODE)
        remove(KEY_ACCESS_TOKEN)
        remove(KEY_REFRESH_TOKEN)
        remove(KEY_ACCESS_EXPIRES)
        remove(KEY_REFRESH_EXPIRES)
        remove(KEY_ABSOLUTE_EXPIRES)
        remove(KEY_USER_ID)
        remove(KEY_USERNAME)
        remove(KEY_DISPLAY_NAME)
        remove(KEY_ROLE)
        remove(KEY_MUST_CHANGE_PASSWORD)
    }

    companion object {
        private const val FILE_NAME = "goflex_secure"
        private const val KEY_BASE_URL = "api_base_url"
        private const val KEY_AUTH_MODE = "auth_mode"
        private const val KEY_ACCESS_TOKEN = "access_token"
        private const val KEY_REFRESH_TOKEN = "refresh_token"
        private const val KEY_ACCESS_EXPIRES = "access_expires_at"
        private const val KEY_REFRESH_EXPIRES = "refresh_expires_at"
        private const val KEY_ABSOLUTE_EXPIRES = "absolute_expires_at"
        private const val KEY_USER_ID = "user_id"
        private const val KEY_USERNAME = "username"
        private const val KEY_DISPLAY_NAME = "display_name"
        private const val KEY_ROLE = "role"
        private const val KEY_MUST_CHANGE_PASSWORD = "must_change_password"
        private const val MODE_SESSION = "session"
        private const val MODE_DEV = "dev"

        /** Retrofit exige que la base termine en `/`. */
        fun normalizeBaseUrl(value: String): String {
            val trimmed = value.trim()
            return if (trimmed.endsWith("/")) trimmed else "$trimmed/"
        }
    }
}
