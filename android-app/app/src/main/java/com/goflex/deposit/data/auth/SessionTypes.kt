package com.goflex.deposit.data.auth

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Mensajes unicos para que UI y tests compartan el mismo texto. */
object AuthMessages {
    const val SESSION_EXPIRED =
        "Tu sesión expiró o fue revocada. Iniciá sesión de nuevo."
    const val DEV_TOKEN_INVALID = "El token de desarrollo no es válido o venció."
    const val PASSWORD_CHANGED =
        "Contraseña actualizada. Iniciá sesión de nuevo."
    const val INVALID_CREDENTIALS = "Usuario o contraseña incorrectos."
    const val RATE_LIMITED =
        "Demasiados intentos de inicio de sesión. Esperá un momento y volvé a intentar."
    const val LOGIN_VALIDATION = "Revisá el usuario y la contraseña."
    const val FORBIDDEN =
        "No tenés permiso para realizar esta operación."
    const val NETWORK =
        "No se pudo conectar con el servidor. Revisá la URL y la red Wi-Fi."
    const val TIMEOUT =
        "El servidor tardó demasiado en responder. Intentá de nuevo."
    const val GENERIC =
        "Ocurrió un error inesperado. Intentá de nuevo."
    const val INVALID_SERVER_RESPONSE =
        "El servidor devolvió una respuesta inesperada. Intentá de nuevo."
}

/** Lo que la app guarda: sesion con tokens o token simple de desarrollo. */
sealed interface StoredAuth {
    data class Session(val session: AuthSession) : StoredAuth

    data class DevToken(val token: String) : StoredAuth
}

/**
 * Contrato de almacenamiento de credenciales. En produccion lo implementa
 * [com.goflex.deposit.data.SecureStore] sobre EncryptedSharedPreferences
 * respaldado por Android Keystore (RF-060). Los tests usan un fake en memoria.
 */
interface SessionStore {
    val apiBaseUrl: String

    fun saveBaseUrl(baseUrl: String)

    fun loadAuth(): StoredAuth?

    fun saveSession(session: AuthSession)

    fun saveDevToken(baseUrl: String, token: String)

    fun clearAuth()
}

/** Estado de sesion observable; la UI nunca infiere autenticacion por su cuenta. */
sealed interface SessionState {
    data class SignedOut(val notice: String? = null) : SessionState

    data class SignedIn(val user: AuthUser?, val devToken: Boolean = false) : SessionState

    data class PasswordChangeRequired(val user: AuthUser) : SessionState
}

class SessionStateHolder(initial: SessionState) {
    private val _state = MutableStateFlow(initial)
    val state: StateFlow<SessionState> = _state.asStateFlow()

    fun set(state: SessionState) {
        _state.value = state
    }
}

object SessionRestore {
    /**
     * Restaura la sesion al abrir la app. Respeta la vigencia absoluta emitida
     * por el servidor (RF-013) y descarta sesiones vencidas sin tocar la red.
     */
    fun restore(
        store: SessionStore,
        nowEpochSeconds: Long,
        allowDevToken: Boolean,
    ): SessionState {
        return when (val auth = store.loadAuth()) {
            null -> SessionState.SignedOut()

            is StoredAuth.DevToken -> {
                if (allowDevToken) {
                    SessionState.SignedIn(user = null, devToken = true)
                } else {
                    store.clearAuth()
                    SessionState.SignedOut()
                }
            }

            is StoredAuth.Session -> {
                val session = auth.session
                when {
                    isSessionExpired(session, nowEpochSeconds) -> {
                        store.clearAuth()
                        SessionState.SignedOut(AuthMessages.SESSION_EXPIRED)
                    }

                    session.user.mustChangePassword ->
                        SessionState.PasswordChangeRequired(session.user)

                    else -> SessionState.SignedIn(session.user)
                }
            }
        }
    }
}

/** Vigencia absoluta de sesion (30 dias Android) sin extenderla localmente. */
fun isSessionExpired(session: AuthSession, nowEpochSeconds: Long): Boolean =
    nowEpochSeconds >= session.absoluteExpiresAt

fun isRefreshExpired(session: AuthSession, nowEpochSeconds: Long): Boolean =
    nowEpochSeconds >= session.refreshExpiresAt
