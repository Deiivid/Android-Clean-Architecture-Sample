package es.davidnavarro.androidcleanarchitecture

import androidx.compose.runtime.Composable
import es.davidnavarro.androidcleanarchitecture.presentation.CatalogApp

/** Entry point for both platform hosts. Koin must be started first with [di.initKoin]. */
@Composable
fun RickAndMortyApp() {
    CatalogApp()
}
