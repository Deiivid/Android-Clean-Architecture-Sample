package es.davidnavarro.androidcleanarchitecture.di

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import es.davidnavarro.androidcleanarchitecture.domain.character.CharacterRepository
import es.davidnavarro.androidcleanarchitecture.domain.favorite.FavoriteCharactersRepository
import es.davidnavarro.androidcleanarchitecture.presentation.characters.CharacterFavoritesViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.characters.CharactersViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.episodes.EpisodesViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.locations.LocationsViewModel
import io.ktor.client.HttpClientConfig
import io.ktor.client.engine.HttpClientEngine
import kotlin.test.AfterTest
import kotlin.test.BeforeTest
import kotlin.test.Test
import kotlin.test.assertSame
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.koin.core.annotation.KoinExperimentalAPI
import org.koin.dsl.koinApplication
import org.koin.dsl.module
import org.koin.test.verify.verify

/** The composition root is checked twice: every constructor dependency exists, and every ViewModel really builds. */
@OptIn(ExperimentalCoroutinesApi::class)
class KoinGraphTest {
    @BeforeTest
    fun setUp() = Dispatchers.setMain(StandardTestDispatcher())

    @AfterTest
    fun tearDown() = Dispatchers.resetMain()

    /** Only types created by a library go in extraTypes, never our own classes. */
    @OptIn(KoinExperimentalAPI::class)
    @Test
    fun `no constructor dependency is missing`() {
        module { includes(appModules) }.verify(extraTypes = listOf(HttpClientEngine::class, HttpClientConfig::class))
    }

    @Test
    fun `every screen ViewModel can be created`() {
        val app = koinApplication { modules(appModules) }
        try {
            // Cancelled before the first request: this checks the graph, not the network.
            listOf<ViewModel>(
                app.koin.get<CharactersViewModel>(),
                app.koin.get<LocationsViewModel>(),
                app.koin.get<EpisodesViewModel>(),
                app.koin.get<CharacterFavoritesViewModel>()
            ).forEach { it.viewModelScope.cancel() }
            assertSame(app.koin.get<CharacterRepository>(), app.koin.get<CharacterRepository>())
            // AC-030: every screen reads the same favourites.
            assertSame(app.koin.get<FavoriteCharactersRepository>(), app.koin.get<FavoriteCharactersRepository>())
        } finally {
            app.close()
        }
    }
}
