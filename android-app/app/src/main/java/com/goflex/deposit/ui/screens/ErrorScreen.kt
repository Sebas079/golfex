package com.goflex.deposit.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.goflex.deposit.R
import com.goflex.deposit.ui.components.GoFlexHeader
import com.goflex.deposit.ui.components.GoFlexPrimaryButton
import com.goflex.deposit.ui.components.GoFlexSecondaryButton

@Composable
fun ErrorScreen(
    message: String,
    canRetry: Boolean,
    onRetry: () -> Unit,
    onScanAgain: () -> Unit,
) {
    Column(Modifier.fillMaxSize()) {
        GoFlexHeader(title = stringResource(R.string.scan_title))

        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 24.dp, vertical = 32.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Icon(
                Icons.Filled.Warning,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error,
                modifier = Modifier.size(52.dp),
            )
            Spacer(Modifier.height(16.dp))
            Text(
                text = stringResource(R.string.error_title),
                style = MaterialTheme.typography.headlineSmall,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(10.dp))
            Text(
                text = message,
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }

        Surface(color = MaterialTheme.colorScheme.background) {
            Column(Modifier.padding(20.dp)) {
                if (canRetry) {
                    GoFlexPrimaryButton(
                        text = stringResource(R.string.error_retry),
                        onClick = onRetry,
                    )
                    Spacer(Modifier.height(10.dp))
                    GoFlexSecondaryButton(
                        text = stringResource(R.string.error_back),
                        onClick = onScanAgain,
                    )
                } else {
                    GoFlexPrimaryButton(
                        text = stringResource(R.string.error_back),
                        onClick = onScanAgain,
                    )
                }
            }
        }
    }
}
