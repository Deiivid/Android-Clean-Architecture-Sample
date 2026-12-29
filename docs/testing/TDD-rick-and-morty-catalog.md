# TDD — Rick and Morty catalog

Test Design Document for [SDD version 1.10](../specs/SDD-rick-and-morty-catalog.md). Development follows the test-first loop: reproduce or specify a failing behavior, implement the smallest change, then refactor while the suite remains green.

## Test strategy

1. `commonTest` protects domain delegation, mapping, repositories and presentation state on Android host and iOS simulator.
2. Ktor `MockEngine` tests protect request-independent failure mapping and malformed/truncated payload handling.
3. Android Compose instrumentation covers semantics/navigation that lower layers cannot prove.
4. Android and iOS host builds validate platform integration; focused device/simulator smoke tests validate the real backend.

No test may assert, snapshot or print a real credential value.

## Acceptance traceability

| Criterion | Evidence | Module | Current status |
|---|---|---|---|
| `AC-001` | Navigate all destinations; verify resource content | `app` + features | Feature states automated; API 30 real-backend smoke passed |
| `AC-002` | Loading resolves to content, empty or typed error | `presentation` | Automated for all three ViewModels |
| `AC-003` | Failure followed by `retry()` requests page 1 again | `presentation` | Automated for all three ViewModels |
| `AC-004` | Append next page and reject duplicate/end-of-list loads | `presentation` | Automated for all three ViewModels |
| `AC-005` | Load-more failure preserves content and marks retry state | `presentation` | Automated for all three ViewModels |
| `AC-006` | Present and blank credential header cases | `data` | Automated |
| `AC-007` | Header redaction review; Gradle tasks report names/sources only | `data` + build | Automated plus review |
| `AC-008` | Android assembly plus iOS framework and host build | whole project | Automated local/CI gates |
| `AC-009` | Tap a character, verify its fields and back navigation | `presentation` + `app` | Card action automated; API 30 detail/back smoke passed |
| `AC-010` | Data-boundary error mapping and cancellation propagation tests | `data` + `domain` | Automated |
| `AC-011` | Switch destinations and verify selected route/state restoration | `app` | Selection and model saver round trips automated; API 30 route restoration smoke passed |
| `AC-012` | Assert grouped item semantics and announced state descriptions | `presentation` | Automated in `androidDeviceTest`; error/retry by hand |
| `AC-013` | `scripts/ci.sh`: Android/iOS tests, coverage, Detekt, ktlint, Android Lint and both host builds; `scripts/verify-clean-copy.sh` from a fresh copy | whole project | CI gate; each tool proven to fail on a deliberate violation |
| `AC-014` | Scroll near the end and verify automatic, idempotent pagination | `presentation` | ViewModel automation; API 30 pagination smoke passed |
| `AC-015` | Open location and episode details, verify fields and back restoration | `presentation` + `app` | Card actions automated; API 30 detail/back smoke passed |
| `AC-016` | Verify artwork IDs 1–126 are unique resources and observe the header marker at two animation frames | `presentation` | `LocationArtworkResolverTest` plus API 30 visual smoke |
| `AC-017` | Scroll each catalog, reselect its active bottom-navigation item and verify the first item is restored | `app` + `presentation` | API 30 interaction smoke |
| `AC-018` | Open Alive, Dead and Unknown character details; capture two frames and verify distinct status effects without portrait occlusion or layout movement | `presentation` | Status mapping automated plus API 30 visual smoke |
| `AC-019` | Verify all detail backgrounds cover the viewport and portrait overrides resolve ahead of list artwork | `presentation` | `LocationArtworkResolverTest` for resolution; API 30 visual smoke for coverage |
| `AC-020` | Open a location detail and verify the centered framed header, title placement and lack of overlap | `presentation` | API 30 visual smoke |
| `AC-021` | Compile shared UI and tests for Android host and iOS simulator; link the iOS framework | all KMP modules | Automated |
| `AC-022` | Inspect both hosts and build Android APK/iOS app without duplicated product behavior | `app` + `iosApp` | Automated build plus architecture review |
| `AC-023` | `settings.gradle` lists only the layer modules, root and host; module build files declare only inward dependencies | whole project | Build plus architecture review |
| `AC-024` | `KoinGraphTest`: `verify()` over the app modules and real creation of every screen ViewModel | `shared` | Automated |
| `AC-025` | Launch Gradle with JDK 21; `./gradlew --version` shows the daemon on Java 17, compile logs show `jdkHome` 17 and class files target Java 17 | whole project + `build-logic` | Enforced by the convention plugins |
| `AC-026` | `./gradlew :app:assembleDebug` passes and no `project.yaml`, `module.yaml` or `kotlin` wrapper remains | whole project | Build plus review |
| `AC-027` | Page-N failure, retry returning an already shown id; double retry tap after an initial error | `presentation` | Automated for all three ViewModels |
| `AC-028` | Throwaway projects with each forbidden import, aliases, wildcards, backticks, Java static imports, similar package names, comments and strings after the header, `build/` folders, layers inside one module and every configuration mistake; plus this repository's own `.clean-architecture/layers.json` | `kit/tests` | Automated, `python3 -m unittest discover -s kit/tests` |
| `AC-029` | Toggle once and twice; two ViewModels on one repository; button description and card mark on the emulator | `presentation` | `CharacterFavoritesViewModelTest`; device walk with `verify-on-device` |
| `AC-030` | Empty start, add/remove in the in-memory repository, the same singleton for every screen | `data` + `shared` | `InMemoryFavoriteCharactersRepositoryTest`, `FavoriteCharactersUseCasesTest`, `KoinGraphTest` |

