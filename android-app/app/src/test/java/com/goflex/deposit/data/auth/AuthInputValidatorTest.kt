package com.goflex.deposit.data.auth

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthInputValidatorTest {

    @Test
    fun `accepts http and https base urls and normalizes trailing slash`() {
        assertEquals(
            "http://127.0.0.1:8000/",
            AuthInputValidator.validateBaseUrl(" http://127.0.0.1:8000 ").normalized,
        )
        assertEquals(
            "https://api.goflex.example/",
            AuthInputValidator.validateBaseUrl("https://api.goflex.example/").normalized,
        )
    }

    @Test
    fun `rejects urls with credentials query fragments or invalid scheme`() {
        assertEquals(
            AuthInputValidator.URL_REQUIRED,
            AuthInputValidator.validateBaseUrl("  ").error,
        )
        assertEquals(
            AuthInputValidator.URL_SCHEME,
            AuthInputValidator.validateBaseUrl("ftp://127.0.0.1:8000").error,
        )
        assertEquals(
            AuthInputValidator.URL_CREDENTIALS,
            AuthInputValidator.validateBaseUrl("http://user:secret@127.0.0.1:8000").error,
        )
        assertEquals(
            AuthInputValidator.URL_EXTRA,
            AuthInputValidator.validateBaseUrl("http://127.0.0.1:8000/?access_token=abc").error,
        )
        assertEquals(
            AuthInputValidator.URL_EXTRA,
            AuthInputValidator.validateBaseUrl("http://127.0.0.1:8000/#token").error,
        )
    }

    @Test
    fun `normalizes username without touching password`() {
        assertEquals("operador", AuthInputValidator.normalizeUsername("  operador  "))
        assertEquals("Operador", AuthInputValidator.normalizeUsername("Operador"))
    }

    @Test
    fun `validates required login credentials`() {
        assertNull(AuthInputValidator.validateCredentials("operador", "secreto"))
        val blankUser = AuthInputValidator.validateCredentials("   ", "secreto")
        assertTrue(blankUser != null)
        assertEquals(
            AuthInputValidator.CREDENTIALS_REQUIRED,
            AuthInputValidator.validateCredentials("operador", ""),
        )
    }

    @Test
    fun `validates password change confirmation fields`() {
        assertNull(
            AuthInputValidator.validatePasswordChange(
                current = "actual",
                newPassword = "NuevaClave#2026",
                confirm = "NuevaClave#2026",
            ),
        )
        assertEquals(
            AuthInputValidator.PASSWORD_FIELDS_REQUIRED,
            AuthInputValidator.validatePasswordChange("", "NuevaClave#2026", "NuevaClave#2026"),
        )
        assertEquals(
            AuthInputValidator.PASSWORD_FIELDS_REQUIRED,
            AuthInputValidator.validatePasswordChange("actual", "", ""),
        )
        assertEquals(
            AuthInputValidator.PASSWORD_MISMATCH,
            AuthInputValidator.validatePasswordChange("actual", "NuevaClave#2026", "OtraClave#2026"),
        )
    }
}
