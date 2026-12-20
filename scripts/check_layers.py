#!/usr/bin/env python3
"""Fail when a layer imports something it must not.

Reads the layers and their rules from a JSON file (default: config/layers.json) and checks the
import lines of every Kotlin and Java file under each layer's paths. It does not depend on the
build, so it works the same with the Kotlin Toolchain or Gradle, locally, in CI and in agent hooks.

    python3 scripts/check_layers.py [--config config/layers.json]

Exit codes: 0 no violations, 1 violations found, 2 configuration error.

Configuration:

    {
      "layers": {
        "domain": {"paths": ["domain"], "packages": ["com.example.domain"]}
      },
      "rules": {
        "domain": {
          "forbidLayers": ["data"],
          "forbidPackages": ["android", "io.ktor"],
          "why": "Shown with every violation, so the fix is obvious."
        }
      }
    }

Paths are relative to the current directory. When paths of two layers overlap, a file belongs to
the layer with the most specific path, so layers can also be packages inside a single module.
"""
import argparse
import json
import sys
from pathlib import Path

SOURCES = {".kt", ".java"}
SKIPPED_DIRS = {"build", ".gradle", ".kotlin", ".idea", ".git"}


class ConfigError(Exception):
    pass


def load_config(path):
    try:
        config = json.loads(Path(path).read_text())
    except FileNotFoundError:
        raise ConfigError(f"configuration not found: {path}")
    except json.JSONDecodeError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}")
    layers, rules = config.get("layers") or {}, config.get("rules") or {}
    if not layers:
        raise ConfigError("no layers declared")
    for name, layer in layers.items():
        if not layer.get("paths") or not layer.get("packages"):
            raise ConfigError(f"layer '{name}' needs 'paths' and 'packages'")
        for path in layer["paths"]:
            if not Path(path).is_dir():
                raise ConfigError(f"layer '{name}': path '{path}' does not exist")
    for name, rule in rules.items():
        if name not in layers:
            raise ConfigError(f"rule for unknown layer '{name}'")
        for target in rule.get("forbidLayers", []):
            if target not in layers:
                raise ConfigError(f"rule '{name}' forbids unknown layer '{target}'")
    return layers, rules


def source_files(layers):
    """Map each source file to the layer whose path contains it most specifically."""
    owner = {}
    for name, layer in layers.items():
        for base in layer["paths"]:
            depth = len(Path(base).parts)
            for file in Path(base).rglob("*"):
                if file.suffix not in SOURCES or SKIPPED_DIRS.intersection(file.parts) or not file.is_file():
                    continue
                if file not in owner or owner[file][1] < depth:
                    owner[file] = (name, depth)
    files = {}
    for file, (name, _) in owner.items():
        files.setdefault(name, []).append(file)
    empty = [name for name in layers if not files.get(name)]
    if empty:
        raise ConfigError("no Kotlin or Java sources in layer(s): " + ", ".join(empty))
    return files


def imports(file):
    """Yield (line number, imported name) from the file header, before the first declaration."""
    in_comment = False
    for number, raw in enumerate(file.read_text(errors="replace").splitlines(), 1):
        line = raw.strip()
        if in_comment:
            in_comment = "*/" not in line
            continue
        if line.startswith("/*"):
            in_comment = "*/" not in line[2:]
            continue
        if not line or line.startswith(("//", "#!", "@file:", "package ")):
            continue
        if not line.startswith("import "):
            return
        name = line[len("import "):].strip()
        if name.startswith("static "):
            name = name[len("static "):]
        name = name.split(" as ")[0].rstrip(";").replace("`", "").strip()
        yield number, name


def within(name, package):
    return name == package or name.startswith(package + ".")


def violations(layers, rules, files):
    for layer, rule in rules.items():
        why = (" " + rule["why"]) if rule.get("why") else ""
        for file in sorted(files.get(layer, [])):
            for number, name in imports(file):
                where = f"{file.as_posix()}:{number}: {layer} must not import"
                for target in rule.get("forbidLayers", []):
                    if any(within(name, package) for package in layers[target]["packages"]):
                        yield f"{where} {target} ({name}).{why}"
                for package in rule.get("forbidPackages", []):
                    if within(name, package):
                        yield f"{where} {name} (forbidden: {package}).{why}"


def plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default="config/layers.json")
    args = parser.parse_args(argv)
    try:
        layers, rules = load_config(args.config)
        files = source_files(layers)
    except ConfigError as error:
        print(f"check_layers: {error}", file=sys.stderr)
        return 2
    found = list(violations(layers, rules, files))
    checked = plural(sum(len(f) for f in files.values()), "file")
    for line in found:
        print(line)
    if found:
        print(f"\nLayer rules failed: {plural(len(found), 'violation')} in {checked} checked.")
        return 1
    print(f"Layer rules passed: {checked} checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
