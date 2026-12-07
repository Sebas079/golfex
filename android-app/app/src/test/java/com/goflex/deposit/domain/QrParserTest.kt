package com.goflex.deposit.domain

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class QrParserTest {

    private fun valid(raw: String): QrParseResult.Valid {
        val result = QrParser.parse(raw)
        assertTrue("Se esperaba un QR valido, llego: $result", result is QrParseResult.Valid)
        return result as QrParseResult.Valid
    }

    private fun invalid(raw: String?) {
        assertTrue("Se esperaba un QR invalido, llego: ${QrParser.parse(raw)}", QrParser.parse(raw) is QrParseResult.Invalid)
    }

    @Test
    fun `parses json payload with all fields`() {
        val payload = valid(
            """{"id":"4212345678","sender_id":"ML-1","hash_code":"abc","security_digit":"0421"}""",
        ).payload

        assertEquals("4212345678", payload.id)
        assertEquals("ML-1", payload.senderId)
        assertEquals("abc", payload.hashCodeValue)
        assertEquals("0421", payload.securityDigit)
        assertFalse(payload.confirmDuplicate)
    }

    @Test
    fun `json nulls and blanks become null`() {
        val payload = valid("""{"id":"4212","sender_id":null,"hash_code":"  "}""").payload

        assertEquals("4212", payload.id)
        assertNull(payload.senderId)
        assertNull(payload.hashCodeValue)
        assertNull(payload.securityDigit)
    }

    @Test
    fun `json numeric field is rejected`() {
        invalid("""{"id":4212345678}""")
    }

    @Test
    fun `json array is rejected`() {
        invalid("""[{"id":"4212"}]""")
    }

    @Test
    fun `parses delimited key value pairs`() {
        val payload = valid("id=4212345678;sender_id=ML-99\nsecurity_digit:1234").payload

        assertEquals("4212345678", payload.id)
        assertEquals("ML-99", payload.senderId)
        assertEquals("1234", payload.securityDigit)
    }

    @Test
    fun `parses url query string`() {
        val payload = valid("https://ml.example/scan?id=4212345678&sender_id=ML-1").payload

        assertEquals("4212345678", payload.id)
        assertEquals("ML-1", payload.senderId)
    }

    @Test
    fun `decodes url encoded values`() {
        val payload = valid("https://ml.example/scan?id=4212&sender_id=ML%2D1").payload

        assertEquals("ML-1", payload.senderId)
    }

    @Test
    fun `rejects empty payload`() {
        invalid("")
        invalid("   ")
        invalid(null)
    }

    @Test
    fun `rejects payload without id`() {
        invalid("sender_id=ML-1")
        invalid("""{"sender_id":"ML-1"}""")
    }

    @Test
    fun `rejects id without alphanumeric characters`() {
        invalid("""{"id":"###"}""")
    }

    @Test
    fun `rejects control characters`() {
        invalid("{\"id\":\"4212\\u0001\"}")
    }

    @Test
    fun `rejects values over the field limit`() {
        invalid("""{"id":"${"9".repeat(129)}"}""")
    }

    @Test
    fun `ignores unknown delimited keys`() {
        val payload = valid("id=4212;color=rojo").payload

        assertEquals("4212", payload.id)
    }
}
