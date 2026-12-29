# Data module instructions

Fetches the data and implements the domain contracts.

- DTOs, mappers, the Ktor client and repository implementations, all `internal`. Only `dataModule(...)` and the configuration types are public.
- Translate failures into `CatalogError` at this boundary and rethrow coroutine cancellation. DTOs never leave this module.
- Credentials are optional at the HTTP boundary and every credential header is redacted in logs.
- Koin: declare implementations with `singleOf(::Implementation) { bind<Contract>() }` so `verify()` can read their constructors. One `HttpClient` per app, closed with the Koin scope.
- Depends only on `domain`. Test with Ktor `MockEngine` in `commonTest`.
