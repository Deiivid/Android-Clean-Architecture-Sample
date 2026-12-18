# TDD — Rick and Morty catalog

Test Design Document for [SDD version 1.6](../specs/SDD-rick-and-morty-catalog.md). Development follows the test-first loop: reproduce or specify a failing behavior, implement the smallest change, then refactor while the suite remains green.

## Test strategy

1. The common `test/` folders protect domain delegation, mapping, repositories and presentation state on Android and the iOS simulator.
2. Ktor `MockEngine` tests protect request-independent failure mapping and malformed/truncated payload handling.
3. Semantics and navigation that lower layers cannot prove are checked manually on a device: the Kotlin Toolchain cannot run Compose instrumentation yet.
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
| `AC-007` | Header redaction review; `catalog-config` commands report names/sources only | `data` + build | Automated plus review |
| `AC-008` | Android assembly plus iOS framework and host build | whole project | Automated local/CI gates |
| `AC-009` | Tap a character, verify its fields and back navigation | `presentation` + `app` | Card action automated; API 30 detail/back smoke passed |
| `AC-010` | Data-boundary error mapping and cancellation propagation tests | `data` + `domain` | Automated |
| `AC-011` | Switch destinations and verify selected route/state restoration | `app` | Selection and model saver round trips automated; API 30 route restoration smoke passed |
| `AC-012` | Assert grouped item semantics and announced state descriptions | `presentation` | Manual since the Kotlin Toolchain migration; previously automated on device |
| `AC-013` | Android/iOS tests, Detekt, ktlint and both host builds | whole project | CI gate |
| `AC-014` | Scroll near the end and verify automatic, idempotent pagination | `presentation` | ViewModel automation; API 30 pagination smoke passed |
| `AC-015` | Open location and episode details, verify fields and back restoration | `presentation` + `app` | Card actions automated; API 30 detail/back smoke passed |
| `AC-016` | Verify artwork IDs 1–126 are unique resources and observe the header marker at two animation frames | `presentation` | Resolver automation plus API 30 visual smoke |
| `AC-017` | Scroll each catalog, reselect its active bottom-navigation item and verify the first item is restored | `app` + `presentation` | API 30 interaction smoke |
| `AC-018` | Open Alive, Dead and Unknown character details; capture two frames and verify distinct status effects without portrait occlusion or layout movement | `presentation` | Status mapping automated plus API 30 visual smoke |
| `AC-019` | Verify all detail backgrounds cover the viewport and portrait overrides resolve ahead of list artwork | `presentation` | Resolver automation plus API 30 visual smoke |
| `AC-020` | Open a location detail and verify the centered framed header, title placement and lack of overlap | `presentation` | API 30 visual smoke |
| `AC-021` | Compile shared UI and tests for Android host and iOS simulator; link the iOS framework | all KMP modules | Automated |
| `AC-022` | Inspect both hosts and build Android APK/iOS app without duplicated product behavior | `app` + `iosApp` | Automated build plus architecture review |
| `AC-023` | `project.yaml` lists only the layer modules, root, hosts and build plugins; module build files declare only inward dependencies | whole project | Build plus architecture review |
| `AC-024` | `KoinGraphTest`: `verify()` over the app modules and real creation of every screen ViewModel | `shared` | Automated |
| `AC-025` | `./kotlin show settings -m <module>` shows `jvm.jdk.version` and `jvm.release` 17 from the common template | whole project + `templates` | Enforced by the template |
| `AC-026` | `./kotlin build` passes and no `*.gradle*`, `gradlew` or `gradle/` file remains | whole project | Build plus review |

## Required test cases for new resource behavior

- Use case delegates the requested page and returns the repository `CatalogResult` unchanged.
- Mapper converts every backend field used by the domain model and pagination metadata.
- Repository classifies connectivity, HTTP, Ktor serialization and unexpected failures without swallowing cancellation.
- ViewModel covers initial content, empty, error, retry, next page, duplicate next-page request, last page and load-more failure.
- Screen semantics expose retry/action labels and stable list identity.
- Root navigation derives selection from the active route and restores destination state.
- Large-font and dark-theme previews cover every catalog and detail screen.

## CI gate

```bash
./kotlin build
./kotlin test
./kotlin test -p iosSimulatorArm64
./kotlin check --skip tests
xcodebuild -project iosApp/module.xcodeproj -scheme app \
  -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO build
```

CI must also run `./kotlin do secretsStatus` to prove configuration wiring without requiring credentials on pull requests from forks. The Android gate runs on Linux and the iOS gate runs on macOS.

## Paused gates

The move to the Kotlin Toolchain (Alpha) removed three gates that it cannot run yet: the Kover 60 % coverage threshold, Android Lint and the Compose instrumentation suite (bottom-navigation selection, large-text and compact-width adaptations, grouped catalog semantics and loading announcements). Until they return, check those behaviors manually on a device before a release.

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
