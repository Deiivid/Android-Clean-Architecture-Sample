#!/usr/bin/env bash
# The same quality gate as GitHub Actions, runnable locally. CI calls this script, so they cannot drift apart.
#
#   scripts/ci.sh            Android gate, plus the iOS gate on macOS
#   scripts/ci.sh android    Layer rules, Android tests, coverage, Detekt, ktlint, Android Lint and the debug app
#   scripts/ci.sh ios        iOS simulator tests and the unsigned Xcode build (macOS only)
set -euo pipefail

cd "$(dirname "$0")/.."

# Gradle needs the Android SDK. CI runners export ANDROID_HOME; locally fall back to Android Studio's default.
if [[ -z "${ANDROID_HOME:-}" && -z "${ANDROID_SDK_ROOT:-}" && ! -f local.properties ]]; then
  for candidate in "$HOME/Library/Android/sdk" "$HOME/Android/Sdk"; do
    if [[ -d "$candidate" ]]; then
      export ANDROID_HOME="$candidate"
      break
    fi
  done
fi

step() { printf '\n==> %s\n' "$1"; }

android_gate() {
  step "Layer rules"
  python3 -m unittest discover -s kit/tests
  python3 kit/tools/install.py . --check
  python3 .clean-architecture/check_layers.py
  step "Configuration sources (names only, never values)"
  ./gradlew secretsStatus
  step "Android unit tests and coverage"
  ./gradlew testAndroidHostTest :koverVerify
  step "Detekt, ktlint and Android Lint"
  ./gradlew detekt ktlintCheck :app:lintDebug lintAndroidMain
  # The Compose UI tests need a device; compiling them here keeps them from going stale.
  step "Android debug app and UI test compilation"
  ./gradlew :app:assembleDebug :presentation:compileAndroidDeviceTest
}

ios_gate() {
  if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "The iOS gate needs macOS and Xcode." >&2
    return 1
  fi
  step "iOS simulator tests and frameworks"
  ./gradlew iosSimulatorArm64Test :shared:linkDebugFrameworkIosSimulatorArm64 :shared:linkDebugFrameworkIosArm64
  step "Unsigned iOS simulator app"
  xcodebuild -project iosApp/iosApp.xcodeproj -scheme iosApp -configuration Debug -sdk iphonesimulator \
    -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO -quiet build
}

case "${1:-all}" in
  android) android_gate ;;
  ios) ios_gate ;;
  all)
    android_gate
    if [[ "$(uname -s)" == "Darwin" ]]; then ios_gate; else echo "Skipping the iOS gate: it needs macOS."; fi
    ;;
  *)
    echo "Usage: scripts/ci.sh [android|ios|all]" >&2
    exit 2
    ;;
esac

step "Quality gate passed"
