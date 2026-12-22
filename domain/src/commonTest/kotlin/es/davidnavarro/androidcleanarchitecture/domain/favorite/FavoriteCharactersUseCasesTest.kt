package es.davidnavarro.androidcleanarchitecture.domain.favorite

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest

class FavoriteCharactersUseCasesTest {
    @Test
    fun `observe returns the repository flow unchanged`() {
        val repository = FakeFavoriteCharactersRepository()

        assertSame(repository.favoriteIds, ObserveFavoriteCharactersUseCase(repository)())
    }

    @Test
    fun `toggle delegates the character id to the repository`() = runTest {
        val repository = FakeFavoriteCharactersRepository()

        ToggleFavoriteCharacterUseCase(repository)(characterId = 7)

        assertEquals(listOf(7), repository.toggled)
    }

    private class FakeFavoriteCharactersRepository : FavoriteCharactersRepository {
        val toggled = mutableListOf<Int>()
        override val favoriteIds: Flow<Set<Int>> = MutableStateFlow(emptySet())

        override suspend fun toggle(characterId: Int) {
            toggled += characterId
        }
    }
}
