package es.davidnavarro.androidcleanarchitecture.data.location
import es.davidnavarro.androidcleanarchitecture.domain.model.Location

internal fun LocationDto.toDomain() = Location(
    id = id,
    name = name,
    type = type,
    dimension = dimension,
    residentCount = residents.size
)
