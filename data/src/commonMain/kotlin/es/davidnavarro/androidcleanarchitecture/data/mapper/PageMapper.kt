package es.davidnavarro.androidcleanarchitecture.data.mapper

import es.davidnavarro.androidcleanarchitecture.data.network.model.PagedResponseDto
import es.davidnavarro.androidcleanarchitecture.domain.model.Page

internal inline fun <T, R> PagedResponseDto<T>.toDomainPage(pageNumber: Int, transform: (T) -> R) = Page(
    items = results.map(transform),
    number = pageNumber,
    totalPages = info.pages,
    totalItems = info.count
)
