package es.davidnavarro.androidcleanarchitecture.data.di

import es.davidnavarro.androidcleanarchitecture.data.character.NetworkCharacterRepository
import es.davidnavarro.androidcleanarchitecture.data.config.ApiCredentials
import es.davidnavarro.androidcleanarchitecture.data.config.NetworkConfiguration
import es.davidnavarro.androidcleanarchitecture.data.episode.NetworkEpisodeRepository
import es.davidnavarro.androidcleanarchitecture.data.favorite.InMemoryFavoriteCharactersRepository
import es.davidnavarro.androidcleanarchitecture.data.location.NetworkLocationRepository
import es.davidnavarro.androidcleanarchitecture.data.network.KtorRickAndMortyApi
import es.davidnavarro.androidcleanarchitecture.data.network.RickAndMortyApi
import es.davidnavarro.androidcleanarchitecture.data.network.createCatalogHttpClient
import es.davidnavarro.androidcleanarchitecture.domain.character.CharacterRepository
import es.davidnavarro.androidcleanarchitecture.domain.episode.EpisodeRepository
import es.davidnavarro.androidcleanarchitecture.domain.favorite.FavoriteCharactersRepository
import es.davidnavarro.androidcleanarchitecture.domain.location.LocationRepository
import io.ktor.client.HttpClient
import org.koin.core.module.Module
import org.koin.core.module.dsl.bind
import org.koin.core.module.dsl.onClose
import org.koin.core.module.dsl.singleOf
import org.koin.core.module.dsl.withOptions
import org.koin.dsl.module

/**
 * The only public entry point of `data`. Implementations are declared by constructor and bound to their
 * domain contract, so `verify()` can see every dependency.
 */
fun dataModule(configuration: NetworkConfiguration, credentials: ApiCredentials): Module = module {
    single<HttpClient> { createCatalogHttpClient(credentials) } withOptions { onClose { it?.close() } }
    single<RickAndMortyApi> { KtorRickAndMortyApi(client = get(), baseUrl = configuration.baseUrl) }
    singleOf(::NetworkCharacterRepository) { bind<CharacterRepository>() }
    singleOf(::NetworkLocationRepository) { bind<LocationRepository>() }
    singleOf(::NetworkEpisodeRepository) { bind<EpisodeRepository>() }
    singleOf(::InMemoryFavoriteCharactersRepository) { bind<FavoriteCharactersRepository>() }
}
