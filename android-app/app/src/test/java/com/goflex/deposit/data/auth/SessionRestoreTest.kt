package com.goflex.deposit.data.auth

import com.goflex.deposit.testutil.FakeSessionStore
import com.goflex.deposit.testutil.TEST_NOW
import com.goflex.deposit.testutil.testSession
import com.goflex.deposit.testutil.testUser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionRestoreTest {

    @Test
    fun `no stored auth returns signed out without notice`() {
        val store = FakeSessionStore()
        val state = SessionRestore.restore(store, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.SignedOut(), state)
    }

    @Test
    fun `valid session restores signed in user`() {
        val user = testUser()
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(user = user))
        }
        val state = SessionRestore.restore(store, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.SignedIn(user), state)
        assertEquals(0, store.clearCalls)
    }

    @Test
    fun `session with must change password goes to forced change screen`() {
        val user = testUser(mustChangePassword = true)
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(user = user))
        }
        val state = SessionRestore.restore(store, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.PasswordChangeRequired(user), state)
    }

    @Test
    fun `session beyond absolute expiry is cleared with notice`() {
        val session = testSession(now = TEST_NOW, absoluteExpiresAt = TEST_NOW - 1)
        val store = FakeSessionStore().apply { stored = StoredAuth.Session(session) }
        val state = SessionRestore.restore(store, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), state)
        assertNull(store.stored)
        assertEquals(1, store.clearCalls)
    }

    @Test
    fun `session at exact absolute expiry is rejected without extending it`() {
        val session = testSession(now = TEST_NOW, absoluteExpiresAt = TEST_NOW)
        val store = FakeSessionStore().apply { stored = StoredAuth.Session(session) }
        val state = SessionRestore.restore(store, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), state)
        assertNull(store.stored)
    }

    @Test
    fun `dev token restores only when allowed`() {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.DevToken("1234")
        }
        val allowed = SessionRestore.restore(store, TEST_NOW, allowDevToken = true)
        assertEquals(SessionState.SignedIn(null, devToken = true), allowed)

        val blockedStore = FakeSessionStore().apply {
            stored = StoredAuth.DevToken("1234")
        }
        val blocked = SessionRestore.restore(blockedStore, TEST_NOW, allowDevToken = false)
        assertEquals(SessionState.SignedOut(), blocked)
        assertNull(blockedStore.stored)
        assertTrue(blockedStore.clearCalls == 1)
    }

    @Test
    fun `expiry helpers honor server boundaries`() {
        val session = testSession(now = TEST_NOW, absoluteExpiresAt = TEST_NOW + 10)
        assertTrue(!isSessionExpired(session, TEST_NOW))
        assertTrue(isSessionExpired(session, TEST_NOW + 10))
        assertTrue(!isRefreshExpired(session, TEST_NOW))
        assertTrue(isRefreshExpired(session, session.refreshExpiresAt))
    }
}
