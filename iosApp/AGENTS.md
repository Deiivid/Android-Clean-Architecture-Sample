# iOS host instructions

This directory is the thin SwiftUI host for the shared Compose application.

- Keep Swift code limited to app lifecycle and hosting `MainViewController`, which starts Koin before the first screen.
- Do not duplicate navigation, screens, data access or business behavior in Swift.
- The Xcode project must stay `module.xcodeproj` with a single app target. Keep the `Build Kotlin` phase (managed by the Kotlin Toolchain), `KOTLIN_CLI_WRAPPER_PATH` in Debug and Release, and User Script Sandboxing disabled.
- Swift sources live in `src/` and import Kotlin code from the `KotlinModules` framework.
- Do not add signing identities, team IDs or credentials to source control.

Validate with `./kotlin build -m iosApp` or an unsigned arm64 simulator build of `module.xcodeproj`.
