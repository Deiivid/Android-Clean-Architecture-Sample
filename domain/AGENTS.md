# Domain module instructions

The contract of the app: what a character, location or episode is, and what the app can do with them.

- Models (`domain.model`), repository interfaces, use cases and the `CatalogResult`/`CatalogError` types.
- Pure Kotlin in `src/`: no platform, network, UI or dependency-injection types. Koin creates use cases from `presentation`.
- One use case per action, even when it only delegates to the repository.
- Depends on nothing. Test with fakes in `test/`, on Android and the iOS simulator.
