package com.goflex.deposit.data.auth

import com.goflex.deposit.testutil.FakeSessionStore
import com.goflex.deposit.testutil.TEST_NOW
import com.goflex.deposit.testutil.testSession
import com.goflex.deposit.testutil.testUser
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TokenRefreshCoordinatorTest {

    private fun coordinator(
        store: FakeSessionStore,
        holder: SessionStateHolder,
        now: Long = TEST_NOW,
        refresh: suspend (String) -> RefreshOutcome,
    ) = TokenRefreshCoordinator(store, holder, { now }, refresh)

    @Test
    fun `valid refresh rotates tokens and stores the new pair`() = runBlocking {
        val oldUser = testUser(displayName = "Viejo")
        val newUser = testUser(displayName = "Nuevo")
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(now = TEST_NOW, user = oldUser))
        }
        val holder = SessionStateHolder(SessionState.SignedIn(oldUser))
        val newSession = testSession(
            access = "access-2",
            refresh = "refresh-2",
            now = TEST_NOW,
            absoluteExpiresAt = TEST_NOW + 30L * 24 * 3600,
            user = newUser,
        )
        var receivedRefresh: String? = null
        val sut = coordinator(store, holder) { token ->
            receivedRefresh = token
            RefreshOutcome.Success(newSession)
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.Refreshed("access-2"), attempt)
        assertEquals("refresh-1", receivedRefresh)
        val stored = (store.stored as StoredAuth.Session).session
        assertEquals("access-2", stored.accessToken)
        assertEquals("refresh-2", stored.refreshToken)
        assertEquals(SessionState.SignedIn(newUser), holder.state.value)
    }

    @Test
    fun `refresh response cannot extend the absolute session expiry locally`() = runBlocking {
        val originalAbsolute = TEST_NOW + 30L * 24 * 3600
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(
                testSession(now = TEST_NOW, absoluteExpiresAt = originalAbsolute),
            )
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val serverSession = testSession(
            access = "access-2",
            refresh = "refresh-2",
            now = TEST_NOW,
            accessExpiresAt = TEST_NOW + 900,
            refreshExpiresAt = TEST_NOW + 60L * 24 * 3600,
            absoluteExpiresAt = TEST_NOW + 60L * 24 * 3600,
        )
        val sut = coordinator(store, holder) { RefreshOutcome.Success(serverSession) }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.Refreshed("access-2"), attempt)
        val stored = (store.stored as StoredAuth.Session).session
        assertEquals(originalAbsolute, stored.absoluteExpiresAt)
        assertEquals(originalAbsolute, stored.refreshExpiresAt)
    }

    @Test
    fun `absolute expiry locally never calls the network`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(
                testSession(now = TEST_NOW, absoluteExpiresAt = TEST_NOW),
            )
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = coordinator(store, holder) {
            refreshCalls++
            RefreshOutcome.Success(testSession())
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.SessionInvalid, attempt)
        assertEquals(0, refreshCalls)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), holder.state.value)
    }

    @Test
    fun `expired refresh token locally clears session without network`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(
                testSession(
                    now = TEST_NOW,
                    absoluteExpiresAt = TEST_NOW + 100,
                    refreshExpiresAt = TEST_NOW,
                ),
            )
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = coordinator(store, holder) {
            refreshCalls++
            RefreshOutcome.Success(testSession())
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.SessionInvalid, attempt)
        assertEquals(0, refreshCalls)
        assertNull(store.stored)
    }

    @Test
    fun `rejected refresh clears tokens and signs out`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = coordinator(store, holder) { RefreshOutcome.Rejected }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.SessionInvalid, attempt)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), holder.state.value)
    }

    @Test
    fun `transient refresh failure keeps session for retry`() = runBlocking {
        val session = testSession()
        val store = FakeSessionStore().apply { stored = StoredAuth.Session(session) }
        val holder = SessionStateHolder(SessionState.SignedIn(session.user))
        val sut = coordinator(store, holder) { RefreshOutcome.TransientFailure }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.NetworkFailure, attempt)
        assertEquals(session, (store.stored as StoredAuth.Session).session)
        assertEquals(0, store.clearCalls)
        assertEquals(SessionState.SignedIn(session.user), holder.state.value)
    }

    @Test
    fun `already refreshed token is reused without a second refresh`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(access = "access-2", refresh = "refresh-2"))
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = coordinator(store, holder) {
            refreshCalls++
            RefreshOutcome.Success(testSession(access = "access-3", refresh = "refresh-3"))
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.Refreshed("access-2"), attempt)
        assertEquals(0, refreshCalls)
    }

    @Test
    fun `concurrent requests trigger a single refresh`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(access = "access-1", refresh = "refresh-1"))
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = coordinator(store, holder) {
            refreshCalls++
            RefreshOutcome.Success(testSession(access = "access-2", refresh = "refresh-2"))
        }

        val results = listOf(
            async { sut.refreshIfNeeded("access-1") },
            async { sut.refreshIfNeeded("access-1") },
        ).awaitAll()

        assertEquals(1, refreshCalls)
        assertEquals(
            listOf(RefreshAttempt.Refreshed("access-2"), RefreshAttempt.Refreshed("access-2")),
            results,
        )
    }

    @Test
    fun `dev token and missing session are not refreshable`() = runBlocking {
        val devStore = FakeSessionStore().apply { stored = StoredAuth.DevToken("1234") }
        val devHolder = SessionStateHolder(SessionState.SignedIn(null, devToken = true))
        var refreshCalls = 0
        val devSut = coordinator(devStore, devHolder) {
            refreshCalls++
            RefreshOutcome.Rejected
        }
        assertEquals(RefreshAttempt.NotRefreshable, devSut.refreshIfNeeded("1234"))

        val emptyStore = FakeSessionStore()
        val emptyHolder = SessionStateHolder(SessionState.SignedOut())
        val emptySut = coordinator(emptyStore, emptyHolder) {
            refreshCalls++
            RefreshOutcome.Rejected
        }
        assertEquals(RefreshAttempt.NotRefreshable, emptySut.refreshIfNeeded("access-1"))
        assertEquals(0, refreshCalls)
    }

    @Test
    fun `refresh with must_change_password keeps user locked to password change`() = runBlocking {
        val oldUser = testUser()
        val lockedUser = testUser(mustChangePassword = true)
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(user = oldUser))
        }
        val holder = SessionStateHolder(SessionState.SignedIn(oldUser))
        val sut = coordinator(store, holder) {
            RefreshOutcome.Success(testSession(access = "access-2", refresh = "refresh-2", user = lockedUser))
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertTrue(attempt is RefreshAttempt.Refreshed)
        assertEquals(SessionState.PasswordChangeRequired(lockedUser), holder.state.value)
    }

    @Test
    fun `server returning expired absolute session is rejected`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(now = TEST_NOW))
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = coordinator(store, holder) {
            RefreshOutcome.Success(
                testSession(
                    access = "access-2",
                    refresh = "refresh-2",
                    now = TEST_NOW,
                    absoluteExpiresAt = TEST_NOW - 1,
                    refreshExpiresAt = TEST_NOW - 1,
                ),
            )
        }

        val attempt = sut.refreshIfNeeded("access-1")

        assertEquals(RefreshAttempt.SessionInvalid, attempt)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), holder.state.value)
    }
}
