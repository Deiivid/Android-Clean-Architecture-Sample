package es.davidnavarro.androidcleanarchitecture.presentation.characters

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ObserveFavoriteCharactersUseCase
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ToggleFavoriteCharacterUseCase
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** Favourite character ids for the list and the detail screen; both read the same repository. */
class CharacterFavoritesViewModel(
    observeFavorites: ObserveFavoriteCharactersUseCase,
    private val toggleFavorite: ToggleFavoriteCharacterUseCase
) : ViewModel() {
    val favoriteIds: StateFlow<Set<Int>> = observeFavorites()
        .stateIn(viewModelScope, SharingStarted.Eagerly, emptySet())

    fun toggle(characterId: Int) {
        viewModelScope.launch { toggleFavorite(characterId) }
    }
}
