package es.davidnavarro.androidcleanarchitecture.data.character

import es.davidnavarro.androidcleanarchitecture.data.mapper.toDomainPage
import es.davidnavarro.androidcleanarchitecture.data.network.RickAndMortyApi
import es.davidnavarro.androidcleanarchitecture.data.repository.executeCatalogRequest
import es.davidnavarro.androidcleanarchitecture.domain.character.CharacterRepository
import es.davidnavarro.androidcleanarchitecture.domain.model.Character
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

internal class NetworkCharacterRepository(private val api: RickAndMortyApi) : CharacterRepository {
    override suspend fun getCharacters(page: Int): CatalogResult<Page<Character>, CatalogError> =
        executeCatalogRequest {
            api.getCharacters(page).toDomainPage(page) { it.toDomain() }
        }
}
