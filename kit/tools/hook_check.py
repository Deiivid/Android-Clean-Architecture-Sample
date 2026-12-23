#!/usr/bin/env python3
"""Claude Code and Codex hook that keeps the layer rules while the agent works.

    PreToolUse    a change to the rules, the checker or the hooks needs the user: Claude Code asks,
                  Codex cannot ask from a hook, so it is denied
    PostToolUse   checks the files just edited and tells the agent what broke (exit 2)
    Stop          checks every uncommitted file, so what the shell wrote is caught too, and compares
                  layers.json with the last commit

Codex runs it with --codex. Projects without .clean-architecture are ignored, so the plugin is harmless
where the kit is not installed. Hooks are a guardrail, not a wall: CI must run check_layers.py too.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layers  # noqa: E402

STATE_DIR = ".clean-architecture"
# In any letter case: macOS and Windows open the same file for .Claude/Settings.json.
PROTECTED = re.compile(r"^(\.clean-architecture(/(?!proposed/).*)?|\.claude/settings(\.local)?\.json|\.codex/(hooks\.json|config\.toml))$", re.IGNORECASE)
PROTECTED_WORD = r"[^\s;|&<>]*(?:\.clean-architecture(?!/proposed)|\.claude/settings[\w.]*json|\.codex/(?:hooks\.json|config\.toml))"
SHELL_WRITE = re.compile(
    r">\s*" + PROTECTED_WORD
    + r"|\b(?:rm|mv|cp|ln|tee|truncate|chmod|patch|sed\s+(?:-\S+\s+)*-i|perl\s+-\S*i|git\s+(?:checkout|restore|rm|mv))\b[^\n;|&]*?"
    + PROTECTED_WORD, re.IGNORECASE)


def find_project(event):
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    return next((p for p in (start, *start.parents) if (p / STATE_DIR).is_dir()), None)


def on_disk(name, folder):
    """The entry of the folder with that name, or with that name in another letter case."""
    try:
        entries = os.listdir(folder)
    except OSError:
        return name
    return name if name in entries else next((e for e in entries if e.casefold() == name.casefold()
                                              and (folder / name).exists()), name)


def project_path(file, project):
    """The file relative to the project, spelled as on disk, or None if it is elsewhere."""
    file = file.resolve()
    for parent in file.parents:
        try:
            if not os.path.samefile(parent, project):
                continue
        except OSError:
            continue
        real = project
        for part in file.relative_to(parent).parts:
            real /= on_disk(part, real)
        return real.relative_to(project)
    return None


def edited_files(event):
    """Absolute paths of the files an edit touches, from a file_path or from a Codex patch."""
    data = event.get("tool_input") or {}
    if data.get("file_path"):
        names = [data["file_path"]]
    elif event.get("tool_name") != "Bash":
        names = re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", str(data.get("command", "")), re.M)
    else:
        names = []
    return [Path(os.path.normpath(Path(event.get("cwd") or ".") / name)) for name in names]


def before_edit(event, project, codex):
    touched = []
    for file in edited_files(event):
        rel = project_path(file, project)
        if rel and PROTECTED.match(rel.as_posix()):
            touched.append(rel.as_posix())
    if event.get("tool_name") == "Bash" and SHELL_WRITE.search(str((event.get("tool_input") or {}).get("command", ""))):
        touched.append("the layer rules or their hooks")
    if not touched:
        return 0
    reason = f"This changes {', '.join(touched)}, which keep the architecture in place. "
    reason += ("Fix the code instead. If the rule itself is wrong, explain why and let the user change it."
               if codex else "Allow it only if you want to change the rules themselves.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny" if codex else "ask",
                                             "permissionDecisionReason": reason}}))
    return 0


def git(*args):
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def uncommitted_files():
    """Changed and new files, or None outside git."""
    changed = git("diff", "--name-only", "--relative", "-z", "HEAD")
    new = git("ls-files", "--others", "--exclude-standard", "-z")
    if changed is None or new is None:
        return None
    return [name for name in (changed + new).split("\0") if name]


def problems(files):
    """Violations in the given files, or in the whole project when files is None."""
    try:
        layers, rules, outside = check_layers.load_config(check_layers.DEFAULT_CONFIG)
        if files is None:
            return list(check_layers.violations(layers, rules, outside, check_layers.source_files(layers)))
        return check_layers.check_files(files, layers, rules, outside)
    except check_layers.ConfigError as error:
        return [f"Layer rules are misconfigured: {error}"]


def before_stop(event):
    if event.get("stop_hook_active"):
        return 0
    committed = git("show", f"HEAD:./{check_layers.DEFAULT_CONFIG}")
    if not committed and not Path(check_layers.DEFAULT_CONFIG).is_file():
        return 0
    found = problems(uncommitted_files())
    try:
        found += [f"{check_layers.DEFAULT_CONFIG} is looser than in the last commit: {change}. "
                  "Restore it unless the user asked for this."
                  for change in check_layers.loosened(json.loads(committed or "{}"),
                                                      json.loads(check_layers.read(check_layers.DEFAULT_CONFIG)))]
    except (ValueError, AttributeError, KeyError, TypeError):
        pass  # an unreadable configuration is already in found
    if found:
        print(json.dumps({"decision": "block", "reason": "\n".join(
            ["The uncommitted changes break the layer rules. Fix them, or tell the user why you cannot:", *found])}))
    return 0


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    project = find_project(event) if isinstance(event, dict) else None
    if not project:
        return 0
    os.chdir(project)
    name = event.get("hook_event_name")
    if name == "PreToolUse":
        return before_edit(event, project, "--codex" in sys.argv)
    if name == "Stop":
        return before_stop(event)
    files = [f for f in (project_path(f, project) for f in edited_files(event)) if f and f.suffix in check_layers.SOURCES or check_layers.is_build_file(f)]
    if not files or not Path(check_layers.DEFAULT_CONFIG).is_file():
        return 0
    found = problems(files)
    if not found:
        return 0
    print("This edit breaks the layer rules. Fix it before going on:", *found, sep="\n", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
