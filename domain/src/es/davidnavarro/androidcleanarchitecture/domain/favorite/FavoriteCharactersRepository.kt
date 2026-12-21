package es.davidnavarro.androidcleanarchitecture.domain.favorite

import kotlinx.coroutines.flow.Flow

/** Ids of the characters the user marked as favourites. */
interface FavoriteCharactersRepository {
    val favoriteIds: Flow<Set<Int>>

    /** Adds the character to the favourites, or removes it if it was already there. */
    suspend fun toggle(characterId: Int)
}
