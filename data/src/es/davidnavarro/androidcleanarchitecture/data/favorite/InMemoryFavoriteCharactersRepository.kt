package es.davidnavarro.androidcleanarchitecture.data.favorite

import es.davidnavarro.androidcleanarchitecture.domain.favorite.FavoriteCharactersRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/** Favourites for the current session only: nothing is written to disk (AC-030). */
class InMemoryFavoriteCharactersRepository : FavoriteCharactersRepository {
    private val ids = MutableStateFlow(emptySet<Int>())

    override val favoriteIds: StateFlow<Set<Int>> = ids.asStateFlow()

    override suspend fun toggle(characterId: Int) {
        ids.update { current -> if (characterId in current) current - characterId else current + characterId }
    }
}
