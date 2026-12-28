package com.goflex.deposit.data.api

import com.goflex.deposit.data.auth.RefreshAttempt
import com.goflex.deposit.data.auth.RefreshOutcome
import com.goflex.deposit.data.auth.SessionState
import com.goflex.deposit.data.auth.SessionStateHolder
import com.goflex.deposit.data.auth.StoredAuth
import com.goflex.deposit.data.auth.TokenRefreshCoordinator
import com.goflex.deposit.testutil.FakeSessionStore
import com.goflex.deposit.testutil.TEST_NOW
import com.goflex.deposit.testutil.problemBody
import com.goflex.deposit.testutil.testSession
import com.goflex.deposit.testutil.testUser
import okhttp3.Call
import okhttp3.Connection
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException
import java.util.concurrent.TimeUnit

class AuthInterceptorTest {

    private fun sessionStore(access: String = "access-1") = FakeSessionStore().apply {
        stored = StoredAuth.Session(testSession(access = access))
    }

    private fun coordinator(
        store: FakeSessionStore,
        holder: SessionStateHolder,
        refresh: suspend (String) -> RefreshOutcome,
    ) = TokenRefreshCoordinator(store, holder, { TEST_NOW }, refresh)

    private fun request(path: String, method: String = "POST"): Request =
        Request.Builder()
            .url("http://127.0.0.1:8000$path")
            .method(method, if (method == "GET") null else "{}".toRequestBody("application/json".toMediaType()))
            .build()

    private fun response(request: Request, code: Int, body: String = "{}"): Response =
        Response.Builder()
            .request(request)
            .protocol(Protocol.HTTP_1_1)
            .code(code)
            .message(if (code in 200..299) "OK" else "Error")
            .body(body.toResponseBody("application/json".toMediaType()))
            .build()

    @Test
    fun `adds bearer header and keeps tokens and credentials out of the url`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) {
                refreshCalls++
                RefreshOutcome.Rejected
            },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req -> response(req, 200) }

        val result = sut.intercept(chain)

        assertEquals(200, result.code)
        assertEquals(1, chain.seen.size)
        val sent = chain.seen.single()
        assertEquals("Bearer access-1", sent.header("Authorization"))
        assertEquals("application/json", sent.header("Accept"))
        assertEquals("http://127.0.0.1:8000/api/v1/receptions/scan", sent.url.toString())
        assertNull(sent.url.query)
        assertEquals(0, refreshCalls)
    }

    @Test
    fun `login and refresh endpoints never receive bearer header`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) { RefreshOutcome.Rejected },
        )

        for (path in listOf("/api/v1/auth/android/login", "/api/v1/auth/android/refresh")) {
            val chain = RecordingChain(request(path)) { req -> response(req, 200) }
            sut.intercept(chain)
            assertNull(chain.seen.single().header("Authorization"))
        }
    }

    @Test
    fun `logout and password requests carry bearer token`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) { RefreshOutcome.Rejected },
        )
        for (path in listOf("/api/v1/auth/logout", "/api/v1/auth/password")) {
            val chain = RecordingChain(request(path, "PUT")) { req -> response(req, 204) }
            sut.intercept(chain)
            assertEquals("Bearer access-1", chain.seen.single().header("Authorization"))
        }
    }

    @Test
    fun `401 triggers a single refresh and retries with the rotated access token`() {
        val store = sessionStore(access = "access-1")
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) { token ->
                refreshCalls++
                assertEquals("refresh-1", token)
                RefreshOutcome.Success(
                    testSession(access = "access-2", refresh = "refresh-2", now = TEST_NOW),
                )
            },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req ->
            if (req.header("Authorization") == "Bearer access-1") {
                response(req, 401, problemBody("unauthorized", "expirado", 401))
            } else {
                response(req, 200)
            }
        }

        val result = sut.intercept(chain)

        assertEquals(200, result.code)
        assertEquals(1, refreshCalls)
        assertEquals(2, chain.seen.size)
        assertEquals("Bearer access-1", chain.seen[0].header("Authorization"))
        assertEquals("Bearer access-2", chain.seen[1].header("Authorization"))
        val stored = (store.stored as StoredAuth.Session).session
        assertEquals("access-2", stored.accessToken)
        assertEquals("refresh-2", stored.refreshToken)
    }

    @Test
    fun `rejected refresh clears tokens and returns original 401 without retrying`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) {
                refreshCalls++
                RefreshOutcome.Rejected
            },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req ->
            response(req, 401, problemBody("unauthorized", "revocada", 401))
        }

        val result = sut.intercept(chain)

        assertEquals(401, result.code)
        assertEquals(1, refreshCalls)
        assertEquals(1, chain.seen.size)
        assertNull(store.stored)
        assertEquals(SessionState.SignedOut("Tu sesión expiró o fue revocada. Iniciá sesión de nuevo."), holder.state.value)
    }

    @Test
    fun `transient refresh failure throws IOException and preserves session`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) { RefreshOutcome.TransientFailure },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req ->
            response(req, 401, problemBody("unauthorized", "expirado", 401))
        }

        assertThrows(IOException::class.java) { sut.intercept(chain) }
        assertNotNull(store.stored)
        assertTrue(holder.state.value is SessionState.SignedIn)
    }

    @Test
    fun `403 never triggers token refresh`() {
        val store = sessionStore()
        val holder = SessionStateHolder(SessionState.SignedIn(testUser()))
        var refreshCalls = 0
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) {
                refreshCalls++
                RefreshOutcome.Success(testSession())
            },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req ->
            response(req, 403, problemBody("forbidden", "sin permiso", 403))
        }

        val result = sut.intercept(chain)

        assertEquals(403, result.code)
        assertEquals(0, refreshCalls)
        assertEquals(1, chain.seen.size)
        assertNotNull(store.stored)
    }

    @Test
    fun `dev token 401 is not refreshed`() {
        val store = FakeSessionStore().apply { stored = StoredAuth.DevToken("1234") }
        val holder = SessionStateHolder(SessionState.SignedIn(null, devToken = true))
        var refreshCalls = 0
        val sut = AuthInterceptor(
            store,
            coordinator(store, holder) {
                refreshCalls++
                RefreshOutcome.Rejected
            },
        )
        val chain = RecordingChain(request("/api/v1/receptions/scan")) { req ->
            response(req, 401, problemBody("unauthorized", "token invalido", 401))
        }

        val result = sut.intercept(chain)

        assertEquals(401, result.code)
        assertEquals(0, refreshCalls)
        assertEquals("Bearer 1234", chain.seen.single().header("Authorization"))
        assertEquals(StoredAuth.DevToken("1234"), store.stored)
    }

    private class RecordingChain(
        initial: Request,
        private val handler: (Request) -> Response,
    ) : Interceptor.Chain {
        private var current: Request = initial
        val seen = mutableListOf<Request>()

        override fun request(): Request = current

        override fun proceed(request: Request): Response {
            current = request
            seen.add(request)
            return handler(request)
        }

        override fun connection(): Connection? = null

        override fun call(): Call = throw UnsupportedOperationException("no usado")

        override fun connectTimeoutMillis(): Int = 10_000

        override fun withConnectTimeout(timeout: Int, unit: TimeUnit): Interceptor.Chain = this

        override fun readTimeoutMillis(): Int = 20_000

        override fun withReadTimeout(timeout: Int, unit: TimeUnit): Interceptor.Chain = this

        override fun writeTimeoutMillis(): Int = 20_000

        override fun withWriteTimeout(timeout: Int, unit: TimeUnit): Interceptor.Chain = this
    }
}
