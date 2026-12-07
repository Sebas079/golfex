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
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.goflex.deposit.di.ServiceLocator
import com.goflex.deposit.ui.ScanUiState
import com.goflex.deposit.ui.ScanViewModel
import com.goflex.deposit.ui.ScanViewModelFactory
import com.goflex.deposit.ui.screens.DuplicateScreen
import com.goflex.deposit.ui.screens.ErrorScreen
import com.goflex.deposit.ui.screens.ResultScreen
import com.goflex.deposit.ui.screens.ScannerScreen
import com.goflex.deposit.ui.screens.SetupScreen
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
                val viewModel: ScanViewModel = viewModel(factory = ScanViewModelFactory())
                val state by viewModel.state.collectAsStateWithLifecycle()
                GoFlexApp(state = state, viewModel = viewModel)
            }
        }
    }
}

@Composable
private fun GoFlexApp(state: ScanUiState, viewModel: ScanViewModel) {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.safeDrawing),
        ) {
            when (state) {
                is ScanUiState.NeedsSetup -> SetupScreen(
                    initialBaseUrl = ServiceLocator.secureStore.apiBaseUrl,
                    notice = state.message,
                    onSave = viewModel::saveSetup,
                )

                is ScanUiState.Ready -> ScannerScreen(
                    busy = state.busy,
                    onQr = viewModel::onQrDetected,
                    onSignOut = viewModel::signOut,
                )

                is ScanUiState.Result -> ResultScreen(
                    reception = state.reception,
                    onScanAgain = viewModel::scanAgain,
                )

                is ScanUiState.Duplicate -> DuplicateScreen(
                    problem = state.problem,
                    trackingCode = state.pending.id,
                    onConfirm = viewModel::confirmDuplicate,
                    onCancel = viewModel::dismissDuplicate,
                )

                is ScanUiState.Error -> ErrorScreen(
                    message = state.message,
                    canRetry = state.retryable,
                    onRetry = viewModel::retry,
                    onScanAgain = viewModel::scanAgain,
                )
            }
        }
    }
}
