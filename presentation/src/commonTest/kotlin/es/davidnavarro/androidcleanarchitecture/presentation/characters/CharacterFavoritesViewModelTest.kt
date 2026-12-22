package es.davidnavarro.androidcleanarchitecture.presentation.characters

import es.davidnavarro.androidcleanarchitecture.domain.favorite.FavoriteCharactersRepository
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ObserveFavoriteCharactersUseCase
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ToggleFavoriteCharacterUseCase
import es.davidnavarro.androidcleanarchitecture.presentation.testing.runViewModelTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.test.runCurrent

@OptIn(ExperimentalCoroutinesApi::class)
class CharacterFavoritesViewModelTest {
    @Test
    fun `starts empty`() = runViewModelTest {
        val viewModel = viewModel(FakeRepository())

        runCurrent()

        assertEquals(emptySet(), viewModel.favoriteIds.value)
    }

    @Test
    fun `toggle marks a character and toggling again unmarks it`() = runViewModelTest {
        val viewModel = viewModel(FakeRepository())

        viewModel.toggle(1)
        runCurrent()
        assertEquals(setOf(1), viewModel.favoriteIds.value)

        viewModel.toggle(1)
        runCurrent()
        assertEquals(emptySet(), viewModel.favoriteIds.value)
    }

    @Test
    fun `two screens share the same favourites`() = runViewModelTest {
        val repository = FakeRepository()
        val detail = viewModel(repository)
        val list = viewModel(repository)

        detail.toggle(3)
        runCurrent()

        assertEquals(setOf(3), list.favoriteIds.value)
    }

    private fun viewModel(repository: FavoriteCharactersRepository) = CharacterFavoritesViewModel(
        observeFavorites = ObserveFavoriteCharactersUseCase(repository),
        toggleFavorite = ToggleFavoriteCharacterUseCase(repository)
    )

    private class FakeRepository : FavoriteCharactersRepository {
        private val ids = MutableStateFlow(emptySet<Int>())
        override val favoriteIds: StateFlow<Set<Int>> = ids

        override suspend fun toggle(characterId: Int) {
            ids.update { if (characterId in it) it - characterId else it + characterId }
        }
    }
}
