package es.davidnavarro.androidcleanarchitecture.presentation.characters

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import es.davidnavarro.androidcleanarchitecture.domain.character.GetCharactersUseCase
import es.davidnavarro.androidcleanarchitecture.domain.result.CatalogResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class CharactersViewModel(private val getCharacters: GetCharactersUseCase) : ViewModel() {
    private val _uiState = MutableStateFlow<CharactersUiState>(CharactersUiState.Loading)
    val uiState: StateFlow<CharactersUiState> = _uiState.asStateFlow()

    init {
        loadCharacters()
    }

    /** Retries page one after an initial error. Taps while it is loading are ignored. */
    fun retry() {
        if (_uiState.value is CharactersUiState.Error) loadCharacters()
    }

    fun loadNextPage() {
        val current = _uiState.value as? CharactersUiState.Content ?: return
        if (current.isLoadingMore || !current.canLoadMore) return

        _uiState.value = current.copy(isLoadingMore = true, loadMoreFailed = false)
        viewModelScope.launch {
            _uiState.value = when (val result = getCharacters(current.page + 1)) {
                is CatalogResult.Success -> {
                    val nextPage = result.value
                    current.copy(
                        // The backend can shift between pages: never show an item twice.
                        characters = (current.characters + nextPage.items).distinctBy { it.id },
                        page = nextPage.number,
                        totalPages = nextPage.totalPages,
                        totalCharacters = nextPage.totalItems,
                        isLoadingMore = false,
                        loadMoreFailed = false
                    )
                }
                is CatalogResult.Failure -> current.copy(
                    isLoadingMore = false,
                    loadMoreFailed = true
                )
            }
        }
    }

    private fun loadCharacters() {
        _uiState.value = CharactersUiState.Loading
        viewModelScope.launch {
            _uiState.value = when (val result = getCharacters(page = 1)) {
                is CatalogResult.Success -> {
                    val page = result.value
                    if (page.items.isEmpty()) {
                        CharactersUiState.Empty
                    } else {
                        CharactersUiState.Content(
                            characters = page.items,
                            page = page.number,
                            totalPages = page.totalPages,
                            totalCharacters = page.totalItems
                        )
                    }
                }
                is CatalogResult.Failure -> CharactersUiState.Error(result.error)
            }
        }
    }
}
