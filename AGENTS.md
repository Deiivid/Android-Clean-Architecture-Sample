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
- The build uses the [Kotlin Toolchain](https://kotlin-toolchain.org/) (Alpha), not Gradle, through the committed `./kotlin` wrapper. `project.yaml` lists the modules and each module has a `module.yaml`.
- Shared settings live in `templates/`: `common.module-template.yaml` sets JDK 17, `minSdk` 30, `targetSdk` 36 and the quality checks; `compileSdk` stays at the toolchain default that Compose needs. Do not repeat them in a module.
- Module layout: `src/` (common), `src@android/`, `src@ios/`, `test/`, `test@android/`, and `composeResources/` for strings and images.
- Local build plugins live in `build-plugins/`: `catalog-config` generates the catalog configuration from credentials, and `quality` runs Detekt, ktlint and Android Lint as checks.

## Global rules

- Keep user-facing text in resources and UI state immutable.
- Keep business logic outside activities and composables.
- Never commit or log credential values. Values compiled into an APK or iOS app are extractable.
- Add dependencies through `libs.versions.toml` and reference them as `$libs.<key>`; use stable, mutually compatible versions.
- Update SDD acceptance criteria first for intentional behavior changes, then map them to tests in the TDD.
- Preserve unrelated local changes and do not commit, push or alter Git history unless requested.

## Validation

Use the narrowest useful command while iterating (`-m <module>`, `-p android`). Before handoff of cross-module changes run the CI gate, which is the same script GitHub Actions runs:

```bash
scripts/ci.sh        # Android tests, Detekt, ktlint, Android Lint, debug app; iOS tests and Xcode build on macOS
```

After a build or dependency change also run `scripts/verify-clean-copy.sh`, which repeats the gate from a fresh copy outside the working tree.

Fix style issues with `./kotlin do ktlintFormat`. New Android Lint issues must be fixed, not baselined; `./kotlin do lintBaseline -m <module>` is only for debt accepted on purpose. There is no coverage gate or emulator test task yet: the Kotlin Toolchain has no equivalent, so keep the TDD's coverage-gap list current.

Do not report a command as passing unless it actually ran.
