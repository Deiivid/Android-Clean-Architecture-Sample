package es.davidnavarro.androidcleanarchitecture.presentation.di

import es.davidnavarro.androidcleanarchitecture.domain.character.GetCharactersUseCase
import es.davidnavarro.androidcleanarchitecture.domain.episode.GetEpisodesUseCase
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ObserveFavoriteCharactersUseCase
import es.davidnavarro.androidcleanarchitecture.domain.favorite.ToggleFavoriteCharacterUseCase
import es.davidnavarro.androidcleanarchitecture.domain.location.GetLocationsUseCase
import es.davidnavarro.androidcleanarchitecture.presentation.characters.CharacterFavoritesViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.characters.CharactersViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.episodes.EpisodesViewModel
import es.davidnavarro.androidcleanarchitecture.presentation.locations.LocationsViewModel
import org.koin.core.module.Module
import org.koin.core.module.dsl.factoryOf
import org.koin.core.module.dsl.viewModelOf
import org.koin.dsl.module

/** Use cases are created here so `domain` stays free of Koin. */
val presentationModule: Module = module {
    factoryOf(::GetCharactersUseCase)
    factoryOf(::GetLocationsUseCase)
    factoryOf(::GetEpisodesUseCase)
    factoryOf(::ObserveFavoriteCharactersUseCase)
    factoryOf(::ToggleFavoriteCharacterUseCase)
    viewModelOf(::CharactersViewModel)
    viewModelOf(::LocationsViewModel)
    viewModelOf(::EpisodesViewModel)
    viewModelOf(::CharacterFavoritesViewModel)
}
