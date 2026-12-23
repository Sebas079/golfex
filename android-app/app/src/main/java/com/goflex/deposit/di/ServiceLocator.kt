package com.goflex.deposit.di

import android.content.Context
import com.goflex.deposit.data.ReceptionRepository
import com.goflex.deposit.data.SecureStore
import com.goflex.deposit.data.api.ApiClient

/**
 * Inyeccion manual: la app es chica y no justifica Hilt todavia. Un unico
 * grafo inmutable evita dependencias ocultas y acelera los builds.
 */
object ServiceLocator {

    lateinit var secureStore: SecureStore
        private set

    lateinit var receptionRepository: ReceptionRepository
        private set

    fun init(context: Context) {
        val appContext = context.applicationContext
        secureStore = SecureStore(appContext)
        val apiClient = ApiClient(secureStore)
        receptionRepository = ReceptionRepository(apiClient)
    }
}
