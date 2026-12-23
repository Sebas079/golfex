package com.goflex.deposit.data.api

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST

interface GoflexApi {

    /** RF-001/RF-002/RF-005. El token viaja por interceptor (nunca por el body). */
    @POST("api/v1/receptions/scan")
    suspend fun scan(@Body body: ScanRequest): Response<ReceptionResponse>
}
