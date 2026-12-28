package com.goflex.deposit.ui

import com.goflex.deposit.data.auth.AuthMessages
import com.goflex.deposit.data.auth.SessionState
import com.goflex.deposit.testutil.testUser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthUiStateTest {

    @Test
    fun `signed out maps to login with notice and error`() {
        val state = mapAuthUiState(
            session = SessionState.SignedOut(AuthMessages.SESSION_EXPIRED),
            baseUrl = "http://127.0.0.1:8000/",
            allowDevToken = true,
            busy = false,
            error = "error",
            changingPassword = false,
        )
        assertEquals(
            AuthUiState.Login(
                baseUrl = "http://127.0.0.1:8000/",
                notice = AuthMessages.SESSION_EXPIRED,
                error = "error",
                busy = false,
                allowDevToken = true,
            ),
            state,
        )
    }

    @Test
    fun `signed in maps to scanner or change password screen`() {
        val user = testUser()
        val scanner = mapAuthUiState(
            session = SessionState.SignedIn(user),
            baseUrl = "http://127.0.0.1:8000/",
            allowDevToken = false,
            busy = false,
            error = null,
            changingPassword = false,
        )
        assertEquals(AuthUiState.SignedIn(user, devToken = false), scanner)

        val change = mapAuthUiState(
            session = SessionState.SignedIn(user),
            baseUrl = "http://127.0.0.1:8000/",
            allowDevToken = false,
            busy = true,
            error = "fallo",
            changingPassword = true,
        )
        assertTrue(change is AuthUiState.ChangePassword)
        change as AuthUiState.ChangePassword
        assertEquals(false, change.forced)
        assertEquals(user, change.user)
        assertEquals("fallo", change.error)
        assertEquals(true, change.busy)
    }

    @Test
    fun `dev token signed in hides change password`() {
        val state = mapAuthUiState(
            session = SessionState.SignedIn(user = null, devToken = true),
            baseUrl = "http://127.0.0.1:8000/",
            allowDevToken = true,
            busy = false,
            error = null,
            changingPassword = true,
        )
        assertEquals(AuthUiState.SignedIn(user = null, devToken = true), state)
    }

    @Test
    fun `password change required maps to forced screen only`() {
        val user = testUser(mustChangePassword = true)
        val state = mapAuthUiState(
            session = SessionState.PasswordChangeRequired(user),
            baseUrl = "http://127.0.0.1:8000/",
            allowDevToken = false,
            busy = false,
            error = null,
            changingPassword = false,
        )
        assertTrue(state is AuthUiState.ChangePassword)
        state as AuthUiState.ChangePassword
        assertTrue(state.forced)
        assertEquals(user, state.user)
        assertTrue(state.notice != null)
    }
}
