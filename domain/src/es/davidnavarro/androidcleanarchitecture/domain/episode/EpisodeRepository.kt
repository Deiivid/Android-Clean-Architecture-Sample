package es.davidnavarro.androidcleanarchitecture.domain.episode

import es.davidnavarro.androidcleanarchitecture.domain.model.Episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

interface EpisodeRepository {
    suspend fun getEpisodes(page: Int): CatalogResult<Page<Episode>, CatalogError>
}
