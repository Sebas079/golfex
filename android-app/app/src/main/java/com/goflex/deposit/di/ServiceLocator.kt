package com.goflex.deposit.di

import android.content.Context
import com.goflex.deposit.BuildConfig
import com.goflex.deposit.data.ReceptionRepository
import com.goflex.deposit.data.SecureStore
import com.goflex.deposit.data.api.ApiClient
import com.goflex.deposit.data.auth.AuthRepository
import com.goflex.deposit.data.auth.SessionRestore
import com.goflex.deposit.data.auth.SessionStateHolder
import java.time.Instant

/**
 * Inyeccion manual: la app es chica y no justifica Hilt todavia. Un unico
 * grafo inmutable evita dependencias ocultas y acelera los builds.
 */
object ServiceLocator {

    lateinit var secureStore: SecureStore
        private set

    lateinit var sessionState: SessionStateHolder
        private set

    lateinit var apiClient: ApiClient
        private set

    lateinit var authRepository: AuthRepository
        private set

    lateinit var receptionRepository: ReceptionRepository
        private set

    val allowDevToken: Boolean
        get() = BuildConfig.DEBUG

    fun init(context: Context) {
        val appContext = context.applicationContext
        val store = SecureStore(appContext)
        secureStore = store
        val allowDev = allowDevToken
        val clock: () -> Long = { Instant.now().epochSecond }
        val holder = SessionStateHolder(
            SessionRestore.restore(store, clock(), allowDev),
        )
        sessionState = holder
        val client = ApiClient(store = store, holder = holder, clock = clock)
        apiClient = client
        authRepository = AuthRepository(
            store = store,
            apiProvider = { client.api() },
            holder = holder,
            allowDevToken = allowDev,
        )
        receptionRepository = ReceptionRepository(client)
    }
}
