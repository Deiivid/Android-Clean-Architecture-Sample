package es.davidnavarro.androidcleanarchitecture.domain.episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.test.runTest

class GetEpisodesUseCaseTest {
    @Test
    fun `delegates episode loading to repository`() = runTest {
        val expectedPage = Page(listOf(episode()), number = 3, totalPages = 4, totalItems = 72)
        val repository = FakeEpisodeRepository(CatalogResult.Success(expectedPage))

        val result = GetEpisodesUseCase(repository)(page = 3)

        assertEquals(CatalogResult.Success(expectedPage), result)
        assertEquals(3, repository.requestedPage)
    }

    @Test
    fun `returns repository error unchanged`() = runTest {
        val expected = CatalogError.Connectivity
        val result = GetEpisodesUseCase(FakeEpisodeRepository(CatalogResult.Failure(expected)))(page = 1)

        assertEquals(CatalogResult.Failure(expected), result)
    }

    private class FakeEpisodeRepository(private val result: CatalogResult<Page<Episode>, CatalogError>) :
        EpisodeRepository {
        var requestedPage: Int? = null

        override suspend fun getEpisodes(page: Int): CatalogResult<Page<Episode>, CatalogError> {
            requestedPage = page
            return result
        }
    }

    private fun episode() = Episode(
        id = 1,
        name = "Pilot",
        airDate = "December 2, 2013",
        code = "S01E01",
        characterCount = 19
    )
}
