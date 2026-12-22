package es.davidnavarro.androidcleanarchitecture.domain.location
import es.davidnavarro.androidcleanarchitecture.domain.model.Location
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.test.runTest

class GetLocationsUseCaseTest {
    @Test
    fun `delegates location loading to repository`() = runTest {
        val expectedPage = Page(listOf(location()), number = 2, totalPages = 7, totalItems = 126)
        val repository = FakeLocationRepository(CatalogResult.Success(expectedPage))

        val result = GetLocationsUseCase(repository)(page = 2)

        assertEquals(CatalogResult.Success(expectedPage), result)
        assertEquals(2, repository.requestedPage)
    }

    @Test
    fun `returns repository error unchanged`() = runTest {
        val expected = CatalogError.Connectivity
        val result = GetLocationsUseCase(FakeLocationRepository(CatalogResult.Failure(expected)))(page = 1)

        assertEquals(CatalogResult.Failure(expected), result)
    }

    private class FakeLocationRepository(private val result: CatalogResult<Page<Location>, CatalogError>) :
        LocationRepository {
        var requestedPage: Int? = null

        override suspend fun getLocations(page: Int): CatalogResult<Page<Location>, CatalogError> {
            requestedPage = page
            return result
        }
    }

    private fun location() = Location(
        id = 1,
        name = "Earth (C-137)",
        type = "Planet",
        dimension = "Dimension C-137",
        residentCount = 27
    )
}
