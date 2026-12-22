package es.davidnavarro.androidcleanarchitecture.data.episode

import es.davidnavarro.androidcleanarchitecture.data.mapper.toDomainPage
import es.davidnavarro.androidcleanarchitecture.data.network.RickAndMortyApi
import es.davidnavarro.androidcleanarchitecture.data.repository.executeCatalogRequest
import es.davidnavarro.androidcleanarchitecture.domain.episode.EpisodeRepository
import es.davidnavarro.androidcleanarchitecture.domain.model.Episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

internal class NetworkEpisodeRepository(private val api: RickAndMortyApi) : EpisodeRepository {
    override suspend fun getEpisodes(page: Int): CatalogResult<Page<Episode>, CatalogError> = executeCatalogRequest {
        api.getEpisodes(page).toDomainPage(page) { it.toDomain() }
    }
}
