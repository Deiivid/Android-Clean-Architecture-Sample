package es.davidnavarro.androidcleanarchitecture.domain.episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

class GetEpisodesUseCase(private val repository: EpisodeRepository) {
    suspend operator fun invoke(page: Int = 1): CatalogResult<Page<Episode>, CatalogError> =
        repository.getEpisodes(page)
}
