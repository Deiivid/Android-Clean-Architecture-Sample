package es.davidnavarro.androidcleanarchitecture.domain.character
import es.davidnavarro.androidcleanarchitecture.domain.model.Character
import es.davidnavarro.androidcleanarchitecture.domain.model.Page
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogError
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult

class GetCharactersUseCase(private val repository: CharacterRepository) {
    suspend operator fun invoke(page: Int = 1): CatalogResult<Page<Character>, CatalogError> =
        repository.getCharacters(page)
}
