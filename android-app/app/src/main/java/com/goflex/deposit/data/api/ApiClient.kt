package com.goflex.deposit.data.api

import com.goflex.deposit.BuildConfig
import com.goflex.deposit.data.auth.RefreshAttempt
import com.goflex.deposit.data.auth.RefreshOutcome
import com.goflex.deposit.data.auth.RefreshTokenRequest
import com.goflex.deposit.data.auth.SessionStateHolder
import com.goflex.deposit.data.auth.SessionStore
import com.goflex.deposit.data.auth.StoredAuth
import com.goflex.deposit.data.auth.TokenRefreshCoordinator
import com.goflex.deposit.data.auth.toAuthSession
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.IOException
import java.time.Instant
import java.util.concurrent.TimeUnit

/**
 * Construye Retrofit para la URL configurada. El access token se inyecta en
 * el header `Authorization` (nunca en la URL) y un 401 renueva la sesion una
 * sola vez con el refresh token rotado (RF-010..RF-016). El logger de debug
 * es BASIC y redacta `Authorization`: nunca registra bodies ni credenciales
 * (RF-060/RF-061, T-024).
 */
class ApiClient(
    private val store: SessionStore,
    private val holder: SessionStateHolder,
    private val clock: () -> Long = { Instant.now().epochSecond },
) {

    private val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        encodeDefaults = false
    }

    private val coordinator = TokenRefreshCoordinator(
        store = store,
        holder = holder,
        clock = clock,
        refresh = ::refreshRemote,
    )

    @Volatile
    private var cached: Pair<String, GoflexApi>? = null

    @Volatile
    private var cachedRaw: Pair<String, GoflexApi>? = null

    fun api(): GoflexApi {
        val baseUrl = store.apiBaseUrl
        cached?.let { (url, api) -> if (url == baseUrl) return api }
        return synchronized(this) {
            cached?.let { (url, api) -> if (url == baseUrl) return api }
            val built = build(baseUrl, authenticated = true)
            cached = baseUrl to built
            built
        }
    }

    fun parseProblem(raw: String?): Problem? = parseProblemJson(raw)

    private fun rawApi(): GoflexApi {
        val baseUrl = store.apiBaseUrl
        cachedRaw?.let { (url, api) -> if (url == baseUrl) return api }
        return synchronized(this) {
            cachedRaw?.let { (url, api) -> if (url == baseUrl) return api }
            val built = build(baseUrl, authenticated = false)
            cachedRaw = baseUrl to built
            built
        }
    }

    private suspend fun refreshRemote(refreshToken: String): RefreshOutcome {
        return try {
            val response = rawApi().refreshAndroid(RefreshTokenRequest(refreshToken))
            val body = response.body()
            when {
                response.isSuccessful && body != null -> {
                    body.toAuthSession()
                        ?.let { RefreshOutcome.Success(it) }
                        ?: RefreshOutcome.Rejected
                }

                response.code() == 401 || response.code() == 422 -> RefreshOutcome.Rejected

                else -> RefreshOutcome.TransientFailure
            }
        } catch (e: java.util.concurrent.CancellationException) {
            throw e
        } catch (e: Exception) {
            RefreshOutcome.TransientFailure
        }
    }

    private fun build(baseUrl: String, authenticated: Boolean): GoflexApi {
        val client = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .writeTimeout(20, TimeUnit.SECONDS)
            .apply {
                if (BuildConfig.DEBUG) {
                    // BASIC no imprime headers ni bodies; se redacta igual el
                    // header Authorization por defensa en profundidad.
                    addInterceptor(
                        HttpLoggingInterceptor().apply {
                            level = HttpLoggingInterceptor.Level.BASIC
                            redactHeader("Authorization")
                        },
                    )
                }
                if (authenticated) addInterceptor(AuthInterceptor(store, coordinator))
            }
            .build()

        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(GoflexApi::class.java)
    }
}

/**
 * Adjunta el Bearer y, ante un 401 fuera de los endpoints de login/refresh,
 * intenta renovar una unica vez. Un error de red al renovar se propaga como
 * IOException para que el llamador muestre un error reintentable sin cerrar
 * la sesion; un rechazo del refresh ya limpia la sesion en el coordinador.
 */
internal class AuthInterceptor(
    private val store: SessionStore,
    private val coordinator: TokenRefreshCoordinator,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val path = original.url.encodedPath
        val skipAuth = path.endsWith("/auth/android/login") ||
            path.endsWith("/auth/android/refresh")
        val token = if (skipAuth) null else currentAccessToken()

        val builder = original.newBuilder().header("Accept", "application/json")
        if (token != null) {
            builder.header("Authorization", "Bearer $token")
        } else {
            builder.removeHeader("Authorization")
        }
        val response = chain.proceed(builder.build())
        if (response.code != 401 || token == null || skipAuth) return response

        return when (val attempt = runBlocking { coordinator.refreshIfNeeded(token) }) {
            is RefreshAttempt.Refreshed -> {
                response.close()
                chain.proceed(
                    original.newBuilder()
                        .header("Accept", "application/json")
                        .header("Authorization", "Bearer ${attempt.accessToken}")
                        .build(),
                )
            }

            RefreshAttempt.NetworkFailure -> {
                response.close()
                throw IOException("No se pudo renovar la sesión.")
            }

            RefreshAttempt.SessionInvalid, RefreshAttempt.NotRefreshable -> response
        }
    }

    private fun currentAccessToken(): String? =
        when (val auth = store.loadAuth()) {
            is StoredAuth.Session -> auth.session.accessToken
            is StoredAuth.DevToken -> auth.token
            null -> null
        }
}
