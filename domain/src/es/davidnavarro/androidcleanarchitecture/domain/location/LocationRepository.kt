package es.davidnavarro.androidcleanarchitecture.domain.location

import es.davidnavarro.androidcleanarchitecture.domain.model.Location
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

interface LocationRepository {
    suspend fun getLocations(page: Int): CatalogResult<Page<Location>, CatalogError>
}
