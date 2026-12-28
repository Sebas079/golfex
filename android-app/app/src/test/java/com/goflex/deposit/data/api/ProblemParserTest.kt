package com.goflex.deposit.data.api

import com.goflex.deposit.testutil.problemBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ProblemParserTest {

    @Test
    fun `parses rfc7807 problem with code and detail`() {
        val problem = parseProblemJson(problemBody("password_policy_violation", "Contraseña débil"))
        assertEquals("password_policy_violation", problem?.code)
        assertEquals("Contraseña débil", problem?.detail)
        assertEquals(422, problem?.status)
    }

    @Test
    fun `returns null for empty or invalid payloads`() {
        assertNull(parseProblemJson(null))
        assertNull(parseProblemJson("  "))
        assertNull(parseProblemJson("no-es-json"))
    }
}
