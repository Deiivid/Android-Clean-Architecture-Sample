package es.davidnavarro.androidcleanarchitecture.domain.character

import es.davidnavarro.androidcleanarchitecture.domain.model.Character
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

interface CharacterRepository {
    suspend fun getCharacters(page: Int): CatalogResult<Page<Character>, CatalogError>
}
