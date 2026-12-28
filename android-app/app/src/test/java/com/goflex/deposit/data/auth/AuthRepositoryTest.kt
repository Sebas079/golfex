package com.goflex.deposit.data.auth

import com.goflex.deposit.testutil.FakeGoflexApi
import com.goflex.deposit.testutil.FakeSessionStore
import com.goflex.deposit.testutil.TEST_NOW
import com.goflex.deposit.testutil.errorResponse
import com.goflex.deposit.testutil.problemBody
import com.goflex.deposit.testutil.testSession
import com.goflex.deposit.testutil.testUser
import com.goflex.deposit.testutil.tokenPairResponse
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response
import java.io.IOException

class AuthRepositoryTest {

    private fun repo(
        store: FakeSessionStore,
        api: FakeGoflexApi,
        holder: SessionStateHolder,
        allowDevToken: Boolean = false,
    ) = AuthRepository(
        store = store,
        apiProvider = { api },
        holder = holder,
        allowDevToken = allowDevToken,
    )

    @Test
    fun `successful login stores session and signs in`() = runBlocking {
        val store = FakeSessionStore(initialBaseUrl = "http://192.168.0.96:8000/")
        val api = FakeGoflexApi().apply {
            loginHandler = { Response.success(tokenPairResponse(access = "a1", refresh = "r1")) }
        }
        val holder = SessionStateHolder(SessionState.SignedOut())
        val user = testUser()
        val sut = repo(store, api, holder)

        val outcome = sut.login("http://127.0.0.1:8000", "  operador ", "secreto")

        assertEquals(LoginOutcome.Success, outcome)
        assertEquals("http://127.0.0.1:8000/", store.apiBaseUrl)
        assertEquals("operador", api.lastLogin?.username)
        assertEquals("secreto", api.lastLogin?.password)
        val stored = (store.stored as StoredAuth.Session).session
        assertEquals("a1", stored.accessToken)
        assertEquals("r1", stored.refreshToken)
        assertEquals(SessionState.SignedIn(user), holder.state.value)
    }

    @Test
    fun `login with must_change_password enters forced password change`() = runBlocking {
        val store = FakeSessionStore()
        val lockedUser = testUser(mustChangePassword = true)
        val api = FakeGoflexApi().apply {
            loginHandler = { Response.success(tokenPairResponse(user = lockedUser)) }
        }
        val holder = SessionStateHolder(SessionState.SignedOut())
        val sut = repo(store, api, holder)

        val outcome = sut.login("http://127.0.0.1:8000/", "operador", "secreto")

        assertEquals(LoginOutcome.Success, outcome)
        assertEquals(SessionState.PasswordChangeRequired(lockedUser), holder.state.value)
        assertTrue(store.stored is StoredAuth.Session)
    }

