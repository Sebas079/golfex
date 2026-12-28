package com.goflex.deposit.data.auth

import com.goflex.deposit.testutil.TEST_NOW
import com.goflex.deposit.testutil.testUser
import com.goflex.deposit.testutil.tokenPairResponse
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class AuthModelsTest {

    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun `parses token pair response from openapi contract`() {
        val raw = """
            {
              "access_token": "jwt-access",
              "access_token_expires_at": "2026-12-27T10:15:00Z",
              "refresh_token": "opaque-refresh",
              "refresh_token_expires_at": "2027-01-26T10:00:00Z",
              "absolute_expires_at": "2027-01-26T10:00:00Z",
              "user": {
                "id": "1a2b3c4d-5e6f-4071-8293-a4b5c6d7e8f9",
                "username": "operador",
                "display_name": "Operador Depósito",
                "role": "operador",
                "must_change_password": true
              }
            }
        """.trimIndent()
        val body = json.decodeFromString<TokenPairResponse>(raw)
        val session = body.toAuthSession()
        assertNotNull(session)
        session!!
        assertEquals("jwt-access", session.accessToken)
        assertEquals("opaque-refresh", session.refreshToken)
        assertEquals(
            java.time.Instant.parse("2026-12-27T10:15:00Z").epochSecond,
            session.accessExpiresAt,
        )
        assertEquals(
            java.time.Instant.parse("2027-01-26T10:00:00Z").epochSecond,
            session.absoluteExpiresAt,
        )
        assertEquals("Operador Depósito", session.user.displayName)
        assertEquals(true, session.user.mustChangePassword)
    }

    @Test
    fun `parses offsets and Z timestamps`() {
        val expected = java.time.Instant.parse("2027-01-15T08:00:00Z").epochSecond
        assertEquals(expected, parseEpochSeconds("2027-01-15T08:00:00Z"))
        assertEquals(expected, parseEpochSeconds("2027-01-15T05:00:00-03:00"))
        assertEquals(expected, parseEpochSeconds(" 2027-01-15T08:00:00+00:00 "))
    }

    @Test
    fun `rejects invalid timestamps and blank tokens`() {
        assertNull(parseEpochSeconds("no-es-fecha"))
        val badDate = tokenPairResponse().copy(accessTokenExpiresAt = "invalid")
        assertNull(badDate.toAuthSession())
        val blankAccess = tokenPairResponse(access = " ")
        assertNull(blankAccess.toAuthSession())
    }

    @Test
    fun `builds session with server expirations untouched`() {
        val pair = tokenPairResponse(
            now = TEST_NOW,
            absoluteExpiresAt = TEST_NOW + 30L * 24 * 3600,
            user = testUser(mustChangePassword = false),
        )
        val session = pair.toAuthSession()!!
        assertEquals(TEST_NOW + 30L * 24 * 3600, session.absoluteExpiresAt)
        assertEquals(TEST_NOW + 30L * 24 * 3600, session.refreshExpiresAt)
        assertEquals(TEST_NOW + 900L, session.accessExpiresAt)
    }
}
