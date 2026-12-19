#!/usr/bin/env bash
# Proves that a fresh copy of the repository builds with nothing but its own files and the documented requirements.
# Copies every tracked and untracked-but-not-ignored file (so local.properties, secrets.properties, build/ and
# caches stay behind) to a temporary folder outside the working tree and runs the CI gate there.
#
#   scripts/verify-clean-copy.sh [android|ios|all]
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
# Not under $TMPDIR: on macOS it lives behind the /var -> /private/var symlink, Xcode reports the /var form and the
# Kotlin Toolchain's Xcode integration then cannot find the iOS module.
parent="${XDG_CACHE_HOME:-$HOME/.cache}/android-clean-architecture"
mkdir -p "$parent"
target="$(cd "$(mktemp -d "$parent/clean-copy.XXXXXX")" && pwd -P)"
trap 'rm -rf "$target"' EXIT

echo "Clean copy: $target"
(cd "$repo" && git ls-files -z --cached --others --exclude-standard) |
  (cd "$repo" && rsync -a --from0 --files-from=- ./ "$target/")

for forbidden in local.properties secrets.properties build; do
  if [[ -e "$target/$forbidden" ]]; then
    echo "The clean copy must not contain $forbidden" >&2
    exit 1
  fi
done

"$target/scripts/ci.sh" "${1:-all}"
