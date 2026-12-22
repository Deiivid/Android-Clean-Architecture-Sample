package es.davidnavarro.androidcleanarchitecture

import android.app.Application
import es.davidnavarro.androidcleanarchitecture.di.initKoin

class CatalogApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        initKoin()
    }
}
