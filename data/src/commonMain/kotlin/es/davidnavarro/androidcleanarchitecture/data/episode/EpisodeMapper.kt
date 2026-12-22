package es.davidnavarro.androidcleanarchitecture.data.episode
import es.davidnavarro.androidcleanarchitecture.domain.model.Episode

internal fun EpisodeDto.toDomain() = Episode(
    id = id,
    name = name,
    airDate = airDate,
    code = code,
    characterCount = characters.size
)
