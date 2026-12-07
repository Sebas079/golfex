package com.goflex.deposit.data.api

import com.goflex.deposit.BuildConfig
import com.goflex.deposit.data.SecureStore
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/**
 * Construye Retrofit para la URL configurada. El token se inyecta en cada
 * request y el logger de desarrollo lo redacta (estandares 4.1/4.3).
 */
class ApiClient(private val store: SecureStore) {

    private val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        encodeDefaults = false
    }

    @Volatile
    private var cached: Pair<String, GoflexApi>? = null

    fun api(): GoflexApi {
        val baseUrl = store.apiBaseUrl
        cached?.let { (url, api) -> if (url == baseUrl) return api }
        return synchronized(this) {
            cached?.let { (url, api) -> if (url == baseUrl) return api }
            val built = build(baseUrl)
            cached = baseUrl to built
            built
        }
    }

    fun parseProblem(raw: String?): Problem? {
        if (raw.isNullOrBlank()) return null
        return runCatching { json.decodeFromString<Problem>(raw) }.getOrNull()
    }

    private fun build(baseUrl: String): GoflexApi {
        val client = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .writeTimeout(20, TimeUnit.SECONDS)
            .apply {
                if (BuildConfig.DEBUG) {
                    addInterceptor(
                        HttpLoggingInterceptor().apply {
                            level = HttpLoggingInterceptor.Level.BASIC
                            redactHeader("Authorization")
                        },
                    )
                }
                addInterceptor { chain ->
                    val builder = chain.request().newBuilder()
                        .header("Accept", "application/json")
                    store.token?.let { builder.header("Authorization", "Bearer $it") }
                    chain.proceed(builder.build())
                }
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
