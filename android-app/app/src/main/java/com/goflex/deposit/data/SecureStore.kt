@file:Suppress("DEPRECATION")

package com.goflex.deposit.data

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.goflex.deposit.BuildConfig

/**
 * URL y token del operador. El token se guarda con EncryptedSharedPreferences
 * (AES-256) y nunca se escribe en logs ni en el repositorio: en el MVP se carga
 * a mano porque el login real llega con SPEC-006.
 *
 * La libreria esta deprecada por AndroidX; se mantiene porque los estandares
 * 4.3/7 la aceptan y migrar a Keystore directo queda para SPEC-006.
 */
@Suppress("DEPRECATION")
class SecureStore(context: Context) {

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

    val apiBaseUrl: String
        get() = prefs.getString(KEY_BASE_URL, null)
            ?.takeIf { it.isNotBlank() }
            ?: BuildConfig.DEFAULT_API_BASE_URL

    val token: String?
        get() = prefs.getString(KEY_TOKEN, null)?.takeIf { it.isNotBlank() }

    val isConfigured: Boolean
        get() = !token.isNullOrBlank()

    fun save(baseUrl: String, token: String) {
        prefs.edit {
            putString(KEY_BASE_URL, normalizeBaseUrl(baseUrl))
            putString(KEY_TOKEN, token.trim())
        }
    }

    fun saveBaseUrl(baseUrl: String) {
        prefs.edit { putString(KEY_BASE_URL, normalizeBaseUrl(baseUrl)) }
    }

    fun clearToken() {
        prefs.edit { remove(KEY_TOKEN) }
    }

    companion object {
        private const val FILE_NAME = "goflex_secure"
        private const val KEY_BASE_URL = "api_base_url"
        private const val KEY_TOKEN = "access_token"

        /** Retrofit exige que la base termine en `/`. */
        fun normalizeBaseUrl(value: String): String {
            val trimmed = value.trim()
            return if (trimmed.endsWith("/")) trimmed else "$trimmed/"
        }
    }
}