## Required test cases for new resource behavior

- Use case delegates the requested page and returns the repository `CatalogResult` unchanged.
- Mapper converts every backend field used by the domain model and pagination metadata.
- Repository classifies connectivity, HTTP, Ktor serialization and unexpected failures without swallowing cancellation.
- ViewModel covers initial content, empty, error, retry, repeated retry taps, next page, duplicate next-page request, last page, load-more failure and a retried page that repeats an item already shown.
- Screen semantics expose retry/action labels and stable list identity.
- Root navigation derives selection from the active route and restores destination state.
- Large-font and dark-theme previews cover every catalog and detail screen.

## Where each test runs

| Source set | Runs on | What it protects |
|---|---|---|
| `commonTest` of `domain`, `data` and `presentation` | Android host JVM and iOS simulator | Use cases, mappers, repositories and error mapping, ViewModel states, savers, formatting and artwork resolution |
| `shared/src/androidHostTest` | Android host JVM only | Koin graph (`verify()` needs JVM reflection) |
| `presentation/src/androidDeviceTest` | Android device or emulator | Navigation bar, grouped semantics and loading announcements |
| Emulator / simulator checklist below | A device, by hand | Semantics, navigation chrome, animations, large text and dark theme |

## Coverage gaps by module

Kover enforces the threshold over application logic; this table lists what it does not measure. Close a gap by adding a test and removing its line.

| Module | Automated | Not automated |
|---|---|---|
| `domain` | Every use case: delegation and unchanged errors | — |
| `data` | DTO mapping, page metadata, credential headers, every error class and cancellation | `GeneratedCatalogConfiguration` resolution order (checked with `secretsStatus`); the OkHttp and Darwin engines |
| `presentation` | All ViewModel transitions, selection savers, status styles, episode dates, artwork resolution | Composables: pagination trigger, scroll-to-top on reselect, navigation graph (`AC-011`, `AC-012`, `AC-014`, `AC-017`) |
| `shared` | Koin graph and ViewModel creation | `RickAndMortyApp` navigation host |
| `app`, `iosApp` | Build only | Startup on a device |

## Test-first walkthrough: `AC-027`

The template's reference loop, from criterion to green:

