package es.davidnavarro.androidcleanarchitecture.data.favorite

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest

class InMemoryFavoriteCharactersRepositoryTest {
    @Test
    fun `starts with no favourites`() = runTest {
        assertEquals(emptySet(), InMemoryFavoriteCharactersRepository().favoriteIds.first())
    }

    @Test
    fun `toggle adds a character and toggling again removes it`() = runTest {
        val repository = InMemoryFavoriteCharactersRepository()

        repository.toggle(1)
        repository.toggle(2)
        assertEquals(setOf(1, 2), repository.favoriteIds.first())

        repository.toggle(1)
        assertEquals(setOf(2), repository.favoriteIds.first())
    }
}
