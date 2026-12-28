package com.goflex.deposit.testutil

import com.goflex.deposit.data.api.GoflexApi
import com.goflex.deposit.data.api.ReceptionResponse
import com.goflex.deposit.data.api.ScanRequest
import com.goflex.deposit.data.auth.AuthSession
import com.goflex.deposit.data.auth.AuthUser
import com.goflex.deposit.data.auth.ChangePasswordRequest
import com.goflex.deposit.data.auth.LoginRequest
import com.goflex.deposit.data.auth.RefreshTokenRequest
import com.goflex.deposit.data.auth.SessionStore
import com.goflex.deposit.data.auth.StoredAuth
import com.goflex.deposit.data.auth.TokenPairResponse
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import retrofit2.Response
import java.time.Instant

const val TEST_NOW: Long = 1_800_000_000L

fun testUser(
    id: String = "u-1",
    username: String = "operador",
    displayName: String = "Operador Depósito",
    role: String = "operador",
    mustChangePassword: Boolean = false,
) = AuthUser(
    id = id,
    username = username,
    displayName = displayName,
    role = role,
    mustChangePassword = mustChangePassword,
)

fun testSession(
    access: String = "access-1",
    refresh: String = "refresh-1",
    now: Long = TEST_NOW,
    absoluteExpiresAt: Long = now + 30L * 24 * 3600,
    refreshExpiresAt: Long = absoluteExpiresAt,
    accessExpiresAt: Long = now + 900,
    user: AuthUser = testUser(),
) = AuthSession(
    accessToken = access,
    refreshToken = refresh,
    accessExpiresAt = accessExpiresAt,
    refreshExpiresAt = refreshExpiresAt,
    absoluteExpiresAt = absoluteExpiresAt,
    user = user,
)

fun tokenPairResponse(
    access: String = "access-1",
    refresh: String = "refresh-1",
    now: Long = TEST_NOW,
    accessExpiresAt: Long = now + 900,
    refreshExpiresAt: Long = now + 30L * 24 * 3600,
    absoluteExpiresAt: Long = now + 30L * 24 * 3600,
    user: AuthUser = testUser(),
) = TokenPairResponse(
    accessToken = access,
    accessTokenExpiresAt = Instant.ofEpochSecond(accessExpiresAt).toString(),
    refreshToken = refresh,
    refreshTokenExpiresAt = Instant.ofEpochSecond(refreshExpiresAt).toString(),
    absoluteExpiresAt = Instant.ofEpochSecond(absoluteExpiresAt).toString(),
    user = user,
)

fun <T> errorResponse(code: Int, body: String = "{}"): Response<T> =
    Response.error(code, body.toResponseBody("application/problem+json".toMediaType()))

fun problemBody(code: String, detail: String, status: Int = 422): String =
    """{"type":"https://goflex.local/problems/$code","title":"Error","status":$status,""" +
        """"code":"$code","correlation_id":"corr-1","detail":"$detail"}"""

class FakeSessionStore(
    initialBaseUrl: String = "http://127.0.0.1:8000/",
    var stored: StoredAuth? = null,
) : SessionStore {

    override var apiBaseUrl: String = initialBaseUrl
        private set

    var saveBaseUrlCalls = 0
    var saveSessionCalls = 0
    var clearCalls = 0

    override fun saveBaseUrl(baseUrl: String) {
        saveBaseUrlCalls++
        apiBaseUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
    }

    override fun loadAuth(): StoredAuth? = stored

    override fun saveSession(session: AuthSession) {
        saveSessionCalls++
        stored = StoredAuth.Session(session)
    }

    override fun saveDevToken(baseUrl: String, token: String) {
        apiBaseUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        stored = StoredAuth.DevToken(token)
    }

    override fun clearAuth() {
        clearCalls++
        stored = null
    }
}

class FakeGoflexApi : GoflexApi {

    var loginHandler: suspend (LoginRequest) -> Response<TokenPairResponse> = {
        throw UnsupportedOperationException("login no configurado")
    }
    var refreshHandler: suspend (RefreshTokenRequest) -> Response<TokenPairResponse> = {
        throw UnsupportedOperationException("refresh no configurado")
    }
    var logoutHandler: suspend () -> Response<Unit> = { Response.success(Unit) }
    var changePasswordHandler: suspend (ChangePasswordRequest) -> Response<Unit> = {
        Response.success(Unit)
    }
    var scanHandler: suspend (ScanRequest) -> Response<ReceptionResponse> = {
        throw UnsupportedOperationException("scan no configurado")
    }

    var loginCalls = 0
    var refreshCalls = 0
    var logoutCalls = 0
    var changePasswordCalls = 0
    var scanCalls = 0
    var lastLogin: LoginRequest? = null
    var lastRefresh: RefreshTokenRequest? = null
    var lastChangePassword: ChangePasswordRequest? = null

    override suspend fun scan(body: ScanRequest): Response<ReceptionResponse> {
        scanCalls++
        return scanHandler(body)
    }

    override suspend fun loginAndroid(body: LoginRequest): Response<TokenPairResponse> {
        loginCalls++
        lastLogin = body
        return loginHandler(body)
    }

    override suspend fun refreshAndroid(body: RefreshTokenRequest): Response<TokenPairResponse> {
        refreshCalls++
        lastRefresh = body
        return refreshHandler(body)
    }

    override suspend fun logout(): Response<Unit> {
        logoutCalls++
        return logoutHandler()
    }

    override suspend fun changePassword(body: ChangePasswordRequest): Response<Unit> {
        changePasswordCalls++
        lastChangePassword = body
        return changePasswordHandler(body)
    }
}
