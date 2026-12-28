package com.goflex.deposit.data.auth

import com.goflex.deposit.data.api.GoflexApi
import com.goflex.deposit.data.api.Problem
import com.goflex.deposit.data.api.parseProblemJson
import kotlinx.coroutines.CancellationException
import java.io.IOException
import java.net.SocketTimeoutException

sealed interface LoginOutcome {
    data object Success : LoginOutcome

    data class Failure(val message: String) : LoginOutcome
}

sealed interface ChangePasswordOutcome {
    data object Success : ChangePasswordOutcome

    data class Failure(val message: String) : ChangePasswordOutcome
}

/**
 * Casos de uso de acceso y sesion Android (SPEC-006 T-021..T-024).
 *
 * Los tokens solo se manipulan a traves de [SessionStore]; aca nunca se
 * registran credenciales ni tokens en logs.
 */
class AuthRepository(
    private val store: SessionStore,
    private val apiProvider: () -> GoflexApi,
    private val holder: SessionStateHolder,
    private val allowDevToken: Boolean,
) {
    val baseUrl: String
        get() = store.apiBaseUrl

    suspend fun login(baseUrl: String, username: String, password: String): LoginOutcome {
        val url = AuthInputValidator.validateBaseUrl(baseUrl)
        if (url.error != null || url.normalized == null) {
            return LoginOutcome.Failure(url.error ?: AuthMessages.GENERIC)
        }
        AuthInputValidator.validateCredentials(username, password)?.let {
            return LoginOutcome.Failure(it)
        }
        store.saveBaseUrl(url.normalized)
        return try {
            val response = apiProvider().loginAndroid(
                LoginRequest(
                    username = AuthInputValidator.normalizeUsername(username),
                    password = password,
                ),
            )
            val body = response.body()
            when {
                response.isSuccessful && body != null -> {
                    val session = body.toAuthSession()
                        ?: return LoginOutcome.Failure(AuthMessages.INVALID_SERVER_RESPONSE)
                    store.saveSession(session)
                    holder.set(if (session.user.mustChangePassword) {
                        SessionState.PasswordChangeRequired(session.user)
                    } else {
                        SessionState.SignedIn(session.user)
                    })
                    LoginOutcome.Success
                }

                // RF-005/RF-006/RF-024: credenciales invalidas, cuenta inactiva
                // o bloqueo usan siempre el mismo mensaje generico.
                response.code() == 401 -> LoginOutcome.Failure(AuthMessages.INVALID_CREDENTIALS)

                response.code() == 429 -> LoginOutcome.Failure(AuthMessages.RATE_LIMITED)

                response.code() == 422 -> LoginOutcome.Failure(AuthMessages.LOGIN_VALIDATION)

                else -> {
                    val problem = response.parseProblem()
                    LoginOutcome.Failure(problem?.detail ?: AuthMessages.GENERIC)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: SocketTimeoutException) {
            LoginOutcome.Failure(AuthMessages.TIMEOUT)
        } catch (e: IOException) {
            LoginOutcome.Failure(AuthMessages.NETWORK)
        } catch (e: Exception) {
            LoginOutcome.Failure(AuthMessages.GENERIC)
        }
    }

    fun enterDevMode(baseUrl: String, token: String): LoginOutcome {
        if (!allowDevToken) return LoginOutcome.Failure(AuthInputValidator.DEV_MODE_DISABLED)
        val url = AuthInputValidator.validateBaseUrl(baseUrl)
        if (url.error != null || url.normalized == null) {
            return LoginOutcome.Failure(url.error ?: AuthMessages.GENERIC)
        }
        val trimmed = token.trim()
        if (trimmed.isEmpty()) return LoginOutcome.Failure(AuthInputValidator.DEV_TOKEN_REQUIRED)
        store.saveDevToken(url.normalized, trimmed)
        holder.set(SessionState.SignedIn(user = null, devToken = true))
        return LoginOutcome.Success
    }

    /**
     * RF-008/RF-009: revoca la sesion en el servidor (si hay sesion) y borra
     * siempre los tokens locales, incluso si la red falla.
     */
    suspend fun logout() {
        val auth = store.loadAuth()
        try {
            if (auth is StoredAuth.Session) {
                apiProvider().logout()
            }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // El logout local es obligatorio aunque el backend no responda.
        } finally {
            store.clearAuth()
            holder.set(SessionState.SignedOut())
        }
    }

    /**
     * RF-017..RF-021/RF-051/RF-052: cambio de contraseña propia. El backend
     * valida politica y contraseña actual; sus errores se muestran tal cual.
     * Al completarse el backend revoca todas las sesiones y se limpia lo local.
     */
    suspend fun changePassword(
        currentPassword: String,
        newPassword: String,
    ): ChangePasswordOutcome {
        return try {
            val response = apiProvider().changePassword(
                ChangePasswordRequest(
                    currentPassword = currentPassword,
                    newPassword = newPassword,
                ),
            )
            when {
                response.isSuccessful -> {
                    store.clearAuth()
                    holder.set(SessionState.SignedOut(AuthMessages.PASSWORD_CHANGED))
                    ChangePasswordOutcome.Success
                }

                response.code() == 401 -> {
                    handleUnauthorized()
                    ChangePasswordOutcome.Failure(AuthMessages.SESSION_EXPIRED)
                }

                response.code() == 403 -> ChangePasswordOutcome.Failure(AuthMessages.FORBIDDEN)

                else -> {
                    val problem = response.parseProblem()
                    ChangePasswordOutcome.Failure(problem?.detail ?: AuthMessages.GENERIC)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: SocketTimeoutException) {
            ChangePasswordOutcome.Failure(AuthMessages.TIMEOUT)
        } catch (e: IOException) {
            ChangePasswordOutcome.Failure(AuthMessages.NETWORK)
        } catch (e: Exception) {
            ChangePasswordOutcome.Failure(AuthMessages.GENERIC)
        }
    }

    /** 401 definitivo (token de desarrollo invalido o sesion no renovable). */
    fun handleUnauthorized() {
        val wasDev = store.loadAuth() is StoredAuth.DevToken
        store.clearAuth()
        holder.set(
            SessionState.SignedOut(
                if (wasDev) AuthMessages.DEV_TOKEN_INVALID else AuthMessages.SESSION_EXPIRED,
            ),
        )
    }

    /**
     * RF-051: si el servidor deniega una capacidad estando pendiente el cambio
     * de contraseña, se bloquea la operacion y se muestra solo el cambio.
     */
    fun handleForbidden() {
        val auth = store.loadAuth()
        if (auth is StoredAuth.Session && auth.session.user.mustChangePassword) {
            holder.set(SessionState.PasswordChangeRequired(auth.session.user))
        }
    }

    private fun retrofit2.Response<*>.parseProblem(): Problem? {
        val raw = runCatching { errorBody()?.string() }.getOrNull()
        return parseProblemJson(raw)
    }
}