1. Specify: `FR-019` and `AC-027` were added to the SDD before any code.
2. Fail for the expected reason: the new ViewModel tests failed because item `2` appeared twice after the retried page and because two retry taps produced three page-1 requests instead of two.
3. Smallest change: `retry()` acts only from the error state and sets `Loading` before launching; appended pages are merged with `distinctBy { it.id }`, which also prevents duplicate `LazyColumn` keys.
4. Refactor and verify: the full suite, Detekt, ktlint and Lint pass on Android, and the same tests pass on the iOS simulator.

## CI gate

```bash
scripts/ci.sh            # Android gate, plus the iOS gate on macOS
scripts/ci.sh android    # layer rules, secretsStatus, Android tests, coverage, Detekt, ktlint, Android Lint, debug app
scripts/ci.sh ios        # iOS simulator tests, frameworks and the unsigned Xcode build
scripts/verify-clean-copy.sh   # the same gate from a fresh copy outside the working tree
```

GitHub Actions runs `scripts/ci.sh android` on Linux and `scripts/ci.sh ios` on macOS, so local and CI checks cannot drift. `secretsStatus` proves configuration wiring without requiring credentials on pull requests from forks.

### Static analysis

- `.clean-architecture/check_layers.py` checks the dependency rule from the import lines with the rules in `.clean-architecture/layers.json`. It ignores the build system, so the same check serves Gradle, the Kotlin Toolchain and agent hooks. Every violation prints the file, line, rule and the reason to show the fix.
- Detekt (`config/detekt/detekt.yml`) is a root task; ktlint (`.editorconfig`) and Android Lint (`config/lint.xml`) are applied to each module by the `build-logic` convention plugins.
- Lint runs with every check enabled and warnings as errors: `lintAndroidMain` in the shared layers, through the `com.android.lint` plugin, and `lintDebug` in `app`. Accepted debt goes in `config/lint-baseline/<module>-baseline.xml`, today empty.

Kover verifies at least 60% line coverage over the configured application-logic scope: domain, data mappers/repositories/credential headers, feature UI-state models and ViewModels. Generated code, resources, themes and Compose screen rendering are excluded deliberately; instrumented UI tests provide separate evidence.

## Instrumented Compose gate

With a connected device or emulator:

```bash
./gradlew :presentation:connectedAndroidDeviceTest
```

These tests verify bottom-navigation selection and its large-text/compact-width adaptations, actionable grouped catalog semantics and polite loading announcements. They do not replace the real-backend and interruption scenarios below.

## Emulator smoke checklist

- API 30: launch, navigate to all tabs, load images and request a second page.
- API 36: repeat navigation and pagination; verify edge-to-edge layout.
- Disable network: verify initial error and retry.
- Interrupt page 2: verify page 1 remains visible and retry succeeds.
- Open a character, verify every displayed field, press back and verify the list and bottom navigation are restored.
- Scroll each catalog to its end and verify the next page loads without a manual button.
- Open a location and an episode, verify their detail fields, then press back and verify list restoration.
- Scroll through locations, verify that all 126 identifiers resolve to distinct artwork, and capture the header marker at two animation frames without layout movement.
- Scroll each catalog away from the header, press its selected bottom-navigation item again and verify a smooth return to the first item.
- Open Alive, Dead and Unknown character details and verify their live, stopped and quantum biometric animations at two frames without portrait occlusion.
- Open representative portrait and landscape-backed location details; verify edge-to-edge coverage, sharp filtering and readable overlays.
- Open a location detail and verify the centered framed header remains separate from the back action, with the location name directly below and no overlap.
- Enable a large system font and dark theme: verify list/detail readability, touch targets and that no content is clipped.
- iOS simulator: repeat destination, detail/back, retry and pagination flows and verify Compose resources and remote character images render.

## Evidence record

For each release or architectural change record the command/device, result, failing test if any and the affected `AC-*` identifiers. Never replace missing evidence with an assumption.

### 2026-07-20 — `emulator-5556`, Android 11 (API 30)

