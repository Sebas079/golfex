package com.goflex.deposit

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.goflex.deposit.ui.AuthUiState
import com.goflex.deposit.ui.AuthViewModel
import com.goflex.deposit.ui.AuthViewModelFactory
import com.goflex.deposit.ui.ScanUiState
import com.goflex.deposit.ui.ScanViewModel
import com.goflex.deposit.ui.ScanViewModelFactory
import com.goflex.deposit.ui.screens.ChangePasswordScreen
import com.goflex.deposit.ui.screens.DuplicateScreen
import com.goflex.deposit.ui.screens.ErrorScreen
import com.goflex.deposit.ui.screens.LoginScreen
import com.goflex.deposit.ui.screens.ResultScreen
import com.goflex.deposit.ui.screens.ScannerScreen
import com.goflex.deposit.ui.theme.GoFlexTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )
        setContent {
            GoFlexTheme {
                val authViewModel: AuthViewModel = viewModel(factory = AuthViewModelFactory())
                val authState by authViewModel.state.collectAsStateWithLifecycle()
                GoFlexApp(authState = authState, authViewModel = authViewModel)
            }
        }
    }
}

@Composable
private fun GoFlexApp(
    authState: AuthUiState,
    authViewModel: AuthViewModel,
) {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.safeDrawing),
        ) {
            when (authState) {
                is AuthUiState.Login -> LoginScreen(
                    state = authState,
                    onLogin = authViewModel::login,
                    onDevToken = authViewModel::useDevToken,
                )

                is AuthUiState.ChangePassword -> ChangePasswordScreen(
                    state = authState,
                    onSubmit = authViewModel::submitChangePassword,
                    onLogout = authViewModel::logout,
                    onCancel = authViewModel::cancelChangePassword,
                )

                is AuthUiState.SignedIn -> SignedInApp(
                    user = authState.user,
                    devToken = authState.devToken,
                    onSignOut = authViewModel::logout,
                    onChangePassword = authViewModel::openChangePassword,
                )
            }
        }
    }
}

@Composable
private fun SignedInApp(
    user: com.goflex.deposit.data.auth.AuthUser?,
    devToken: Boolean,
    onSignOut: () -> Unit,
    onChangePassword: () -> Unit,
) {
    val viewModel: ScanViewModel = viewModel(factory = ScanViewModelFactory())
    val state by viewModel.state.collectAsStateWithLifecycle()
    val current = state
    LaunchedEffect(Unit) { viewModel.resetForSession() }

    when (current) {
        is ScanUiState.NeedsSetup -> ScannerScreen(
            busy = false,
            user = user,
            devToken = devToken,
            onQr = viewModel::onQrDetected,
            onSignOut = onSignOut,
            onChangePassword = onChangePassword,
        )

        is ScanUiState.Ready -> ScannerScreen(
            busy = current.busy,
            user = user,
            devToken = devToken,
            onQr = viewModel::onQrDetected,
            onSignOut = onSignOut,
            onChangePassword = onChangePassword,
        )

        is ScanUiState.Result -> ResultScreen(
            reception = current.reception,
            onScanAgain = viewModel::scanAgain,
        )

        is ScanUiState.Duplicate -> DuplicateScreen(
            problem = current.problem,
            trackingCode = current.pending.id,
            onConfirm = viewModel::confirmDuplicate,
            onCancel = viewModel::dismissDuplicate,
        )

        is ScanUiState.Error -> ErrorScreen(
            message = current.message,
            canRetry = current.retryable,
            onRetry = viewModel::retry,
            onScanAgain = viewModel::scanAgain,
        )
    }
}
