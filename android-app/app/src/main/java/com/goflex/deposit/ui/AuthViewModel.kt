package com.goflex.deposit.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.goflex.deposit.data.auth.AuthInputValidator
import com.goflex.deposit.data.auth.AuthRepository
import com.goflex.deposit.data.auth.AuthUser
import com.goflex.deposit.data.auth.ChangePasswordOutcome
import com.goflex.deposit.data.auth.LoginOutcome
import com.goflex.deposit.data.auth.SessionState
import com.goflex.deposit.data.auth.SessionStateHolder
import com.goflex.deposit.di.ServiceLocator
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** Estado inmutable de acceso; la UI solo dibuja y delega acciones. */
sealed interface AuthUiState {
    data class Login(
        val baseUrl: String,
        val notice: String? = null,
        val error: String? = null,
        val busy: Boolean = false,
        val allowDevToken: Boolean = false,
    ) : AuthUiState

    data class SignedIn(
        val user: AuthUser?,
        val devToken: Boolean,
    ) : AuthUiState

    data class ChangePassword(
        val user: AuthUser,
        val forced: Boolean,
        val notice: String? = null,
        val error: String? = null,
        val busy: Boolean = false,
    ) : AuthUiState
}

/** Traduce estado de sesion + estado de formulario a un unico UiState. */
fun mapAuthUiState(
    session: SessionState,
    baseUrl: String,
    allowDevToken: Boolean,
    busy: Boolean,
    error: String?,
    changingPassword: Boolean,
): AuthUiState = when (session) {
    is SessionState.SignedOut -> AuthUiState.Login(
        baseUrl = baseUrl,
        notice = session.notice,
        error = error,
        busy = busy,
        allowDevToken = allowDevToken,
    )

    is SessionState.PasswordChangeRequired -> AuthUiState.ChangePassword(
        user = session.user,
        forced = true,
        notice = "Debés cambiar tu contraseña antes de continuar.",
        error = error,
        busy = busy,
    )

    is SessionState.SignedIn -> {
        if (changingPassword && session.user != null) {
            AuthUiState.ChangePassword(
                user = session.user,
                forced = false,
                error = error,
                busy = busy,
            )
        } else {
            AuthUiState.SignedIn(user = session.user, devToken = session.devToken)
        }
    }
}

class AuthViewModel(
    private val repository: AuthRepository,
    private val holder: SessionStateHolder,
    private val allowDevToken: Boolean,
) : ViewModel() {

    private val busy = MutableStateFlow(false)
    private val error = MutableStateFlow<String?>(null)
    private val changingPassword = MutableStateFlow(false)

    val state: StateFlow<AuthUiState> = combine(
        holder.state,
        busy,
        error,
        changingPassword,
    ) { session, isBusy, message, changing ->
        mapAuthUiState(
            session = session,
            baseUrl = repository.baseUrl,
            allowDevToken = allowDevToken,
            busy = isBusy,
            error = message,
            changingPassword = changing,
        )
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = mapAuthUiState(
            session = holder.state.value,
            baseUrl = repository.baseUrl,
            allowDevToken = allowDevToken,
            busy = false,
            error = null,
            changingPassword = false,
        ),
    )

    fun login(baseUrl: String, username: String, password: String) {
        if (busy.value) return
        busy.value = true
        error.value = null
        viewModelScope.launch {
            try {
                when (val outcome = repository.login(baseUrl, username, password)) {
                    is LoginOutcome.Failure -> error.value = outcome.message
                    LoginOutcome.Success -> error.value = null
                }
            } finally {
                busy.value = false
            }
        }
    }

    fun useDevToken(baseUrl: String, token: String) {
        if (busy.value) return
        when (val outcome = repository.enterDevMode(baseUrl, token)) {
            is LoginOutcome.Failure -> error.value = outcome.message
            LoginOutcome.Success -> {
                error.value = null
                changingPassword.value = false
            }
        }
    }

    fun logout() {
        viewModelScope.launch {
            repository.logout()
            changingPassword.value = false
            error.value = null
        }
    }

    fun openChangePassword() {
        val session = holder.state.value
        if (session is SessionState.SignedIn && session.user != null) {
            error.value = null
            changingPassword.value = true
        }
    }

    fun cancelChangePassword() {
        if (holder.state.value !is SessionState.SignedIn) return
        changingPassword.value = false
        error.value = null
    }

    fun submitChangePassword(current: String, newPassword: String, confirm: String) {
        if (busy.value) return
        val validation = AuthInputValidator.validatePasswordChange(current, newPassword, confirm)
        if (validation != null) {
            error.value = validation
            return
        }
        busy.value = true
        error.value = null
        viewModelScope.launch {
            try {
                when (val outcome = repository.changePassword(current, newPassword)) {
                    is ChangePasswordOutcome.Failure -> error.value = outcome.message
                    ChangePasswordOutcome.Success -> changingPassword.value = false
                }
            } finally {
                busy.value = false
            }
        }
    }

    fun clearError() {
        error.value = null
    }
}

class AuthViewModelFactory : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return AuthViewModel(
            repository = ServiceLocator.authRepository,
            holder = ServiceLocator.sessionState,
            allowDevToken = ServiceLocator.allowDevToken,
        ) as T
    }
}