- PASS: debug installation, all three destinations and real-backend content (`AC-001`).
- PASS: character, location and episode list → detail → back, preserving the selected destination (`AC-009`, `AC-011`, `AC-015`).
- PASS: automatic pagination from 20 to 60 characters and from 20 to 51 episodes; transient append failure recovered through retry (`AC-004`, `AC-005`, `AC-014`).
- PASS: offline initial state exposed a specific error and retry restored the first 20 characters (`AC-003`, `AC-012`).
- PASS: Alive, Dead and Unknown character details rendered distinct animated biometric states without covering the portrait or moving the layout (`AC-018`).
- PASS: all 126 location backgrounds resolved with high-quality full-viewport rendering; Hideout Planet used its dedicated portrait asset on API 30 (`AC-019`).
- PASS: location detail rendered its centered framed header and location name directly below without overlap (`AC-020`).
- PASS: zero package crashes, FATAL entries or ANRs in Logcat.
- Pending: repeat the platform smoke test on API 36, including edge-to-edge, large-font and dark-theme checks.

### 2026-07-21 — `emulator-5556`, Android 11 (API 30)

- PASS: all 52 JVM tests and 11 instrumented Compose tests completed successfully (`AC-013`).
- PASS: all 126 location identifiers resolve to distinct themed artwork resources (`AC-016`).
- PASS: the header marker moves vertically between captured frames while the title, count and list remain fixed (`AC-016`).
- PASS: reselecting Characters, Locations or Episodes after scrolling restores the corresponding header (`AC-017`).

### 2026-07-28 — Android 16 device and iOS 26 arm64 simulator

- PASS: all shared unit tests completed on Android host and iOS simulator (`AC-002`–`AC-010`, `AC-021`).
- PASS: Android debug APK assembled from the thin `app` host and shared application (`AC-008`, `AC-022`).
- PASS: the `Shared.framework` linked for `iosArm64` and `iosSimulatorArm64`, and the SwiftUI `iosApp` built unsigned with Xcode 26.0.1 (`AC-008`, `AC-021`, `AC-022`).
- PASS: all shared and feature connected-device suites completed on a physical SM-A536B running Android 16/API 36, including navigation, large-text and grouped-semantics checks (`AC-011`–`AC-013`, `AC-021`).
- PASS: the Android host launched against the public backend, rendered 20 of 826 characters with remote portraits and remained free of fatal process errors (`AC-001`, `AC-008`, `AC-022`).
- PASS: the unsigned host launched on an iPhone 17 Pro/iOS 26 simulator, rendered the same shared catalog, localized resources and remote portraits, and remained alive after loading (`AC-001`, `AC-008`, `AC-021`, `AC-022`).

### 2026-12-18 — Kotlin Toolchain 0.15.0 migration, macOS

- PASS: `./kotlin build` compiled every module for Android, `iosArm64` and `iosSimulatorArm64`, assembled the Android debug app and built the iOS app (`AC-008`, `AC-021`, `AC-026`).
- PASS: `./kotlin test` ran 55 tests on Android and `./kotlin test -p iosSimulatorArm64` ran 53 on the iOS simulator, 108 in total, the same as the Gradle build (`AC-002`–`AC-010`, `AC-024`).
- PASS: `./kotlin check --skip tests` ran Detekt and ktlint on every module; a deliberate magic number made Detekt fail as expected (`AC-013`).
- PASS: the unsigned `iosApp` simulator build of `module.xcodeproj` succeeded with `xcodebuild` (`AC-022`).
- PASS: `GeneratedCatalogConfiguration` followed a test environment variable and dropped it on the next build; `secretsStatus` printed sources only (`AC-006`, `AC-007`).
- Not run: the apps were not launched on a device or simulator after the migration.

### 2026-12-19 — Lint gate, `AC-027` and clean copy, macOS and Pixel 10 Pro emulator (Android 17, API 37)

