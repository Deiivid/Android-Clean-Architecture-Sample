@file:Suppress("LongMethod")

package es.davidnavarro.androidcleanarchitecture.presentation.characters

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.People
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import es.davidnavarro.androidcleanarchitecture.domain.model.Character
import es.davidnavarro.androidcleanarchitecture.presentation.designsystem.CatalogDimens
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.Res
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_empty
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_loaded
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_loading
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_retry
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_subtitle
import es.davidnavarro.androidcleanarchitecture.presentation.generated.resources.characters_title
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.filter
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource

@Composable
fun CharactersRoute(
    viewModel: CharactersViewModel,
    onCharacterClick: (Character) -> Unit,
    favoriteIds: Set<Int> = emptySet(),
    scrollToTopRequest: Int = 0
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    CharactersScreen(
        uiState = uiState,
        favoriteIds = favoriteIds,
        actions = CharactersActions(
            onRetry = viewModel::retry,
            onLoadMore = viewModel::loadNextPage,
            onCharacterClick = onCharacterClick
        ),
        scrollToTopRequest = scrollToTopRequest
    )
}

/** What the characters list can ask its host to do. */
@Immutable
data class CharactersActions(
    val onRetry: () -> Unit = {},
    val onLoadMore: () -> Unit = {},
    val onCharacterClick: (Character) -> Unit = {}
)

@Composable
fun CharactersScreen(
    uiState: CharactersUiState,
    actions: CharactersActions,
    favoriteIds: Set<Int> = emptySet(),
    scrollToTopRequest: Int = 0
) {
    Box(Modifier.fillMaxSize()) {
        CharacterSpaceBackdrop()
        Scaffold(containerColor = Color.Transparent) { padding ->
            when (uiState) {
                CharactersUiState.Loading -> LoadingContent(
                    padding = padding,
                    label = stringResource(Res.string.characters_loading)
                )
                CharactersUiState.Empty -> MessageContent(
                    padding = padding,
                    message = stringResource(Res.string.characters_empty)
                )
                is CharactersUiState.Error -> ErrorContent(
                    padding = padding,
                    message = characterErrorMessage(uiState.error),
                    retryLabel = stringResource(Res.string.characters_retry),
                    onRetry = actions.onRetry
                )
                is CharactersUiState.Content -> CharacterList(
                    state = uiState,
                    favoriteIds = favoriteIds,
                    contentPadding = padding,
                    actions = actions,
                    scrollToTopRequest = scrollToTopRequest
                )
            }
        }
    }
}

@Composable
private fun CharacterList(
    state: CharactersUiState.Content,
    favoriteIds: Set<Int>,
    contentPadding: PaddingValues,
    actions: CharactersActions,
    scrollToTopRequest: Int
) {
    val listState = rememberLazyListState()
    LaunchedEffect(scrollToTopRequest) {
        if (scrollToTopRequest > 0) listState.animateScrollToItem(0)
    }
    LaunchedEffect(listState, state.canLoadMore, state.isLoadingMore, state.loadMoreFailed) {
        snapshotFlow {
            val lastVisible = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            listState.layoutInfo.totalItemsCount > 0 &&
                lastVisible >= listState.layoutInfo.totalItemsCount - 4
        }
            .distinctUntilChanged()
            .filter { it && state.canLoadMore && !state.isLoadingMore && !state.loadMoreFailed }
            .collect { actions.onLoadMore() }
    }
    LazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(
            start = CatalogDimens.dp16,
            top = contentPadding.calculateTopPadding() + CatalogDimens.dp14,
            end = CatalogDimens.dp16,
            bottom = CatalogDimens.dp24
        ),
        verticalArrangement = Arrangement.spacedBy(CatalogDimens.dp8)
    ) {
        item(key = "header") {
            CatalogHeader(
                title = stringResource(Res.string.characters_title),
                subtitle = stringResource(Res.string.characters_subtitle),
                count = pluralStringResource(
                    Res.plurals.characters_loaded,
                    state.characters.size,
                    state.characters.size,
                    state.totalCharacters
                )
            )
        }
        items(items = state.characters, key = Character::id) { character ->
            CharacterCard(
                character = character,
                isFavorite = character.id in favoriteIds,
                onClick = { actions.onCharacterClick(character) }
            )
        }
        if (state.isLoadingMore || state.loadMoreFailed) {
            item(key = "pagination") {
                PaginationContent(state = state, onLoadMore = actions.onLoadMore)
            }
        }
    }
}

@Composable
private fun CatalogHeader(title: String, subtitle: String, count: String) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(CatalogDimens.dp156)
    ) {
        CharacterNetworkScanner(
            size = CatalogDimens.dp190,
            modifier = Modifier.align(Alignment.CenterEnd)
        )
        Box(
            Modifier
                .fillMaxSize()
                .background(
                    Brush.horizontalGradient(
                        listOf(
                            CharacterBackground,
                            CharacterBackground.copy(alpha = .92f),
                            Color.Transparent
                        )
                    )
                )
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(vertical = CatalogDimens.dp8),
            verticalArrangement = Arrangement.SpaceBetween
        ) {
            Column(modifier = Modifier.fillMaxWidth(.72f)) {
                Text(
                    text = title,
                    modifier = Modifier.semantics { heading() },
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Black,
                    color = CharacterText
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodyMedium,
                    color = CharacterTextMuted
                )
            }
            Surface(
                shape = CircleShape,
                color = CharacterGreen.copy(alpha = .12f),
                border = BorderStroke(CatalogDimens.dp1, CharacterGreen.copy(alpha = .5f))
            ) {
                Row(
                    modifier = Modifier.padding(
                        horizontal = CatalogDimens.dp14,
                        vertical = CatalogDimens.dp8
                    ),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Outlined.People,
                        contentDescription = null,
                        modifier = Modifier.size(CatalogDimens.dp22),
                        tint = CharacterGreen
                    )
                    Spacer(Modifier.width(CatalogDimens.dp8))
                    Text(
                        text = count,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = CharacterGreen
                    )
                }
            }
        }
    }
}
