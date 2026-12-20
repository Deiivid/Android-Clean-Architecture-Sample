<div align="center">

# Rick and Morty · Clean Architecture Compose

A Kotlin Multiplatform reference implementation for Android and iOS with one shared
Compose UI, explicit boundaries, unidirectional data flow and testable architecture.

[![Mobile CI](https://github.com/Deiivid/Android-Clean-Architecture-Sample/actions/workflows/ci.yml/badge.svg)](https://github.com/Deiivid/Android-Clean-Architecture-Sample/actions/workflows/ci.yml)
![Android API](https://img.shields.io/badge/Android-API_30--36-3DDC84?logo=android&logoColor=white)
![iOS](https://img.shields.io/badge/iOS-15%2B-000000?logo=apple&logoColor=white)
![Kotlin](https://img.shields.io/badge/Kotlin-2.5.0-7F52FF?logo=kotlin&logoColor=white)
![Compose Multiplatform](https://img.shields.io/badge/Compose_Multiplatform-1.13.0-4285F4?logo=jetpackcompose&logoColor=white)
![Java](https://img.shields.io/badge/Java-17-ED8B00?logo=openjdk&logoColor=white)
![Kotlin Toolchain](https://img.shields.io/badge/Build-Kotlin_Toolchain_0.15-7F52FF?logo=kotlin&logoColor=white)

[Screens](#screens) · [Video](#video-tour) · [Architecture](#architecture) · [Modules](#modules) · [Build](#build-with-the-kotlin-toolchain) · [Stack](#technology) · [Run](#getting-started) · [Secrets](#configuration-and-secrets) · [Quality](#quality-gates)

</div>

## Screens

<table>
  <tr>
    <td><img src="docs/images/characters-v2.png" width="260" alt="Characters catalog screen"></td>
    <td><img src="docs/images/locations-v2.png" width="260" alt="Locations catalog screen"></td>
    <td><img src="docs/images/episodes-v2.png" width="260" alt="Episodes catalog screen"></td>
  </tr>
  <tr>
    <td align="center"><strong>Characters</strong></td>
    <td align="center"><strong>Locations</strong></td>
    <td align="center"><strong>Episodes</strong></td>
  </tr>
  <tr>
    <td><img src="docs/images/character-detail-v2.png" width="260" alt="Character detail screen"></td>
    <td><img src="docs/images/location-detail-v2.png" width="260" alt="Location detail screen"></td>
    <td><img src="docs/images/episode-detail-v2.png" width="260" alt="Episode detail screen"></td>
  </tr>
  <tr>
    <td align="center"><strong>Character detail</strong></td>
    <td align="center"><strong>Location detail</strong></td>
    <td align="center"><strong>Episode detail</strong></td>
  </tr>
</table>

The Android and iOS apps render these same shared screens and consume the three catalog resources exposed by the public Rick and Morty API. Each destination owns its state, automatic pagination and retry behavior while route-based navigation preserves destination state. Selecting any character, location or episode opens a detail route from the already loaded model, without a second backend request.

## Video tour

<p align="center">
  <a href="docs/media/catalog-tour.mp4">
    <img src="docs/images/catalog-tour-preview.png" width="360" alt="Play the complete app walkthrough">
  </a>
  <br>
  <strong>▶ Watch the complete app walkthrough</strong><br>
  Characters · Locations · Episodes · All detail screens
</p>

## Why this repository exists

This project is intentionally small enough to understand and structured enough to scale. It demonstrates the decisions that usually matter when a mobile codebase grows:

- Shared Compose UI, navigation, resources, presentation, domain and data code for Android and iOS.
- Thin platform hosts: one Android `Activity` and one SwiftUI wrapper.
- Pure Kotlin model and domain modules with no platform framework dependency.
- Repository contracts owned by the domain and implemented in the data layer.
- Typed `CatalogResult`/`CatalogError` failures instead of leaking exceptions across boundaries.
- Stateless Compose screens driven by immutable `StateFlow` UI state.
- Automatic server pagination with duplicate-request protection, append errors and retry.
- Route-based Navigation Compose with nested list/detail flows for every catalog on both platforms.
- Explicit DTO-to-domain mappers instead of leaking network models into the UI.
- Spanish/English resource-backed copy, localized API values, large-text layouts and TalkBack semantics.
- Ktor networking with OkHttp on Android and Darwin on iOS.
- Environment-aware configuration without committing local credentials.
- Android and iOS simulator tests, Detekt, ktlint, Android Lint and both host builds on every push, from one script shared by CI and local runs.
- A Gradle-free build with JetBrains' [Kotlin Toolchain](https://kotlin-toolchain.org/): declarative `module.yaml` files, shared templates and small local build plugins.
- Design, testing and AI-agent instructions versioned with the code.

## Architecture

The dependency rule points inward. Domain code does not know Ktor, Compose, Android or iOS; outer layers depend on its contracts.

```mermaid
flowchart LR
    ANDROID["app<br/>Android host"] --> SHARED["shared<br/>composition root (Koin)"]
    IOS["iosApp<br/>SwiftUI host"] --> SHARED
    SHARED --> PRESENTATION["presentation<br/>Compose UI + ViewModels"]
    SHARED --> DATA["data<br/>repositories + Ktor"]
    PRESENTATION --> DOMAIN["domain<br/>models + contracts + use cases"]
    DATA --> DOMAIN
    DATA -. "HTTP" .-> API["Rick and Morty API"]
```

In plain terms: `domain` defines what data the application needs through repository interfaces; `data` implements those interfaces; `presentation` shows it; and `shared` connects both sides with Koin. The Android and iOS hosts only start that shared application. The domain never depends on data.

The presentation layer follows unidirectional data flow:

```text
UI event → ViewModel → Use case → Repository contract → Repository implementation → API
   UI  ← immutable UiState ← CatalogResult<Page<Model>, CatalogError> ←───────────┘
```

Every feature handles initial loading, content, empty results, initial errors, incremental loading and retry without moving business logic into Composables.

## Modules

| Module | Responsibility | Key dependencies |
|---|---|---|
| `app` | Thin Android host, manifest and packaging | Shared |
| `iosApp` | Thin SwiftUI/Xcode host | Shared, through the `KotlinModules` framework |
| `shared` | Composition root: Koin modules, `initKoin()`, the host entry point and build configuration | Presentation, data, domain |
| `presentation` | Characters, locations and episodes UI, ViewModels, UI state, navigation, theme, design tokens and resources | Domain |
| `domain` | Framework-free models, repository contracts and use cases | None |
| `data` | Ktor service, DTOs, mappers, repositories and platform HTTP engines | Domain |

### Backend coverage

| Resource | Endpoint | Behavior |
|---|---|---|
| Characters | `/character` | Paginated list with images loaded through Coil |
| Locations | `/location` | Paginated list with type and dimension metadata |
| Episodes | `/episode` | Paginated list with code and air-date metadata |

Failures cross the data boundary as `CatalogResult<Page<T>, CatalogError>`. Connectivity, HTTP, serialization and unexpected failures are finite domain values; coroutine cancellation is rethrown. Presentation receives typed errors, never raw exceptions, and never silently converts a failure into an empty list.

## Build with the Kotlin Toolchain

The project has no Gradle files. It builds with JetBrains' [Kotlin Toolchain](https://kotlin-toolchain.org/) (Alpha) through the committed `./kotlin` wrapper, which downloads the toolchain, a JDK and the Android SDK on first use.

```text
.
├─ project.yaml                     # module list and local build plugins
├─ libs.versions.toml               # dependency versions, used as $libs.<key>
├─ kotlin, kotlin.bat               # wrappers (like gradlew)
├─ templates/
│  ├─ common.module-template.yaml   # JDK 17, minSdk 30, targetSdk 36, quality checks
│  ╰─ kmp-library.module-template.yaml
├─ build-plugins/
│  ├─ catalog-config/               # generates the configuration from credentials
│  ╰─ quality/                      # Detekt, ktlint and Android Lint as checks
├─ config/                          # layers.json, detekt.yml, lint.xml and Lint baselines
├─ scripts/                         # ci.sh (the CI gate), check_layers.py and verify-clean-copy.sh
├─ domain/  data/  presentation/  shared/
│  ├─ module.yaml                   # product type, dependencies, settings
│  ├─ src/  src@android/  src@ios/  # common and platform code
│  ╰─ test/  test@android/          # tests
├─ app/                             # android/app: src/AndroidManifest.xml, res/
╰─ iosApp/                          # ios/app: src/*.swift, module.xcodeproj
```

Everyday commands:

| Command | What it does |
|---|---|
| `./kotlin build` | Compiles every module for Android and iOS and builds both apps |
| `./kotlin test` / `./kotlin test -p iosSimulatorArm64` | Runs the tests on Android / the iOS simulator |
| `./kotlin check --skip tests` | Runs Detekt, ktlint and Android Lint |
| `scripts/ci.sh` | Runs the same gate as CI: tests, static analysis and both apps |
| `./kotlin do ktlintFormat` | Applies ktlint's automatic fixes |
| `./kotlin run -m app` / `./kotlin run -m iosApp` | Installs and starts the Android / iOS app |
| `./kotlin package -m app` | Builds the release bundle (AAB) with R8 |
| `./kotlin show modules` / `./kotlin show settings -m <module>` | Lists the modules / shows a module's effective settings |

## Technology

| Area | Selection |
|---|---|
| Language and runtime | Kotlin 2.5.0, Java 17, Swift 5 |
| UI and navigation | Compose Multiplatform 1.13.0, Material 3, Navigation Compose 2.9.2 |
| State and concurrency | ViewModel, StateFlow, Coroutines 1.11.0 |
| Composition | Koin 4.2.2 at the shared root, checked by `KoinGraphTest` |
| Network | Ktor 3.4.3, kotlinx.serialization, OkHttp/Darwin engines |
| Images | Coil 3.4.0 |
| Testing | Kotlin Test, Turbine, Coroutines Test, Ktor MockEngine |
| Quality | Detekt 1.23.8, ktlint 1.5.0 and Android Lint 32.5.3 as Kotlin Toolchain checks |
| Build | [Kotlin Toolchain](https://kotlin-toolchain.org/) 0.15 (Alpha) with module templates and local build plugins, Android minSdk 30 and targetSdk 36, Xcode |

Release builds are minified with R8 by default; the Android app is compiled against the toolchain's SDK 37, which Compose 1.13 requires, and still targets SDK 36.

## Getting started

### Requirements

- For the command line, `./kotlin` provisions the JDK and the Android SDK used to build.
- Android Lint also needs an Android SDK with platform 36: `ANDROID_HOME`, `sdk.dir` in `local.properties`, or Android Studio's default location, which `scripts/ci.sh` finds by itself. GitHub's runners already have it.
- IntelliJ IDEA 2026.2.3 or newer with the [Kotlin Toolchain plugin](https://plugins.jetbrains.com/plugin/31850-kotlin-toolchain) to edit and run it from an IDE.
- Android Studio cannot open the project yet: it always tries to import it as a Gradle build and fails with "does not contain a Gradle build". Use the command line or IntelliJ IDEA with the Kotlin Toolchain and Android plugins.
- macOS with Xcode for iOS builds.

### Build

```bash
git clone https://github.com/Deiivid/Android-Clean-Architecture-Sample.git
cd Android-Clean-Architecture-Sample
./kotlin build
```

The public API requires no credentials.

- Android: `./kotlin run -m app` installs and starts the app on a device or emulator running Android 11 or newer.
- iOS: `./kotlin run -m iosApp`, or open `iosApp/module.xcodeproj` in Xcode, choose an iPhone simulator and run the `app` scheme.

## Configuration and secrets

The repository includes a complete, inspectable example of mobile configuration handling. Four optional credential values are added by the shared Ktor client, omitted when blank and redacted from HTTP logs:

| Name | GitHub configuration | Request usage |
|---|---|---|
| `RICK_AND_MORTY_API_KEY` | Secret | `X-Api-Key` |
| `DEMO_CLIENT_ID` | Variable | `X-Client-Id` |
| `DEMO_TENANT_ID` | Variable | `X-Tenant-Id` |
| `DEMO_ACCESS_TOKEN` | Secret | `Authorization: Bearer …` |

Credential resolution order:

```text
Environment variable → ignored secrets.properties → empty
```

`RICK_AND_MORTY_BASE_URL` follows environment variable → public fallback. Local setup is optional:

```bash
cp secrets.properties.example secrets.properties
./kotlin do secretsStatus
```

Three commands of the local `catalog-config` build plugin demonstrate the full workflow without printing values:

```bash
./kotlin do secretsStatus                 # Show source and configured/missing status
./kotlin do importSecretsFromEnvironment  # Persist environment values locally
./kotlin do verifyEnvironmentVariables    # Strict optional credential check
```

This prevents accidental source-control exposure; it does not make values embedded in an APK or iOS app truly secret. Long-lived credentials belong on a trusted backend. The complete contract, CI mapping and threat boundary are documented in [`docs/SECRETS.md`](docs/SECRETS.md).

## Quality gates

One script is the gate, locally and in GitHub Actions:

```bash
scripts/ci.sh                    # Android gate, plus the iOS gate on macOS
scripts/ci.sh android            # layer rules, secretsStatus, Android tests, Detekt, ktlint, Android Lint, debug app
scripts/ci.sh ios                # iOS simulator tests and the unsigned Xcode build
scripts/verify-clean-copy.sh     # the same gate from a fresh copy outside the working tree
```

`python3 scripts/check_layers.py` fails when a layer imports what it must not, with the file, line and reason; the rules live in `config/layers.json`.

`./kotlin do ktlintFormat` applies ktlint's automatic fixes. Android Lint fails on any new issue; accepted debt lives in `config/lint-baseline/` and every exclusion in `config/lint.xml` says why.

Portable tests run on Android and the iOS simulator. Coverage includes use-case delegation, complete DTO mapping, Ktor malformed/truncated responses, typed repository failures, cancellation propagation, credentials, save/restore round trips and every ViewModel transition for the three catalogs.

Moving from Gradle to the Kotlin Toolchain removed two gates that have no equivalent yet: the Kover coverage threshold and the Compose UI tests that ran on a device or emulator (grouped semantics, live-region announcements and bottom-navigation adaptations). Accessibility now relies on manual checks until they can return, and the TDD lists the remaining coverage gaps by module. GitHub Actions runs `scripts/ci.sh android` on Linux and `scripts/ci.sh ios` on macOS on every push and pull request.

Engineering decisions are kept next to the implementation:

- [`docs/specs/SDD-rick-and-morty-catalog.md`](docs/specs/SDD-rick-and-morty-catalog.md) — architecture, boundaries and acceptance criteria.
- [`docs/testing/TDD-rick-and-morty-catalog.md`](docs/testing/TDD-rick-and-morty-catalog.md) — automated coverage, manual checks and planned scenarios.
- [`AGENTS.md`](AGENTS.md) — repository-wide agent contract, refined by module-level instructions.

## Deliberate scope

This reference focuses on KMP modular architecture, shared mobile UI, remote catalogs, typed failures, pagination, route navigation, accessible Compose UI, configuration and testability. It does not claim offline persistence, search/filtering, user authentication, deep-link restoration of catalog details or production credential storage.

Data is provided by the [Rick and Morty API](https://rickandmortyapi.com/). This educational project is not affiliated with the API or the television series.