- PASS: `./kotlin test -p android` ran 67 tests and `./kotlin test -p iosSimulatorArm64` ran 65, including the six new `AC-027` cases and `LocationArtworkResolverTest` (`AC-002`–`AC-005`, `AC-016`, `AC-019`, `AC-027`).
- PASS: the six `AC-027` tests failed first for the expected reason (item `2` shown twice; three page-1 requests instead of two) and passed after the change.
- PASS: `./kotlin check --skip tests` ran Detekt, ktlint and Android Lint on every module. A temporary file with a magic number, bad spacing, an unshown `Toast` and a locale-less `SimpleDateFormat` made Detekt, ktlint and Lint fail; removing it made the check pass again (`AC-013`).
- PASS: `scripts/verify-clean-copy.sh` ran the Android gate and, after moving the copy out of `$TMPDIR`, the iOS gate from a fresh copy without `local.properties`, `secrets.properties` or `build/` (`AC-008`, `AC-013`).
- PASS: on the emulator the app loaded 20 of 826 characters; with Wi-Fi and data off, scrolling to the end showed "The next page could not be loaded." and Retry; with the network back, Retry appended the next page and pagination continued without a crash or fatal Logcat entry (`AC-001`, `AC-005`, `AC-014`, `AC-027`).
- Observed: portraits of the characters appended right after the network came back stayed empty in the captured frame.
- Not run: the iOS app on a simulator, TalkBack, large text and dark theme.

### 2026-12-19 — Layer rules check, macOS

- PASS: the 13 `scripts/tests` cases (now in `kit/tests`) failed first because `scripts/check_layers.py` (now `kit/tools/check_layers.py`) did not exist, and passed after it was added (`AC-028`).
- PASS: `python3 .clean-architecture/check_layers.py` checked 81 files of `domain`, `data` and `presentation` with no violation (`AC-028`).
- PASS: adding `import …data.di.dataModule` to `CharactersViewModel.kt` failed with file, line, rule and reason; adding `import io.ktor.client.HttpClient` to a `domain` file made `scripts/ci.sh android` stop at the layer step. Both changes were reverted (`AC-028`).
- PASS: `scripts/ci.sh android` with the layer step: tests, Detekt, ktlint, Android Lint and the debug app.

### 2026-12-20 — Favourites with the kit's `new-feature` skill, macOS and Pixel 10 Pro emulator (Android 17, API 37)

- PASS: the favourites tests failed first to compile (`Unresolved reference 'ObserveFavoriteCharactersUseCase'`) and passed after the change (`AC-029`, `AC-030`).
- PASS: `KoinGraphTest` creates `CharacterFavoritesViewModel` and resolves one `FavoriteCharactersRepository` for every screen (`AC-030`).
- PASS: on the emulator, driven by `.clean-architecture/device.py`, the detail button read "Add to favourites", switched to "Remove from favourites", only Rick Sanchez's card showed the "Favourite" mark and removing it left none; page 1 with the network off showed the connectivity error and Retry recovered it after reconnecting; no crash (`AC-002`, `AC-003`, `AC-029`). Report: `verification/2026-12-20-favourites.md`.
- NOT CHECKED: TalkBack, and losing favourites after a restart on the device (`AC-030` is covered by tests only).

### 2026-12-22 — Return to Gradle, macOS and Pixel 10 Pro emulator (Android 17, API 37)

- PASS: `scripts/verify-clean-copy.sh android` and `ios` from fresh copies: layer rules, 74 Android tests, coverage, Detekt, ktlint, Android Lint, the debug app, 72 iOS simulator tests, both frameworks and the unsigned Xcode build (`AC-008`, `AC-013`, `AC-022`, `AC-026`).
- PASS: `:presentation:connectedAndroidDeviceTest` ran 56 tests, after moving Espresso to 3.7.0 because 3.5.0 crashes on this Android version (`AC-012`).
- PASS: a temporary unshown `Toast`, a magic number and bad spacing made Lint, Detekt and ktlint fail (`AC-013`).
- PASS: the app started on the emulator and loaded 20 of 826 characters without a crash (`AC-001`).
- Not run: the iOS app on a simulator, and the project import in Android Studio.
