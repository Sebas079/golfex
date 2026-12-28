package com.goflex.deposit.data

import com.goflex.deposit.data.api.ApiClient
import com.goflex.deposit.data.api.Problem
import com.goflex.deposit.data.api.ReceptionResponse
import com.goflex.deposit.data.api.ScanRequest
import com.goflex.deposit.data.auth.AuthMessages
import kotlinx.coroutines.CancellationException
import java.io.IOException
import java.net.SocketTimeoutException

sealed interface ScanOutcome {
    data class Created(val reception: ReceptionResponse) : ScanOutcome

    /** 409 `duplicate_package`: el operador decide (RF-005/RF-006). */
    data class Duplicate(val problem: Problem) : ScanOutcome

    data class Failure(
        val message: String,
        val unauthorized: Boolean = false,
        val forbidden: Boolean = false,
        val retryable: Boolean = true,
    ) : ScanOutcome
}

class ReceptionRepository(private val client: ApiClient) {

    suspend fun scan(payload: ScanRequest, confirmDuplicate: Boolean): ScanOutcome {
        val body = payload.copy(confirmDuplicate = confirmDuplicate)
        return try {
            val response = client.api().scan(body)
            val reception = response.body()
            when {
                response.isSuccessful && reception != null -> ScanOutcome.Created(reception)

                response.code() == 401 -> ScanOutcome.Failure(
                    message = AuthMessages.SESSION_EXPIRED,
                    unauthorized = true,
                    retryable = false,
                )

                // RF-032/RF-033: permiso denegado o cambio de contraseña
                // pendiente. El servidor no modifico datos; solo se informa.
                response.code() == 403 -> {
                    val problem = client.parseProblem(response.errorBody()?.string())
                    ScanOutcome.Failure(
                        message = problem?.detail ?: AuthMessages.FORBIDDEN,
                        forbidden = true,
                        retryable = false,
                    )
                }

                response.code() == 409 -> {
                    val problem = client.parseProblem(response.errorBody()?.string())
                    if (problem?.code == DUPLICATE_CODE) {
                        ScanOutcome.Duplicate(problem)
                    } else {
                        ScanOutcome.Failure(
                            message = problem?.detail ?: GENERIC,
                            retryable = false,
                        )
                    }
                }

                response.code() == 422 -> {
                    val problem = client.parseProblem(response.errorBody()?.string())
                    ScanOutcome.Failure(
                        message = problem?.detail ?: INVALID_QR,
                        retryable = false,
                    )
                }

                else -> {
                    val problem = client.parseProblem(response.errorBody()?.string())
                    ScanOutcome.Failure(message = problem?.detail ?: GENERIC)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: SocketTimeoutException) {
            ScanOutcome.Failure(TIMEOUT)
        } catch (e: IOException) {
            ScanOutcome.Failure(NETWORK)
        } catch (e: Exception) {
            ScanOutcome.Failure(GENERIC)
        }
    }

    companion object {
        private const val DUPLICATE_CODE = "duplicate_package"
        private const val NETWORK =
            "No se pudo conectar con el servidor. Revisá la URL y la red Wi-Fi."
        private const val TIMEOUT =
            "El servidor tardó demasiado en responder. Intentá de nuevo."
        private const val INVALID_QR =
            "El código escaneado no corresponde a un paquete válido."
        private const val GENERIC = "Ocurrió un error inesperado. Intentá de nuevo."
    }
}
