#!/usr/bin/env bash
# The same quality gate as GitHub Actions, runnable locally. CI calls this script, so they cannot drift apart.
#
#   scripts/ci.sh            Android gate, plus the iOS gate on macOS
#   scripts/ci.sh android    Layer rules, Android tests, Detekt, ktlint, Android Lint and the debug app
#   scripts/ci.sh ios        iOS simulator tests and the unsigned Xcode build (macOS only)
set -euo pipefail

cd "$(dirname "$0")/.."

# Android Lint needs the SDK. CI runners export ANDROID_HOME; locally fall back to Android Studio's default.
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
  ./kotlin do secretsStatus
  step "Android unit tests"
  ./kotlin test -p android
  step "Detekt, ktlint and Android Lint"
  ./kotlin check --skip tests
  step "Android debug app"
  ./kotlin build -m app
}

ios_gate() {
  if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "The iOS gate needs macOS and Xcode." >&2
    return 1
  fi
  step "iOS simulator tests"
  ./kotlin test -p iosSimulatorArm64
  step "Unsigned iOS simulator app"
  xcodebuild -project iosApp/module.xcodeproj -scheme app -configuration Debug -sdk iphonesimulator \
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
