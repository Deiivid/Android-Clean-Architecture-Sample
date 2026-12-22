package es.davidnavarro.androidcleanarchitecture.domain.favorite

class ToggleFavoriteCharacterUseCase(private val repository: FavoriteCharactersRepository) {
    suspend operator fun invoke(characterId: Int) {
        repository.toggle(characterId)
    }
}
