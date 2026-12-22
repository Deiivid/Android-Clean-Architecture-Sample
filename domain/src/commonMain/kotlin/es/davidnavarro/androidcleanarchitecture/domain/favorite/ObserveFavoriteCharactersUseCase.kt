package es.davidnavarro.androidcleanarchitecture.domain.favorite

import kotlinx.coroutines.flow.Flow

class ObserveFavoriteCharactersUseCase(private val repository: FavoriteCharactersRepository) {
    operator fun invoke(): Flow<Set<Int>> = repository.favoriteIds
}
