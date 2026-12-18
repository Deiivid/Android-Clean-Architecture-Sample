# Presentation module instructions

Everything the user sees, shared by Android and iOS: screens, ViewModels, UI state, navigation, theme, design tokens and Compose resources.

- One package per screen family (`characters`, `locations`, `episodes`) plus `designsystem`, `theme` and the root `CatalogApp`.
- A route gets its ViewModel with `koinViewModel()`, collects lifecycle-aware state and delegates rendering to a stateless screen.
- ViewModels receive use cases through their constructor and expose an immutable `StateFlow` with loading, content, empty and error states.
- Keep pagination idempotent: prevent concurrent loads, append successful pages and preserve existing content on load-more failure.
- Keep composables small, resource-backed, previewable and free of networking or business logic. Use stable lazy-list keys.
- Production UI lives in `src/` and strings and images in `composeResources/`. Test ViewModels in `test/` (shared helpers in the `testing` package). There are no emulator UI tests: the Kotlin Toolchain cannot run them yet.
- New use cases and ViewModels are declared in `di/PresentationModule.kt`.

Depends only on `domain`. Never import `data`, Ktor or the platform hosts.
