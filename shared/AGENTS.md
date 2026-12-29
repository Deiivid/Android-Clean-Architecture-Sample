# Shared module instructions

The Android/iOS composition root and nothing else.

- `di/AppModules.kt` joins `dataModule` and `presentationModule` and is the only code that knows both `data` and `presentation`. `initKoin()` starts Koin once per process.
- Resolves the Gradle-generated configuration into typed data-layer values without logging secrets.
- Exposes `RickAndMortyApp()` for the hosts and builds the iOS `Shared` framework. `iosMain` only contains `MainViewController`.
- No screens, ViewModels or business logic here: they belong in `presentation` and `domain`.
- `KoinGraphTest` checks that no constructor dependency is missing and that every screen ViewModel can be created. Add each new ViewModel to it.

Validate changes with Android compilation, the host tests and the iOS device and simulator framework links.
