package com.goflex.deposit.data.auth

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Resultado de llamar al endpoint de renovacion Android. */
sealed interface RefreshOutcome {
    data class Success(val session: AuthSession) : RefreshOutcome

    /** 401/422: refresh invalido, vencido, revocado o reutilizado (RF-011/012). */
    data object Rejected : RefreshOutcome

    /** Red caida, timeout o 5xx: no se descarta la sesion (se puede reintentar). */
    data object TransientFailure : RefreshOutcome
}

/** Decisión del coordinador de refresh para un 401 en una peticion. */
sealed interface RefreshAttempt {
    data class Refreshed(val accessToken: String) : RefreshAttempt

    /** La sesion local quedo invalidada y debe re-loguearse. */
    data object SessionInvalid : RefreshAttempt

    /** Token simple de desarrollo o sin sesion renovable. */
    data object NotRefreshable : RefreshAttempt

    /** Error transitorio: conservar tokens y mostrar error reintentable. */
    data object NetworkFailure : RefreshAttempt
}

/**
 * Renovacion de sesion con rotacion de refresh token (RF-010..RF-013).
 *
 * - Un unico refresh a la vez (Mutex) y reutilizacion del token ya renovado
 *   por otro hilo para evitar presentar dos veces el refresh (RF-012).
 * - Nunca envia el refresh si la vigencia absoluta o el refresh ya vencieron
 *   segun el reloj local.
 * - La vigencia absoluta nunca se extiende localmente: si el servidor
 *   devolviera una fecha posterior se conserva la original (RF-013).
 * - Rechazo del servidor: se borran los tokens locales y se notifica la
 *   sesion perdida para re-login sin loops.
 */
class TokenRefreshCoordinator(
    private val store: SessionStore,
    private val holder: SessionStateHolder,
    private val clock: () -> Long,
    private val refresh: suspend (refreshToken: String) -> RefreshOutcome,
) {
    private val mutex = Mutex()

    suspend fun refreshIfNeeded(failedAccessToken: String): RefreshAttempt = mutex.withLock {
        val auth = store.loadAuth()
        when (auth) {
            null -> return@withLock RefreshAttempt.NotRefreshable
            is StoredAuth.DevToken -> return@withLock RefreshAttempt.NotRefreshable
            is StoredAuth.Session -> {
                val current = auth.session
                // Otro hilo ya renovo mientras esta peticion esperaba.
                if (current.accessToken != failedAccessToken) {
                    return@withLock RefreshAttempt.Refreshed(current.accessToken)
                }
                val now = clock()
                if (isSessionExpired(current, now) || isRefreshExpired(current, now)) {
                    invalidate()
                    return@withLock RefreshAttempt.SessionInvalid
                }
                return@withLock when (val outcome = refresh(current.refreshToken)) {
                    is RefreshOutcome.Rejected -> {
                        invalidate()
                        RefreshAttempt.SessionInvalid
                    }

                    RefreshOutcome.TransientFailure -> RefreshAttempt.NetworkFailure

                    is RefreshOutcome.Success -> {
                        val cappedAbsolute = minOf(
                            current.absoluteExpiresAt,
                            outcome.session.absoluteExpiresAt,
                        )
                        if (isSessionExpired(outcome.session, now) || now >= cappedAbsolute) {
                            invalidate()
                            return@withLock RefreshAttempt.SessionInvalid
                        }
                        val saved = outcome.session.copy(
                            accessExpiresAt = minOf(outcome.session.accessExpiresAt, cappedAbsolute),
                            refreshExpiresAt = minOf(outcome.session.refreshExpiresAt, cappedAbsolute),
                            absoluteExpiresAt = cappedAbsolute,
                        )
                        store.saveSession(saved)
                        holder.set(if (saved.user.mustChangePassword) {
                            SessionState.PasswordChangeRequired(saved.user)
                        } else {
                            SessionState.SignedIn(saved.user)
                        })
                        RefreshAttempt.Refreshed(saved.accessToken)
                    }
                }
            }
        }
    }

    private fun invalidate() {
        store.clearAuth()
        holder.set(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED))
    }
}
