package com.goflex.deposit.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.goflex.deposit.R
import com.goflex.deposit.data.api.ReceptionResponse
import com.goflex.deposit.ui.components.GoFlexHeader
import com.goflex.deposit.ui.components.GoFlexPrimaryButton
import com.goflex.deposit.ui.components.InfoRow
import com.goflex.deposit.ui.components.StatusPill
import com.goflex.deposit.ui.formatTimestamp
import com.goflex.deposit.ui.sourceLabel
import com.goflex.deposit.ui.statusLabel
import com.goflex.deposit.ui.theme.GoFlexEmerald
import com.goflex.deposit.ui.theme.StatusInWarehouse
import com.goflex.deposit.ui.theme.TrackingCodeStyle

@Composable
fun ResultScreen(reception: ReceptionResponse, onScanAgain: () -> Unit) {
    Column(Modifier.fillMaxSize()) {
        GoFlexHeader(title = stringResource(R.string.result_title))

        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            Surface(
                color = GoFlexEmerald.copy(alpha = 0.12f),
                contentColor = GoFlexEmerald,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Icon(
                        Icons.Filled.CheckCircle,
                        contentDescription = null,
                        modifier = Modifier.size(28.dp),
                    )
                    Column {
                        Text(
                            text = stringResource(R.string.result_title),
                            style = MaterialTheme.typography.titleMedium,
                        )
                        if (reception.duplicateConfirmed) {
                            Text(
                                text = stringResource(R.string.result_reentry),
                                style = MaterialTheme.typography.bodyMedium,
                            )
                        }
                    }
                }
            }

            Spacer(Modifier.height(20.dp))
            Text(
                text = "Código",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                text = reception.pkg.trackingCode,
                style = TrackingCodeStyle,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Spacer(Modifier.height(8.dp))
            StatusPill(
                text = statusLabel(reception.pkg.status),
                color = StatusInWarehouse,
            )

            Spacer(Modifier.height(12.dp))
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                    InfoRow(
                        label = stringResource(R.string.result_client),
                        value = reception.client?.name
                            ?: stringResource(R.string.result_external),
                        valueColor = if (reception.isExternal) {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        } else {
                            MaterialTheme.colorScheme.onSurface
                        },
                    )
                    if (reception.isExternal) {
                        StatusPill(
                            text = "Paquete externo",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(Modifier.height(8.dp))
                    }
                    InfoRow(
                        label = stringResource(R.string.result_source),
                        value = sourceLabel(reception.source),
                    )
                    InfoRow(
                        label = stringResource(R.string.result_time),
                        value = formatTimestamp(reception.occurredAt),
                    )
                    InfoRow(
                        label = stringResource(R.string.result_operator),
                        value = reception.registeredBy.displayName,
                    )
                }
            }
        }

        Surface(color = MaterialTheme.colorScheme.background) {
            GoFlexPrimaryButton(
                text = stringResource(R.string.result_again),
                onClick = onScanAgain,
                modifier = Modifier.padding(20.dp),
            )
        }
    }
}
