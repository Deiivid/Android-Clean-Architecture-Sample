#!/usr/bin/env python3
"""Install the Android Clean Architecture kit into an Android or Kotlin Multiplatform project.

    python3 kit/tools/install.py [PROJECT] [--plugin] [--dry-run | --check]

It detects the build (Kotlin Toolchain or Gradle), the modules, the domain/data/presentation layers
and the usual commands, then writes:

    AGENTS.md                           rules and commands for any agent (Claude Code, Codex, Cursor)
    CLAUDE.md                           imports AGENTS.md for Claude Code
    .clean-architecture/layers.json     the layer rules, generated from the code
    .clean-architecture/*.py            the layer check, the editor hook and the device helper
    .claude/skills/<name>/SKILL.md      new-feature and verify-on-device (not with --plugin)
    .claude/settings.json               the hooks that keep the rules (not with --plugin)
    .agents/skills/, .codex/hooks.json  the same skills and hooks for Codex

It never overwrites a file it did not write: if one already exists, the kit's version goes to
.clean-architecture/proposed/ and the summary says so. Files it wrote and nobody changed are
updated on the next run; running it twice changes nothing. It writes nothing outside PROJECT,
not even through a link, and nothing at all if PROJECT is not an Android or Kotlin Multiplatform project.

--check writes nothing and exits 1 when a kit file is missing, out of date or changed by hand, when the
rules are looser than the kit's or when the hooks are not connected, for CI.

Exit codes: 0 installed (or up to date), 1 out of date with --check, 2 not an Android/KMP project or a link leads outside it.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layers  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
VERSION = (KIT / "VERSION").read_text().strip()
BADGE = ("[![Clean Architecture: AI-guarded](https://img.shields.io/badge/Clean_Architecture-AI--guarded-7F52FF)]"
         "(https://github.com/Deiivid/Android-Clean-Architecture-Sample)")
STATE_DIR = ".clean-architecture"
MANIFEST = f"{STATE_DIR}/manifest.json"
PLUGIN = "android-clean-architecture"
TOOLS = ("check_layers.py", "hook_check.py", "device.py")
SKILLS = ("new-feature", "verify-on-device")
LAYER_NAMES = {"domain": "domain", "data": "data", "presentation": "presentation", "ui": "presentation"}

FORBIDDEN = {
    "domain": ["android", "androidx", "io.ktor", "retrofit2", "okhttp3", "org.koin", "dagger.hilt",
               "org.jetbrains.compose", "coil3", "coil", "java.net", "java.sql", "javax.net", "platform",
               "app.cash.sqldelight", "com.google.firebase"],
    "data": ["androidx.compose", "org.jetbrains.compose", "coil3", "coil"],
    "presentation": ["io.ktor", "retrofit2", "okhttp3", "androidx.room", "app.cash.sqldelight", "java.sql"],
}
ALLOWED_LAYERS = {"domain": [], "data": ["domain"], "presentation": ["domain"]}
WHY = {
    "domain": "domain is framework-free Kotlin: declare a model or a repository contract here and implement it in data.",
    "data": "data implements domain contracts and knows nothing about the UI.",
    "presentation": "presentation talks to domain use cases only; dependency injection wires the data implementation.",
}


class NotAProject(Exception):
    pass


class UnsafePath(Exception):
    pass


# Detection -------------------------------------------------------------------------------------

read = check_layers.read


def walk(root, base, suffixes):
    for file in check_layers.all_sources(base):
        if file.suffix in suffixes and not check_layers.skipped((base / file).relative_to(root).parts[:-1]):
            yield base / file


def detect(root):
    """Return the facts the templates need, or raise NotAProject."""
    if (root / "project.yaml").is_file() and (root / "kotlin").is_file():
        build, modules = "toolchain", check_layers.toolchain_modules(root)
        build_files = [root / m / "module.yaml" for m in modules]
        is_android = any(re.search(r"android", read(f)) for f in build_files)
        is_kmp = any(re.search(r"kmp/|jvm/|android/", read(f)) for f in build_files)
    elif (root / "settings.gradle.kts").is_file() or (root / "settings.gradle").is_file():
        build, modules = "gradle", check_layers.gradle_modules(root)
        build_files = [root / m / f for m in [""] + modules for f in ("build.gradle.kts", "build.gradle")]
        text = "\n".join(read(f) for f in build_files)
        is_android = bool(re.search(r"com\.android\.|android\s*\{|plugins\.android", text))
        is_kmp = bool(re.search(r"multiplatform", text))
    else:
        raise NotAProject("no project.yaml (Kotlin Toolchain) or settings.gradle(.kts) (Gradle) found")
    if not (is_android or is_kmp):
        raise NotAProject("the build declares no Android or Kotlin Multiplatform module")
    sources = list(walk(root, root, {".kt", ".java"}))
    imports = "\n".join(read(f)[:4000] for f in sources[:400])
    di = "Koin" if "import org.koin" in imports else "Hilt" if "import dagger.hilt" in imports else None
    layers = detect_layers(root, modules)
    return {"build": build, "modules": modules, "android": is_android, "layers": layers, "di": di,
            "outside": outside_layers(root, modules, sources, layers),
            "commands": commands(root, build, modules, is_android)}


def packages_in(root, path):
    found = set()
    for file in walk(root, root / path, {".kt", ".java"}):
        declared = check_layers.declared_package(check_layers.code_of(file))
        if declared:
            found.add(declared[1])
    return found


def common_prefix(packages):
    parts = [p.split(".") for p in packages]
    prefix = []
    for segment in zip(*parts):
        if len(set(segment)) != 1:
            break
        prefix.append(segment[0])
    return ".".join(prefix)


def detect_layers(root, modules):
    """Layers as modules named domain/data/presentation/ui, else as such folders inside the sources."""
    paths = {}
    for module in modules:
        layer = LAYER_NAMES.get(module.split("/")[-1])
        if layer:
            paths.setdefault(layer, []).append(module)
    if not paths:
        for module in modules or ["."]:
            for folder in sorted((root / module).rglob("*")):
                rel = folder.relative_to(root)
                layer = LAYER_NAMES.get(folder.name)
                if layer and folder.is_dir() and "src" in rel.parts and not check_layers.skipped(rel.parts) \
                        and not any(rel.as_posix().startswith(p + "/") for ps in paths.values() for p in ps):
                    paths.setdefault(layer, []).append(rel.as_posix())
    layers = {}
    for layer in ("domain", "data", "presentation"):
        layer_paths = paths.get(layer)
        if not layer_paths:
            continue
        packages = set()
        for path in layer_paths:
            packages |= packages_in(root, path)
        if packages:
            layers[layer] = {"paths": layer_paths, "packages": packages}
    # Prefer one prefix per layer; keep the exact packages if the prefix would swallow another layer.
    for name, layer in layers.items():
        prefix = common_prefix(layer["packages"])
        others = [p for other, o in layers.items() if other != name for p in o["packages"]]
        if prefix and not any(p == prefix or p.startswith(prefix + ".") for p in others):
            layer["packages"] = {prefix}
        layer["packages"] = sorted(p for p in layer["packages"]
                                   if not any(p.startswith(q + ".") for q in layer["packages"]))
    return layers


def outside_layers(root, modules, sources, layers):
    """Modules without a layer, and the top folder of any source outside every module."""
    outside = [m for m in modules if not check_layers.layer_of(Path(m), layers)]
    for file in sources:
        rel = file.relative_to(root)
        if not check_layers.layer_of(rel, layers) and not any(check_layers.under(rel, p) for p in outside):
            outside.append(rel.parts[0] if len(rel.parts) > 1 else ".")
    return sorted(outside)


def commands(root, build, modules, is_android):
    if build == "toolchain":
        return {"test": "./kotlin test", "check": "./kotlin check", "build": "./kotlin build"}
    gradle = "./gradlew" if (root / "gradlew").is_file() else "gradle"
    app = any("com.android.application" in read(root / m / "build.gradle.kts") + read(root / m / "build.gradle")
              or "android.application" in read(root / m / "build.gradle.kts") for m in modules)
    result = {"test": f"{gradle} test", "check": f"{gradle} check"}
    if is_android:
        result["lint"] = f"{gradle} lint"
    result["build"] = f"{gradle} assembleDebug" if app else f"{gradle} build"
    return result


# Rendering -------------------------------------------------------------------------------------

def layers_config(facts, current=None):
    """The rules for the detected layers.

    What the current file already says about layers and "outside" stays: a new module or a package that
    another layer owns must not become legal just by running the installer again.
    """
    current = current or {}
    layers = {name: {"paths": l["paths"], "packages": l["packages"]} for name, l in facts["layers"].items()}
    known = current.get("layers") or {}
    for name in layers:
        if name in known:
            taken = [p for other, l in known.items() if other != name for p in l["packages"]]
            new = [p for p in layers[name]["packages"]
                   if not any(check_layers.within(p, q) or check_layers.within(q, p)
                              for q in taken + known[name]["packages"])]
            layers[name] = {"paths": known[name]["paths"], "packages": known[name]["packages"] + new}
    outside = current.get("outside")
    config = {"layers": layers, "outside": facts["outside"] if outside is None else outside, "rules": {}}
    for name in layers:
        config["rules"][name] = {
            "forbidLayers": [other for other in layers if other != name and other not in ALLOWED_LAYERS[name]],
            "forbidPackages": FORBIDDEN[name],
            "why": WHY[name],
        }
    return config


def current_config(root):
    try:
        config = json.loads(read(root / STATE_DIR / "layers.json"))
        return config if all(l["paths"] and l["packages"] for l in config["layers"].values()) else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def agents_md(facts, plugin):
    layers = facts["layers"]
    lines = [
        "# Agent instructions",
        "",
        f"<!-- Written by the Android Clean Architecture kit {VERSION}. Edit freely: the kit never overwrites your changes. -->",
        "",
        "## Architecture",
        "",
    ]
    if layers:
        roles = {"domain": "pure Kotlin: models, repository contracts and use cases. Depends on nothing.",
                 "data": "implements the domain contracts: network, storage, mappers.",
                 "presentation": "UI state, ViewModels and screens. Talks to domain use cases only."}
        lines += ["Clean Architecture with these layers:", ""]
        for name, layer in layers.items():
            where = ", ".join(f"`{p}`" for p in layer["paths"])
            lines.append(f"- `{name}` ({where}): {roles[name]}")
        lines += ["", "Dependencies point inwards: `presentation → domain ← data`."]
        if facts["di"]:
            lines.append(f"Dependencies are injected by constructor with {facts['di']}; only the composition root knows every layer.")
        lines += ["",
                  "The rule is enforced from the code and the module dependencies: `python3 .clean-architecture/check_layers.py`.",
                  "If it fails, move the code or fix the dependency. Never change `.clean-architecture/`, `.claude/settings.json`",
                  "or `.codex/hooks.json` to make it pass: those need the user. A new module must be added to a layer or to",
                  "`outside` in `layers.json`; ask the user which."]
    else:
        lines += ["No `domain`, `data` or `presentation` layer was found yet. Create them as modules or as packages",
                  "inside `src/`, then run the kit installer again to generate `.clean-architecture/layers.json`."]
    lines += ["", "## Commands", ""]
    labels = {"test": "Tests", "check": "Static checks", "lint": "Android Lint", "build": "Build"}
    for key, command in facts["commands"].items():
        lines.append(f"- {labels[key]}: `{command}`")
    if layers:
        lines.append("- Layer rules: `python3 .clean-architecture/check_layers.py`")
    lines += ["", "Run the narrowest command while working and all of them before handing over.", "",
              "## Workflows", ""]
    if plugin:
        lines += [f"- Adding a feature: `/{PLUGIN}:new-feature`.",
                  f"- Checking acceptance criteria on a device or emulator: `/{PLUGIN}:verify-on-device`."]
    else:
        lines += ["- Adding a feature: follow `.agents/skills/new-feature/SKILL.md`.",
                  "- Checking acceptance criteria on a device or emulator: follow `.agents/skills/verify-on-device/SKILL.md`."]
    return "\n".join(lines) + "\n"


def hook_settings(command, edits):
    def group(matcher=None):
        return [{**({"matcher": matcher} if matcher else {}),
                 "hooks": [{"type": "command", "command": command, "timeout": 60}]}]
    return json.dumps({"hooks": {"PreToolUse": group(f"{edits}|Bash"), "PostToolUse": group(edits),
                                 "Stop": group()}}, indent=2) + "\n"


HOOKS = {
    ".claude/settings.json": hook_settings(f'python3 "$CLAUDE_PROJECT_DIR/{STATE_DIR}/hook_check.py"', "Edit|Write"),
    ".codex/hooks.json": hook_settings(f'python3 "$(git rev-parse --show-toplevel)/{STATE_DIR}/hook_check.py" --codex',
                                       "apply_patch|Edit|Write"),
}


def planned_files(root, facts, plugin):
    files = {"AGENTS.md": agents_md(facts, plugin), "CLAUDE.md": "@AGENTS.md\n"}
    if facts["layers"]:
        files[f"{STATE_DIR}/layers.json"] = json.dumps(layers_config(facts, current_config(root)), indent=2) + "\n"
    for tool in TOOLS:
        files[f"{STATE_DIR}/{tool}"] = (KIT / "tools" / tool).read_text()
    for folder in (".agents",) if plugin else (".agents", ".claude"):
        for skill in SKILLS:
            files[f"{folder}/skills/{skill}/SKILL.md"] = (KIT / "skills" / skill / "SKILL.md").read_text()
    files.update({rel: text for rel, text in HOOKS.items() if not (plugin and rel.startswith(".claude/"))})
    return files


def weakened(root, facts, report):
    """What was changed so that the rules no longer hold, for --check."""
    kept = {rel.split(" ")[0] for action, rel in report if action == "kept"}
    found = [f"{STATE_DIR}/{tool} was changed by hand: restore it with the installer." for tool in TOOLS
             if f"{STATE_DIR}/{tool}" in kept]
    for rel in HOOKS:
        if rel in kept and "hook_check.py" not in read(root / rel):
            found.append(f"{rel}: the layer hooks are missing. Merge them from {STATE_DIR}/proposed/{rel}.")
    if f"{STATE_DIR}/layers.json" in kept:
        now = current_config(root) or {}
        # Modules in "outside" are a decision of the project, not something the kit can judge.
        rules = {**layers_config(facts), "outside": now.get("outside") or []}
        found += [f"{STATE_DIR}/layers.json is looser than the kit's rules: {change}."
                  for change in check_layers.loosened(rules, now)]
    return found


# Writing ---------------------------------------------------------------------------------------

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inside(root, rel):
    """The real path of a project file. A cloned project can carry links that lead out of it."""
    target = (root / rel).resolve()
    if target != root and root not in target.parents:
        raise UnsafePath(f"{rel} is a link that leads outside the project")
    return target


def install(root, plugin=False, dry_run=False):
    root = root.resolve()
    facts = detect(root)
    planned = planned_files(root, facts, plugin)
    for rel in planned:  # every path before the first write, so a refusal leaves nothing half done
        inside(root, rel)
        inside(root, f"{STATE_DIR}/proposed/{rel}")
    manifest_path = inside(root, MANIFEST)
    manifest = json.loads(read(manifest_path) or "{}").get("files", {})
    owned, report = dict(manifest), []
    for rel, content in planned.items():
        target = inside(root, rel)
        want = digest(content)
        if not target.exists():
            action = "created"
        else:
            have = digest(read(target))
            if have == want:
                owned[rel] = want
                report.append(("unchanged", rel))
                continue
            action = "updated" if manifest.get(rel) == have else "kept"
        if action == "kept":
            rel_proposed = f"{STATE_DIR}/proposed/{rel}"
            report.append(("kept", f"{rel} (yours; the kit's version is in {rel_proposed})"))
            target, rel = inside(root, rel_proposed), rel_proposed
        else:
            report.append((action, rel))
            owned[rel] = want
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            if target.suffix == ".py":
                target.chmod(0o755)
    new_manifest = json.dumps({"version": VERSION, "files": dict(sorted(owned.items()))}, indent=2) + "\n"
    if not dry_run and read(manifest_path) != new_manifest:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(new_manifest)
    return facts, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("project", nargs="?", default=".")
    parser.add_argument("--plugin", action="store_true",
                        help="the Claude Code plugin provides the skills and the hook; do not copy them")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="show what would change and write nothing")
    mode.add_argument("--check", action="store_true", help="write nothing; exit 1 if a kit file is missing or stale")
    mode.add_argument("--badge", action="store_true", help="print the README badge in Markdown and exit")
    args = parser.parse_args(argv)
    if args.badge:
        print(BADGE)
        return 0
    args.dry_run = args.dry_run or args.check
    root = Path(args.project)
    if not root.is_dir():
        print(f"install: {root} is not a folder", file=sys.stderr)
        return 2
    try:
        facts, report = install(root, plugin=args.plugin, dry_run=args.dry_run)
    except NotAProject as error:
        print(f"install: not an Android or Kotlin Multiplatform project: {error}. Nothing was written.",
              file=sys.stderr)
        return 2
    except UnsafePath as error:
        print(f"install: {error}. Nothing was written.", file=sys.stderr)
        return 2
    layers = ", ".join(f"{n} ({', '.join(l['paths'])})" for n, l in facts["layers"].items()) or "none found"
    print(f"Android Clean Architecture kit {VERSION}{' (dry run)' if args.dry_run else ''}")
    print(f"Build: {facts['build']}. Layers: {layers}. DI: {facts['di'] or 'not detected'}.")
    for action, rel in report:
        print(f"  {action:9} {rel}")
    if args.check:
        stale = [rel for action, rel in report if action in ("created", "updated")]
        weak = weakened(root, facts, report)
        for line in weak:
            print(f"  {line}")
        if stale:
            print("\nThe kit is out of date: run the installer.")
        elif weak:
            print("\nThe kit is installed but no longer protects the layers.")
        else:
            print("\nThe kit is up to date.")
        return 1 if stale or weak else 0
    if any(action == "kept" for action, _ in report):
        print("\nSome files already existed and were left as they are. Merge the proposals you want by hand.")
    if facts["layers"]:
        print("\nNext: run `python3 .clean-architecture/check_layers.py` and add it to your CI.")
        if not args.dry_run:
            print(f"\nOptional badge for your README:\n{BADGE}")
    else:
        print("\nNo domain/data/presentation layers found: create them and run the installer again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
