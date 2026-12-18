package es.davidnavarro.androidcleanarchitecture.data.location

import es.davidnavarro.androidcleanarchitecture.data.mapper.toDomainPage
import es.davidnavarro.androidcleanarchitecture.data.network.RickAndMortyApi
import es.davidnavarro.androidcleanarchitecture.data.repository.executeCatalogRequest
import es.davidnavarro.androidcleanarchitecture.domain.location.LocationRepository
import es.davidnavarro.androidcleanarchitecture.domain.model.Location
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

internal class NetworkLocationRepository(private val api: RickAndMortyApi) : LocationRepository {
    override suspend fun getLocations(page: Int): CatalogResult<Page<Location>, CatalogError> = executeCatalogRequest {
        api.getLocations(page).toDomainPage(page) { it.toDomain() }
    }
}
