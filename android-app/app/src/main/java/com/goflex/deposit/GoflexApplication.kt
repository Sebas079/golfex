package com.goflex.deposit

import android.app.Application
import com.goflex.deposit.di.ServiceLocator

class GoflexApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        ServiceLocator.init(this)
    }
}
