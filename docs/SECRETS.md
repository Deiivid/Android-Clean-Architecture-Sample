# Configuration and secrets on Android and iOS

This project keeps development credentials out of source control. The local `catalog-config` build plugin (`build-plugins/catalog-config`) resolves environment variables first, then ignored `secrets.properties`. It generates a private Kotlin configuration object for the shared module, which maps values to typed data-layer configuration used by both mobile clients.

```text
CI environment / secrets.properties
        ↓
GeneratedCatalogConfiguration
        ↓
NetworkConfiguration + ApiCredentials
        ↓
Ktor default request → redacted credential headers
        ↓
OkHttp engine (Android) / Darwin engine (iOS)
```

## Setup

1. Copy `secrets.properties.example` to `secrets.properties`, or export the same names as environment variables.
2. Fill only the values required by the target API.
3. Never commit `secrets.properties`.
4. Inspect sources safely with `./kotlin do secretsStatus`; values are never printed.

The public base URL resolves from `RICK_AND_MORTY_BASE_URL` as environment variable → safe public default.

## Configuration contract

| Name | GitHub type | Local source | Required | Consumer |
|---|---|---|---|---|
| `RICK_AND_MORTY_BASE_URL` | Variable | Environment | No; public default | Ktor base URL |
| `RICK_AND_MORTY_API_KEY` | Secret | Environment or `secrets.properties` | No | `X-Api-Key` |
| `DEMO_CLIENT_ID` | Variable | Environment or `secrets.properties` | No | `X-Client-Id` |
| `DEMO_TENANT_ID` | Variable | Environment or `secrets.properties` | No | `X-Tenant-Id` |
| `DEMO_ACCESS_TOKEN` | Secret | Environment or `secrets.properties` | No | `Authorization: Bearer …` |

Blank values are omitted. Ktor logging explicitly sanitizes every credential header. Generated configuration lives under `build/tasks/` and is never a source-controlled file. The generation task always reruns, so values never enter the toolchain's up-to-date state.

## Commands

```bash
# Show only configured/missing and the source; never values.
./kotlin do secretsStatus

# Persist supported environment variables into ignored secrets.properties.
./kotlin do importSecretsFromEnvironment

# Strict demo check; intentionally not attached to normal builds.
./kotlin do verifyEnvironmentVariables
```

The import uses a temporary file, replacement move and owner-only permissions when the filesystem supports POSIX permissions.

## GitHub Actions

The CI workflow maps non-sensitive `${{ vars.* }}` values and sensitive `${{ secrets.* }}` values into the same environment-variable contract. Missing credentials do not break public-API builds or pull requests from forks.

Create the public repository variable with:

```bash
gh variable set RICK_AND_MORTY_BASE_URL --body "https://rickandmortyapi.com/api/"
```

Use `gh secret set NAME` for sensitive values so the CLI prompts for the value rather than putting it in shell history. Workflow references do not create repository variables or secrets by themselves.

## Important limitation

Android and iOS apps run on user-controlled devices. Any value compiled into Kotlin, an APK, an Apple framework, resources, native code or an obfuscation layer can eventually be extracted. This pattern prevents accidental Git and log exposure; it does not turn a client-side value into a true secret.

Long-lived private keys, service-account credentials and OAuth client secrets must stay on a trusted backend. Mobile clients should receive short-lived, scoped tokens after authentication and use platform-backed storage only for protecting tokens at rest.
