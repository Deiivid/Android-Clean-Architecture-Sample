#!/usr/bin/env python3
"""Claude Code PostToolUse hook: check the layer rules of the file Claude just edited.

Reads the hook event from stdin. When the edited file is Kotlin or Java inside a layer and breaks a
rule, prints the violations to stderr and exits 2, so Claude sees them and fixes the import right
away. Otherwise it says nothing and exits 0. Projects without .clean-architecture/layers.json are
ignored, so the plugin is harmless where the kit is not installed.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layers  # noqa: E402


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    file = (event.get("tool_input") or {}).get("file_path")
    project = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
    if not file or not project or Path(file).suffix not in check_layers.SOURCES:
        return 0
    project = Path(project)
    if not (project / check_layers.DEFAULT_CONFIG).is_file():
        return 0
    os.chdir(project)
    try:
        layers, rules = check_layers.load_config(check_layers.DEFAULT_CONFIG)
    except check_layers.ConfigError as error:
        print(f"Layer rules are misconfigured: {error}", file=sys.stderr)
        return 1
    found = check_layers.check_files([file], layers, rules)
    if not found:
        return 0
    print("This edit breaks the layer rules. Fix it before going on:", file=sys.stderr)
    for line in found:
        print(line, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
