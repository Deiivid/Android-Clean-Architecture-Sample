package es.davidnavarro.androidcleanarchitecture.domain.location
import es.davidnavarro.androidcleanarchitecture.domain.model.Location
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

class GetLocationsUseCase(private val repository: LocationRepository) {
    suspend operator fun invoke(page: Int = 1): CatalogResult<Page<Location>, CatalogError> =
        repository.getLocations(page)
}
