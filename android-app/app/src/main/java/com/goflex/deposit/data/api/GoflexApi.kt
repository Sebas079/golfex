package com.goflex.deposit.data.api

import com.goflex.deposit.data.auth.ChangePasswordRequest
import com.goflex.deposit.data.auth.LoginRequest
import com.goflex.deposit.data.auth.RefreshTokenRequest
import com.goflex.deposit.data.auth.TokenPairResponse
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST
import retrofit2.http.PUT

interface GoflexApi {

    /** RF-001/RF-002/RF-005. El token viaja por interceptor (nunca por el body). */
    @POST("api/v1/receptions/scan")
    suspend fun scan(@Body body: ScanRequest): Response<ReceptionResponse>

    /** RF-002/RF-014/RF-065: login Android; el canal lo fija el servidor. */
    @POST("api/v1/auth/android/login")
    suspend fun loginAndroid(@Body body: LoginRequest): Response<TokenPairResponse>

    /** RF-010/RF-012: rotacion de refresh; el presentado queda invalidado. */
    @POST("api/v1/auth/android/refresh")
    suspend fun refreshAndroid(@Body body: RefreshTokenRequest): Response<TokenPairResponse>

    /** RF-008/RF-016: revoca la sesion actual en el servidor. */
    @POST("api/v1/auth/logout")
    suspend fun logout(): Response<Unit>

    /** RF-019/RF-021/RF-051: cambio de contraseña propia. */
    @PUT("api/v1/auth/password")
    suspend fun changePassword(@Body body: ChangePasswordRequest): Response<Unit>
}