    @Test
    fun `invalid credentials inactive or locked account share generic message`() = runBlocking {
        val store = FakeSessionStore()
        val api = FakeGoflexApi().apply {
            loginHandler = { errorResponse(401, problemBody("invalid_credentials", "detalle interno", 401)) }
        }
        val holder = SessionStateHolder(SessionState.SignedOut())
        val sut = repo(store, api, holder)

        val outcome = sut.login("http://127.0.0.1:8000/", "operador", "incorrecta")

        assertEquals(LoginOutcome.Failure(AuthMessages.INVALID_CREDENTIALS), outcome)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(), holder.state.value)
    }

    @Test
    fun `rate limit returns dedicated message`() = runBlocking {
        val store = FakeSessionStore()
        val api = FakeGoflexApi().apply {
            loginHandler = { errorResponse(429, problemBody("rate_limited", "muchos intentos", 429)) }
        }
        val sut = repo(store, api, SessionStateHolder(SessionState.SignedOut()))

        val outcome = sut.login("http://127.0.0.1:8000/", "operador", "x")

        assertEquals(LoginOutcome.Failure(AuthMessages.RATE_LIMITED), outcome)
    }

    @Test
    fun `login validation errors and server errors are mapped`() = runBlocking {
        val store = FakeSessionStore()
        val api = FakeGoflexApi().apply {
            loginHandler = { errorResponse(422, "{}") }
        }
        val sut = repo(store, api, SessionStateHolder(SessionState.SignedOut()))
        assertEquals(
            LoginOutcome.Failure(AuthMessages.LOGIN_VALIDATION),
            sut.login("http://127.0.0.1:8000/", "operador", "x"),
        )

        api.loginHandler = { errorResponse(500, problemBody("internal_error", "Error del servidor", 500)) }
        assertEquals(
            LoginOutcome.Failure("Error del servidor"),
            sut.login("http://127.0.0.1:8000/", "operador", "x"),
        )

        api.loginHandler = { throw IOException("sin red") }
        assertEquals(
            LoginOutcome.Failure(AuthMessages.NETWORK),
            sut.login("http://127.0.0.1:8000/", "operador", "x"),
        )
    }

    @Test
    fun `invalid server token payload is rejected without storing`() = runBlocking {
        val store = FakeSessionStore()
        val api = FakeGoflexApi().apply {
            loginHandler = {
                Response.success(tokenPairResponse().copy(absoluteExpiresAt = "no-es-fecha"))
            }
        }
        val holder = SessionStateHolder(SessionState.SignedOut())
        val sut = repo(store, api, holder)

        val outcome = sut.login("http://127.0.0.1:8000/", "operador", "secreto")

        assertEquals(LoginOutcome.Failure(AuthMessages.INVALID_SERVER_RESPONSE), outcome)
        assertNull(store.stored)
    }

    @Test
    fun `login validates url without credentials and required fields`() = runBlocking {
        val store = FakeSessionStore()
        val api = FakeGoflexApi()
        val sut = repo(store, api, SessionStateHolder(SessionState.SignedOut()))

        assertEquals(
            LoginOutcome.Failure(AuthInputValidator.URL_CREDENTIALS),
            sut.login("http://user:pass@127.0.0.1:8000", "operador", "secreto"),
        )
        assertEquals(
            LoginOutcome.Failure(AuthInputValidator.URL_EXTRA),
            sut.login("http://127.0.0.1:8000/?token=abc", "operador", "secreto"),
        )
        assertEquals(
            LoginOutcome.Failure(AuthInputValidator.URL_SCHEME),
            sut.login("ftp://127.0.0.1:8000", "operador", "secreto"),
        )
        assertEquals(
            LoginOutcome.Failure(AuthInputValidator.CREDENTIALS_REQUIRED),
            sut.login("http://127.0.0.1:8000", "  ", "secreto"),
        )
        assertEquals(
            LoginOutcome.Failure(AuthInputValidator.CREDENTIALS_REQUIRED),
            sut.login("http://127.0.0.1:8000", "operador", ""),
        )
        assertEquals(0, api.loginCalls)
    }

    @Test
    fun `logout revokes server session and always clears local tokens`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val api = FakeGoflexApi()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = repo(store, api, holder)

        sut.logout()

        assertEquals(1, api.logoutCalls)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(), holder.state.value)
    }

    @Test
    fun `logout clears local tokens even when backend is unreachable`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val api = FakeGoflexApi().apply {
            logoutHandler = { throw IOException("offline") }
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = repo(store, api, holder)

        sut.logout()

        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(), holder.state.value)
    }

    @Test
    fun `logout with dev token does not call backend and clears token`() = runBlocking {
        val store = FakeSessionStore().apply { stored = StoredAuth.DevToken("1234") }
        val api = FakeGoflexApi()
        val holder = SessionStateHolder(SessionState.SignedIn(null, devToken = true))
        val sut = repo(store, api, holder, allowDevToken = true)

        sut.logout()

        assertEquals(0, api.logoutCalls)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(), holder.state.value)
    }

    @Test
    fun `change password success clears tokens and returns to login with notice`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val api = FakeGoflexApi()
        val holder = SessionStateHolder(SessionState.PasswordChangeRequired(testUser(mustChangePassword = true)))
        val sut = repo(store, api, holder)

        val outcome = sut.changePassword("actual", "NuevaClave#2026")

        assertEquals(ChangePasswordOutcome.Success, outcome)
        assertEquals("actual", api.lastChangePassword?.currentPassword)
        assertEquals("NuevaClave#2026", api.lastChangePassword?.newPassword)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.PASSWORD_CHANGED), holder.state.value)
    }

    @Test
    fun `change password surfaces backend policy errors without clearing session`() = runBlocking {
        val session = testSession()
        val store = FakeSessionStore().apply { stored = StoredAuth.Session(session) }
        val locked = SessionStateHolder(SessionState.PasswordChangeRequired(session.user))
        val api = FakeGoflexApi().apply {
            changePasswordHandler = {
                errorResponse(
                    422,
                    problemBody(
                        "password_policy_violation",
                        "La contraseña debe tener entre 12 y 128 caracteres.",
                    ),
                )
            }
        }
        val sut = repo(store, api, locked)

        val outcome = sut.changePassword("actual", "debil")

        assertEquals(
            ChangePasswordOutcome.Failure("La contraseña debe tener entre 12 y 128 caracteres."),
            outcome,
        )
        assertTrue(store.stored is StoredAuth.Session)

        api.changePasswordHandler = {
            errorResponse(
                422,
                problemBody("current_password_invalid", "La contraseña actual no coincide."),
            )
        }
        assertEquals(
            ChangePasswordOutcome.Failure("La contraseña actual no coincide."),
            sut.changePassword("mala", "NuevaClave#2026"),
        )
        assertTrue(store.stored is StoredAuth.Session)
    }

    @Test
    fun `change password with expired session signs out`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val api = FakeGoflexApi().apply {
            changePasswordHandler = { errorResponse(401, problemBody("unauthorized", "no auth", 401)) }
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = repo(store, api, holder)

        val outcome = sut.changePassword("actual", "NuevaClave#2026")

        assertEquals(ChangePasswordOutcome.Failure(AuthMessages.SESSION_EXPIRED), outcome)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), holder.state.value)
    }

    @Test
    fun `change password network error keeps session`() = runBlocking {
        val store = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val api = FakeGoflexApi().apply {
            changePasswordHandler = { throw IOException("offline") }
        }
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = repo(store, api, holder)

        assertEquals(
            ChangePasswordOutcome.Failure(AuthMessages.NETWORK),
            sut.changePassword("actual", "NuevaClave#2026"),
        )
        assertTrue(store.stored is StoredAuth.Session)
        assertTrue(holder.state.value is SessionState.SignedIn)
    }

    @Test
    fun `dev mode only available when allowed`() {
        val store = FakeSessionStore()
        val api = FakeGoflexApi()
        val holder = SessionStateHolder(SessionState.SignedOut())

        val blocked = repo(store, api, holder, allowDevToken = false)
            .enterDevMode("http://127.0.0.1:8000", "1234")
        assertEquals(LoginOutcome.Failure(AuthInputValidator.DEV_MODE_DISABLED), blocked)
        assertNull(store.stored)

        val allowed = repo(store, api, holder, allowDevToken = true)
            .enterDevMode("http://127.0.0.1:8000", " 1234 ")
        assertEquals(LoginOutcome.Success, allowed)
        assertEquals(StoredAuth.DevToken("1234"), store.stored)
        assertEquals(SessionState.SignedIn(null, devToken = true), holder.state.value)

        val empty = repo(store, api, holder, allowDevToken = true)
            .enterDevMode("http://127.0.0.1:8000", " ")
        assertEquals(LoginOutcome.Failure(AuthInputValidator.DEV_TOKEN_REQUIRED), empty)
    }

    @Test
    fun `handle unauthorized distinguishes dev token and session notices`() {
        val devStore = FakeSessionStore().apply { stored = StoredAuth.DevToken("1234") }
        val devHolder = SessionStateHolder(SessionState.SignedIn(null, devToken = true))
        repo(devStore, FakeGoflexApi(), devHolder, allowDevToken = true).handleUnauthorized()
        assertNull(devStore.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.DEV_TOKEN_INVALID), devHolder.state.value)

        val sessionStore = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession())
        }
        val sessionHolder = SessionStateHolder(SessionState.SignedIn(testUser()))
        repo(sessionStore, FakeGoflexApi(), sessionHolder).handleUnauthorized()
        assertNull(sessionStore.stored)
        assertEquals(SessionState.SignedOut(AuthMessages.SESSION_EXPIRED), sessionHolder.state.value)
    }

    @Test
    fun `handle forbidden escalates to password change only when pending`() {
        val lockedUser = testUser(mustChangePassword = true)
        val lockedStore = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(user = lockedUser))
        }
        val lockedHolder = SessionStateHolder(SessionState.SignedIn(lockedUser))
        repo(lockedStore, FakeGoflexApi(), lockedHolder).handleForbidden()
        assertEquals(SessionState.PasswordChangeRequired(lockedUser), lockedHolder.state.value)
        assertTrue(lockedStore.stored is StoredAuth.Session)

        val normalUser = testUser()
        val normalStore = FakeSessionStore().apply {
            stored = StoredAuth.Session(testSession(user = normalUser))
        }
        val normalHolder = SessionStateHolder(SessionState.SignedIn(normalUser))
        repo(normalStore, FakeGoflexApi(), normalHolder).handleForbidden()
        assertEquals(SessionState.SignedIn(normalUser), normalHolder.state.value)
    }

    @Test
    fun `base url getter reflects stored url`() {
        val store = FakeSessionStore(initialBaseUrl = "http://127.0.0.1:8000/")
        val sut = repo(store, FakeGoflexApi(), SessionStateHolder(SessionState.SignedOut()))
        assertEquals("http://127.0.0.1:8000/", sut.baseUrl)
        store.stored = StoredAuth.Session(testSession(now = TEST_NOW))
        assertTrue(store.stored != null)
    }
}
