# Repository instructions

## Mission

Maintain this repository as a small, production-grade Kotlin Multiplatform reference for Clean Architecture and Compose Multiplatform on Android and iOS. Prefer explicit boundaries, observable behavior and tests over decorative abstractions.

## Load only the context needed

1. Read this file, then the nearest nested `AGENTS.md` for files being changed.
2. Read [the SDD](docs/specs/SDD-rick-and-morty-catalog.md) when behavior, scope or acceptance criteria change.
3. Read [the TDD](docs/testing/TDD-rick-and-morty-catalog.md) when tests or acceptance coverage change.
4. Read [the secrets guide](docs/SECRETS.md) only for build configuration, CI or credentials.

Do not scan generated `build/` folders or load every document by default.

## Dependency rule

```text
app ──> shared <── iosApp
          ├──> presentation ──> domain
          └──> data ─────────> domain
```

- Three layers: `domain`, `data` and `presentation`. `shared` is the composition root (Koin) and `app` and `iosApp` are thin hosts.
- `domain` is framework-free Kotlin: models, repository contracts and use cases. It depends on nothing.
- `data` implements domain contracts; domain never imports data.
- `presentation` depends only on domain, never on data.
- Dependencies are injected with Koin by constructor. Only `shared` knows both `data` and `presentation`.
- `python3 .clean-architecture/check_layers.py` enforces these rules from the code and the module dependencies (`.clean-architecture/layers.json`). Run it after moving code between layers; if it fails, fix the code, do not loosen the rule.
- Changing `.clean-architecture/`, `.claude/settings.json` or `.codex/hooks.json` needs the user. Their source is `kit/`: change it there and run `python3 kit/tools/install.py .`. A new module goes in a layer or in `outside` of `layers.json`.
- The build uses Gradle through the committed `./gradlew` wrapper, so the project opens and runs in Android Studio.
- Shared build setup lives in `build-logic` convention plugins: `sample.kmp.library` for the layers and `shared`, `sample.android.application` for `app`. They set the JDK 17 toolchain, Android SDK levels, iOS targets, host tests, ktlint, Android Lint and Kover. Versions and SDK levels come from `gradle/libs.versions.toml`.
- Do not set `jvmTarget`, `compileOptions`, SDK levels or iOS targets in a module, and do not use `subprojects {}` or `allprojects {}`.
- The Gradle daemon also runs on JDK 17 (`gradle/gradle-daemon-jvm.properties`); the foojay resolver downloads it when a machine lacks it.

## Global rules

- Keep user-facing text in resources and UI state immutable.
- Keep business logic outside activities and composables.
- Never commit or log credential values. Values compiled into an APK or iOS app are extractable.
- Add dependencies through `gradle/libs.versions.toml`; use stable, mutually compatible versions.
- Update SDD acceptance criteria first for intentional behavior changes, then map them to tests in the TDD.
- Preserve unrelated local changes and do not commit, push or alter Git history unless requested.

## Validation

Use the narrowest useful task while iterating (`./gradlew :<module>:testAndroidHostTest`). Before handoff of cross-module changes run the CI gate, which is the same script GitHub Actions runs:

```bash
scripts/ci.sh        # Android tests, coverage, Detekt, ktlint, Android Lint, debug app; iOS tests and Xcode build on macOS
```

After a build or dependency change also run `scripts/verify-clean-copy.sh`, which repeats the gate from a fresh copy outside the working tree. With a device or emulator connected, `./gradlew :presentation:connectedAndroidDeviceTest` runs the Compose UI tests.

Fix style issues with `./gradlew ktlintFormat`. New Android Lint issues must be fixed, not baselined; `updateLintBaselineAndroidMain` (`updateLintBaselineDebug` in `app`) is only for debt accepted on purpose.

Do not report a command as passing unless it actually ran.
