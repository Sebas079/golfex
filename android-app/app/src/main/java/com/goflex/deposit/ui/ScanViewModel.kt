package com.goflex.deposit.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.goflex.deposit.data.ReceptionRepository
import com.goflex.deposit.data.ScanOutcome
import com.goflex.deposit.data.SecureStore
import com.goflex.deposit.data.api.Problem
import com.goflex.deposit.data.api.ReceptionResponse
import com.goflex.deposit.data.api.ScanRequest
import com.goflex.deposit.di.ServiceLocator
import com.goflex.deposit.domain.QrParseResult
import com.goflex.deposit.domain.QrParser
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

/** Estado unico de pantalla; la UI nunca guarda reglas de negocio. */
sealed interface ScanUiState {
    data class NeedsSetup(val message: String? = null) : ScanUiState

    data class Ready(val busy: Boolean = false) : ScanUiState

    data class Result(val reception: ReceptionResponse) : ScanUiState

    data class Duplicate(val problem: Problem, val pending: ScanRequest) : ScanUiState

    data class Error(
        val message: String,
        val pending: ScanRequest? = null,
        val confirmDuplicate: Boolean = false,
        val retryable: Boolean = false,
    ) : ScanUiState
}

class ScanViewModel(
    private val repository: ReceptionRepository,
    private val store: SecureStore,
) : ViewModel() {

    private val _state = MutableStateFlow<ScanUiState>(
        if (store.isConfigured) ScanUiState.Ready() else ScanUiState.NeedsSetup(),
    )
    val state: StateFlow<ScanUiState> = _state.asStateFlow()

    private var lastRaw: String? = null
    private var lastScanAt: Long = 0L

    /** Evita reenviar el mismo frame mientras la camara sigue apuntando al QR. */
    private val scanCooldownMs = 2_500L

    fun onQrDetected(raw: String) {
        val current = _state.value
        if (current !is ScanUiState.Ready || current.busy) return

        val now = System.currentTimeMillis()
        if (raw == lastRaw && now - lastScanAt < scanCooldownMs) return
        lastRaw = raw
        lastScanAt = now

        when (val parsed = QrParser.parse(raw)) {
            is QrParseResult.Invalid -> _state.value = ScanUiState.Error(parsed.message)
            is QrParseResult.Valid -> submit(parsed.payload, confirmDuplicate = false)
        }
    }

    fun saveSetup(baseUrl: String, token: String): String? {
        val normalized = baseUrl.trim()
        if (!normalized.startsWith("http://") && !normalized.startsWith("https://")) {
            return "La URL debe empezar con http:// o https://."
        }
        if (token.isBlank()) return "Ingresá el token de acceso."
        store.save(normalized, token)
        lastRaw = null
        _state.value = ScanUiState.Ready()
        return null
    }

    fun confirmDuplicate() {
        val current = _state.value as? ScanUiState.Duplicate ?: return
        submit(current.pending, confirmDuplicate = true)
    }

    fun dismissDuplicate() = scanAgain()

    fun retry() {
        val current = _state.value as? ScanUiState.Error ?: return
        val pending = current.pending ?: return scanAgain()
        submit(pending, current.confirmDuplicate)
    }

    fun scanAgain() {
        lastRaw = null
        _state.value = ScanUiState.Ready()
    }

    fun signOut() {
        store.clearToken()
        _state.value = ScanUiState.NeedsSetup()
    }

    private fun submit(payload: ScanRequest, confirmDuplicate: Boolean) {
        if (!canSubmit(_state.value)) return
        _state.value = ScanUiState.Ready(busy = true)
        viewModelScope.launch {
            when (val outcome = repository.scan(payload, confirmDuplicate)) {
                is ScanOutcome.Created -> {
                    lastRaw = null
                    _state.value = ScanUiState.Result(outcome.reception)
                }

                is ScanOutcome.Duplicate -> {
                    _state.value = ScanUiState.Duplicate(outcome.problem, payload)
                }

                is ScanOutcome.Failure -> {
                    if (outcome.unauthorized) {
                        store.clearToken()
                        _state.value = ScanUiState.NeedsSetup(outcome.message)
                    } else {
                        _state.value = ScanUiState.Error(
                            message = outcome.message,
                            pending = payload,
                            confirmDuplicate = confirmDuplicate,
                            retryable = outcome.retryable,
                        )
                    }
                }
            }
        }
    }
}

/**
 * Estados desde los que se puede disparar un envio: el escaner libre o una
 * decision pendiente (duplicado/error). Result y NeedsSetup no reenvian nada.
 */
internal fun canSubmit(state: ScanUiState): Boolean = when (state) {
    is ScanUiState.Ready -> !state.busy
    is ScanUiState.Duplicate, is ScanUiState.Error -> true
    is ScanUiState.NeedsSetup, is ScanUiState.Result -> false
}

class ScanViewModelFactory : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return ScanViewModel(
            repository = ServiceLocator.receptionRepository,
            store = ServiceLocator.secureStore,
        ) as T
    }
}
