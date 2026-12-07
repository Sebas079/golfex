package com.goflex.deposit.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.goflex.deposit.R
import com.goflex.deposit.data.api.Problem
import com.goflex.deposit.ui.components.GoFlexHeader
import com.goflex.deposit.ui.components.GoFlexPrimaryButton
import com.goflex.deposit.ui.components.GoFlexSecondaryButton
import com.goflex.deposit.ui.components.InfoRow
import com.goflex.deposit.ui.components.WarningBanner
import com.goflex.deposit.ui.formatTimestamp
import com.goflex.deposit.ui.sourceLabel
import com.goflex.deposit.ui.theme.GoFlexAmber

@Composable
fun DuplicateScreen(
    problem: Problem,
    trackingCode: String,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
) {
    val previous = problem.previousReception

    Column(Modifier.fillMaxSize()) {
        GoFlexHeader(title = "Duplicado")

        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            WarningBanner(
                message = stringResource(R.string.duplicate_title),
                color = GoFlexAmber,
            )
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.duplicate_body),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Spacer(Modifier.height(20.dp))
            Text(
                text = "Código",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                text = trackingCode,
                style = MaterialTheme.typography.headlineSmall,
            )

            Spacer(Modifier.height(16.dp))
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                    Text(
                        text = stringResource(R.string.duplicate_previous),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                    InfoRow(
                        label = stringResource(R.string.result_time),
                        value = formatTimestamp(previous?.occurredAt),
                    )
                    InfoRow(
                        label = stringResource(R.string.result_operator),
                        value = previous?.registeredBy?.displayName ?: "—",
                    )
                    InfoRow(
                        label = stringResource(R.string.result_source),
                        value = sourceLabel(previous?.source),
                    )
                }
            }

            Spacer(Modifier.height(16.dp))
            Text(
                text = "Si confirmás, el historial conserva el ingreso anterior y agrega uno nuevo.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        Surface(color = MaterialTheme.colorScheme.background) {
            Column(Modifier.padding(20.dp)) {
                GoFlexPrimaryButton(
                    text = stringResource(R.string.duplicate_action),
                    onClick = onConfirm,
                )
                Spacer(Modifier.height(10.dp))
                GoFlexSecondaryButton(
                    text = stringResource(R.string.duplicate_cancel),
                    onClick = onCancel,
                )
            }
        }
    }
}
