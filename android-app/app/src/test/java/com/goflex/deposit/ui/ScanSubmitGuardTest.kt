package com.goflex.deposit.ui

import com.goflex.deposit.data.api.PackageSummary
import com.goflex.deposit.data.api.Problem
import com.goflex.deposit.data.api.ReceptionResponse
import com.goflex.deposit.data.api.ScanRequest
import com.goflex.deposit.data.api.UserSummary
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ScanSubmitGuardTest {

    private val pending = ScanRequest(id = "4212345678")

    private val reception = ReceptionResponse(
        id = "r-1",
        pkg = PackageSummary(
            id = "p-1",
            trackingCode = "4212345678",
            status = "received",
            isExternal = true,
            createdAt = "2026-12-12T10:00:00Z",
        ),
        isExternal = true,
        source = "qr",
        occurredAt = "2026-12-12T10:00:00Z",
        createdAt = "2026-12-12T10:00:00Z",
        duplicateConfirmed = false,
        registeredBy = UserSummary(id = "u-1", displayName = "Operador Depósito"),
    )

    @Test
    fun `scanner idle can submit`() {
        assertTrue(canSubmit(ScanUiState.Ready()))
    }

    @Test
    fun `busy scanner cannot submit twice`() {
        assertFalse(canSubmit(ScanUiState.Ready(busy = true)))
    }

    @Test
    fun `duplicate decision can be confirmed`() {
        assertTrue(canSubmit(ScanUiState.Duplicate(Problem(), pending)))
    }

    @Test
    fun `error can be retried`() {
        assertTrue(canSubmit(ScanUiState.Error("timeout", pending = pending)))
    }

    @Test
    fun `result and setup never submit`() {
        assertFalse(canSubmit(ScanUiState.Result(reception)))
        assertFalse(canSubmit(ScanUiState.NeedsSetup()))
    }
}
