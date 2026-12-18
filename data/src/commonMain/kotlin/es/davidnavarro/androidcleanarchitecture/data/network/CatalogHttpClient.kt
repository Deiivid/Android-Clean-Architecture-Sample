package es.davidnavarro.androidcleanarchitecture.data.network

import es.davidnavarro.androidcleanarchitecture.data.config.ApiCredentials
import io.ktor.client.HttpClient
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.defaultRequest
import io.ktor.client.plugins.logging.LogLevel
import io.ktor.client.plugins.logging.Logging
import io.ktor.client.request.header
import io.ktor.serialization.kotlinx.json.json
import kotlinx.serialization.json.Json

/** One client for the whole app: JSON, redacted logging and the optional credential headers. */
internal fun createCatalogHttpClient(credentials: ApiCredentials): HttpClient = createPlatformHttpClient {
    install(ContentNegotiation) {
        json(
            Json {
                ignoreUnknownKeys = true
                isLenient = true
            }
        )
    }
    install(Logging) {
        level = LogLevel.HEADERS
        sanitizeHeader { header -> header in credentialHeaderNames }
    }
    defaultRequest {
        credentials.toRequestHeaders().forEach { (name, value) ->
            header(name, value)
        }
    }
}
