package es.davidnavarro.androidcleanarchitecture.di

import es.davidnavarro.androidcleanarchitecture.config.GeneratedCatalogConfiguration
import es.davidnavarro.androidcleanarchitecture.data.config.ApiCredentials
import es.davidnavarro.androidcleanarchitecture.data.config.NetworkConfiguration
import es.davidnavarro.androidcleanarchitecture.data.di.dataModule
import es.davidnavarro.androidcleanarchitecture.presentation.di.presentationModule
import org.koin.core.context.startKoin
import org.koin.core.module.Module
import org.koin.mp.KoinPlatformTools

/** Composition root: the only place that knows both `data` and `presentation`. */
internal val appModules: List<Module> = listOf(
    dataModule(
        configuration = NetworkConfiguration(GeneratedCatalogConfiguration.BASE_URL),
        credentials = ApiCredentials(
            apiKey = GeneratedCatalogConfiguration.API_KEY,
            clientId = GeneratedCatalogConfiguration.CLIENT_ID,
            tenantId = GeneratedCatalogConfiguration.TENANT_ID,
            accessToken = GeneratedCatalogConfiguration.ACCESS_TOKEN
        )
    ),
    presentationModule
)

/** Starts Koin once per process, from Android's Application or from the iOS entry point. */
fun initKoin() {
    if (KoinPlatformTools.defaultContext().getOrNull() == null) {
        startKoin { modules(appModules) }
    }
}
