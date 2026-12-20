#!/usr/bin/env python3
"""Fail when a layer imports something it must not.

Reads the layers and their rules from a JSON file and checks the import lines of every Kotlin and
Java file under each layer's paths. It does not depend on the build, so it works the same with the
Kotlin Toolchain or Gradle, locally, in CI and in agent hooks.

    python3 .clean-architecture/check_layers.py [--config FILE] [--files A.kt B.kt]

Exit codes: 0 no violations, 1 violations found, 2 configuration error.

Configuration (default .clean-architecture/layers.json):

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

DEFAULT_CONFIG = ".clean-architecture/layers.json"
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


def is_source(file):
    return file.suffix in SOURCES and not SKIPPED_DIRS.intersection(file.parts)


def layer_of(file, layers):
    """The layer whose path contains the file most specifically, or None."""
    best, depth = None, -1
    for name, layer in layers.items():
        for base in layer["paths"]:
            base_parts = Path(base).parts
            if file.parts[:len(base_parts)] == base_parts and len(base_parts) > depth:
                best, depth = name, len(base_parts)
    return best


def source_files(layers):
    files = {}
    for layer in layers.values():
        for base in layer["paths"]:
            for file in Path(base).rglob("*"):
                if is_source(file) and file.is_file():
                    files.setdefault(layer_of(file, layers), set()).add(file)
    empty = [name for name in layers if not files.get(name)]
    if empty:
        raise ConfigError("no Kotlin or Java sources in layer(s): " + ", ".join(empty))
    return {name: sorted(found) for name, found in files.items()}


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


def file_violations(file, layer, layers, rule):
    why = (" " + rule["why"]) if rule.get("why") else ""
    for number, name in imports(file):
        where = f"{file.as_posix()}:{number}: {layer} must not import"
        for target in rule.get("forbidLayers", []):
            if any(within(name, package) for package in layers[target]["packages"]):
                yield f"{where} {target} ({name}).{why}"
        for package in rule.get("forbidPackages", []):
            if within(name, package):
                yield f"{where} {name} (forbidden: {package}).{why}"


def violations(layers, rules, files):
    for layer, rule in rules.items():
        for file in files.get(layer, []):
            yield from file_violations(file, layer, layers, rule)


def check_files(paths, layers, rules):
    """Violations in the given files only, for editor hooks. Files outside every layer are skipped."""
    found = []
    for raw in paths:
        file = Path(raw)
        if file.is_absolute():
            try:
                file = file.resolve().relative_to(Path.cwd().resolve())
            except ValueError:
                continue
        layer = layer_of(file, layers)
        if layer in rules and is_source(file) and file.is_file():
            found += file_violations(file, layer, layers, rules[layer])
    return found


def plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--files", nargs="*", help="check only these files")
    args = parser.parse_args(argv)
    try:
        layers, rules = load_config(args.config)
        if args.files is not None:
            found, checked = check_files(args.files, layers, rules), plural(len(args.files), "file")
        else:
            files = source_files(layers)
            found = list(violations(layers, rules, files))
            checked = plural(sum(len(f) for f in files.values()), "file")
    except ConfigError as error:
        print(f"check_layers: {error}", file=sys.stderr)
        return 2
    for line in found:
        print(line)
    if found:
        print(f"\nLayer rules failed: {plural(len(found), 'violation')} in {checked} checked.")
        return 1
    print(f"Layer rules passed: {checked} checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
