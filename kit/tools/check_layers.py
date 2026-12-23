#!/usr/bin/env python3
"""Fail when a layer uses something it must not.

Reads the layers and their rules from a JSON file and checks the code itself, not the build output, so
it works the same with the Kotlin Toolchain or Gradle, locally, in CI and in agent hooks:

- every import and every fully qualified name in Kotlin and Java files, wherever it is written;
- the package each file declares, which must belong to its layer;
- the dependencies between modules, also through modules without a layer;
- modules and sources that belong to no layer and are not listed in "outside".

It cannot see reflection, or dependencies that a Gradle convention plugin adds.

    python3 .clean-architecture/check_layers.py [--config FILE] [--files A.kt B.kt]

Exit codes: 0 no violations, 1 violations found, 2 configuration error.

Configuration (default .clean-architecture/layers.json):

    {
      "layers": {
        "domain": {"paths": ["domain"], "packages": ["com.example.domain"]}
      },
      "outside": ["app"],
      "rules": {
        "domain": {
          "forbidLayers": ["data"],
          "forbidPackages": ["android", "io.ktor"],
          "why": "Shown with every violation, so the fix is obvious."
        }
      }
    }

"outside" lists the modules that belong to no layer on purpose, such as the composition root. Without
that key, undeclared modules are not reported.

Paths are relative to the current directory. When paths of two layers overlap, a file belongs to
the layer with the most specific path, so layers can also be packages inside a single module.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

DEFAULT_CONFIG = ".clean-architecture/layers.json"
SOURCES = {".kt", ".java"}
SKIPPED_DIRS = {"build", ".gradle", ".kotlin", ".idea", ".git", "node_modules", ".clean-architecture"}
GRADLE_FILES = ("build.gradle.kts", "build.gradle")
SETTINGS_FILES = ("settings.gradle.kts", "settings.gradle")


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
    outside = config.get("outside")
    if outside is not None and not (isinstance(outside, list) and all(isinstance(p, str) for p in outside)):
        raise ConfigError("'outside' must be a list of paths")
    return layers, rules, outside


def skipped(parts):
    """Whether a folder is generated or not code. Inside src, "build" is an ordinary package name."""
    for part in parts:
        if part == "src" or part.startswith("src@"):
            return False
        if part in SKIPPED_DIRS:
            return True
    return False


def is_source(file):
    return file.suffix in SOURCES and not skipped(file.parts[:-1])


def under(file, base):
    base_parts = Path(base).parts
    return file.parts[:len(base_parts)] == base_parts


def read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def layer_of(file, layers):
    """The layer whose path contains the file most specifically, or None."""
    best, depth = None, -1
    for name, layer in layers.items():
        for base in layer["paths"]:
            base_parts = Path(base).parts
            if file.parts[:len(base_parts)] == base_parts and len(base_parts) > depth:
                best, depth = name, len(base_parts)
    return best


def all_sources(root="."):
    for folder, folders, names in os.walk(root):
        parts = Path(folder).relative_to(root).parts
        folders[:] = [f for f in folders if not skipped(parts + (f,))]
        for name in names:
            if Path(name).suffix in SOURCES:
                yield Path(*parts, name)


def source_files(layers):
    """The sources of each layer; those of no layer are under None."""
    files = {}
    for file in all_sources():
        files.setdefault(layer_of(file, layers), []).append(file)
    empty = [name for name in layers if not files.get(name)]
    if empty:
        raise ConfigError("no Kotlin or Java sources in layer(s): " + ", ".join(empty))
    return {name: sorted(found) for name, found in files.items()}


# Reading code ------------------------------------------------------------------------------------

SPECIAL = re.compile(r"""//|/\*|\"{3}|["'`{}]""")
CHARACTER = re.compile(r"'(?:\\u[0-9a-fA-F]{4}|\\.|[^'\\\n])'")
QUOTED = re.compile(r"'[^'\n]*'")


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def end_of_comment(text, start, nested):
    depth = 0
    for mark in re.finditer(r"/\*|\*/", text[start:]):
        if mark.group() == "*/":
            depth -= 1
        elif nested or depth == 0:
            depth += 1
        if depth == 0:
            return start + mark.end()
    return len(text)


def end_of_string(text, i, quote, templates):
    """(end, whether it stopped at a template) of the string whose contents start at i."""
    pattern = r'"{3,}' if quote == '"""' else r'\\.|"|\n'
    for mark in re.compile(pattern + (r"|\$\{" if templates else ""), re.DOTALL).finditer(text, i):
        if mark.group() == "${":
            return mark.end(), True
        if mark.group()[0] != "\\":
            return mark.end(), False
    return len(text), False


def code_only(text, kotlin=True, keep_strings=False):
    """The text with comments and strings blanked out, except the code inside string templates.

    Offsets and line numbers stay the same.
    """
    out, i, open_strings = [], 0, []  # open_strings: [quote, open braces] of each template being read
    while True:
        mark = SPECIAL.search(text, i)
        if not mark:
            return "".join(out) + text[i:]
        out.append(text[i:mark.start()])
        i, token = mark.start(), mark.group()
        quote = None
        if token == "//":
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            out.append(blank(text[i:end]))
        elif token == "/*":
            end = end_of_comment(text, i, nested=kotlin)
            out.append(blank(text[i:end]))
        elif token == "'":
            literal = (QUOTED if keep_strings else CHARACTER).match(text, i)
            end = literal.end() if literal else i + 1
            out.append(text[i:end] if keep_strings else blank(text[i:end]))
        elif token == "`":
            name = re.compile(r"`([^`\n]*)`").match(text, i)
            end = name.end() if name else i + 1
            simple = name and re.fullmatch(r"\w+", name.group(1))
            out.append(f" {name.group(1)} " if simple else "_" * (end - i))
        elif token in "{}":
            end = i + 1
            if open_strings and token == "}" and open_strings[-1][1] == 0:
                quote = open_strings.pop()[0]
                out.append(" ")
            else:
                if open_strings:
                    open_strings[-1][1] += 1 if token == "{" else -1
                out.append(token)
        else:
            quote, end = token, i + len(token)
            out.append(token if keep_strings else blank(token))
        i = end
        if quote:
            end, template = end_of_string(text, i, quote, templates=kotlin and not keep_strings)
            out.append(text[i:end] if keep_strings else blank(text[i:end]))
            if template:
                open_strings.append([quote, 0])
            i = end


NAME = r"[^\W\d]\w*(?:\s*\.\s*\w+)*"
IMPORT = re.compile(r"(?:^|;)[^\S\n]*import\s+(?:static\s+)?(" + NAME + r"(?:\s*\.\s*\*)?)", re.MULTILINE)
PACKAGE = re.compile(r"(?:^|;)[^\S\n]*package\s+(" + NAME + ")", re.MULTILINE)
QUALIFIED = re.compile(r"(?<![\w.])[^\W\d]\w*(?:\s*\.\s*\w+)+")


def code_of(file):
    return code_only(read(file), kotlin=file.suffix == ".kt")


def line_at(text, offset):
    return text.count("\n", 0, offset) + 1


def declared_package(code):
    """(line, package) of a file, or None."""
    found = PACKAGE.search(code)
    return (line_at(code, found.start(1)), re.sub(r"\s", "", found.group(1))) if found else None


def references(code):
    """Yield (line, name, whether it is an import) for every dotted name of the file."""
    imports, packages = list(IMPORT.finditer(code)), list(PACKAGE.finditer(code))
    for found in imports:
        yield line_at(code, found.start(1)), re.sub(r"\s", "", found.group(1)), True
    seen = {found.start(1) for found in imports + packages}
    for found in QUALIFIED.finditer(code):
        if found.start() not in seen:
            yield line_at(code, found.start()), re.sub(r"\s", "", found.group()), False


def within(name, package):
    return name == package or name.startswith(package + ".")


def uses(name, package, is_import):
    """Whether a name comes from a package. Outside imports, `android.name` may be a local variable."""
    if not within(name, package):
        return False
    return is_import or "." in package or any(part[0].isupper() for part in name.split(".")[1:])


def package_violation(file, layer, layers, code):
    if not code.strip():
        return None
    line, package = declared_package(code) or (1, None)
    if package is None:
        return f"{file.as_posix()}:1: declares no package, so the rules of {layer} cannot follow it."

    def match(name):
        return max([len(p) for p in layers[name]["packages"] if within(package, p)], default=0)

    if match(layer) and match(layer) >= max(match(other) for other in layers):
        return None
    return (f"{file.as_posix()}:{line}: package {package} does not belong to {layer} "
            f"({', '.join(layers[layer]['packages'])}). Move the file or fix its package.")


def file_violations(file, layer, layers, rule):
    code = code_of(file)
    wrong_package = package_violation(file, layer, layers, code)
    if wrong_package:
        yield wrong_package
    why = (" " + rule["why"]) if rule.get("why") else ""
    reported = set()
    for number, name, is_import in references(code):
        if (number, name) in reported:
            continue
        reported.add((number, name))
        where = f"{file.as_posix()}:{number}: {layer} must not {'import' if is_import else 'use'}"
        for target in rule.get("forbidLayers", []):
            if any(uses(name, package, is_import) for package in layers[target]["packages"]):
                yield f"{where} {target} ({name}).{why}"
        for package in rule.get("forbidPackages", []):
            if uses(name, package, is_import):
                yield f"{where} {name} (forbidden: {package}).{why}"


# Modules -----------------------------------------------------------------------------------------

def without_yaml_comments(text):
    return re.sub(r"(^|\s)#.*", r"\1", text)


def toolchain_modules(root="."):
    root, modules, listing = Path(root), [], False
    for line in without_yaml_comments(read(root / "project.yaml")).splitlines():
        if re.match(r"\S", line) and not line.startswith("-"):
            listing = line.startswith("modules:")
        item = re.match(r"\s*-\s*['\"]?([^'\"\s]+)", line)
        if listing and item:
            name = re.sub(r"^(\./|//)", "", item.group(1)).rstrip("/")
            found = sorted(root.glob(name)) if "*" in name else [root / name]
            modules += [m.relative_to(root).as_posix() for m in found if (m / "module.yaml").is_file()]
    return modules


def gradle_modules(root="."):
    root, modules = Path(root), []
    text = "\n".join(code_only(read(root / f), keep_strings=True) for f in SETTINGS_FILES)
    for in_call, in_line in re.findall(r"\binclude\b\s*(?:\(([^)]*)\)|((?:[^\n,]*,\s*)*[^\n]*))", text):
        for name in re.findall(r"['\"]([^'\"]+)['\"]", in_call or in_line):
            path = name.strip(":").replace(":", "/")
            if path and (root / path).is_dir():
                modules.append(path)
    return modules


def project_modules():
    return toolchain_modules() if Path("project.yaml").is_file() else gradle_modules()


def is_build_file(file):
    return (file.name in GRADLE_FILES + SETTINGS_FILES + ("module.yaml", "project.yaml")
            or file.name.endswith(".module-template.yaml"))


def toolchain_dependencies(file, modules, seen=()):
    """Yield (line, module) for each local module a module.yaml or one of its templates names."""
    for number, line in enumerate(without_yaml_comments(read(file)).splitlines(), 1):
        for path in re.findall(r"(?<![\w:/.])((?://|\.\.?/)[\w./-]*)", line):
            base = Path(".") if path.startswith("//") else file.parent
            target = Path(os.path.normpath(base / path.lstrip("/") if path.startswith("//") else base / path))
            if target.as_posix() in modules:
                yield number, target.as_posix()
            elif target.suffix == ".yaml" and target not in seen and target.is_file():
                for _, module in toolchain_dependencies(target, modules, (*seen, target)):
                    yield number, module


def gradle_dependencies(file, modules):
    accessors = {re.sub(r"[-_](\w)", lambda m: m.group(1).upper(), m.replace("/", ".")): m for m in modules}
    code = code_only(read(file), keep_strings=True)
    for found in re.finditer(r"\bproject\s*\(?[^)\n]*?['\"]:([^'\"]+)['\"]|\bprojects((?:\s*\.\s*\w+)+)", code):
        if found.group(1):
            module = found.group(1).replace(":", "/")
        else:
            module = accessors.get(re.sub(r"\s", "", found.group(2))[1:])
        if module in modules:
            yield line_at(code, found.start()), module


def dependencies(modules):
    """{module: [(build file, line, module it depends on)]}"""
    graph = {}
    for module in modules:
        graph[module] = []
        toolchain = Path(module, "module.yaml")
        if toolchain.is_file():
            graph[module] += [(toolchain, *d) for d in toolchain_dependencies(toolchain, modules)]
        for name in GRADLE_FILES:
            graph[module] += [(Path(module, name), *d) for d in gradle_dependencies(Path(module, name), modules)]
    return graph


def undeclared(path):
    return (f"{path}: belongs to no layer. Move it into one, or ask the user to add it to a layer or to "
            '"outside" in layers.json.')


def module_violations(layers, rules, outside):
    modules = project_modules()
    layer = {m: layer_of(Path(m), layers) for m in modules}
    if outside is not None:
        declared = {Path(p).as_posix() for p in outside}
        for module in modules:
            if not layer[module] and module not in declared:
                yield undeclared(module)
    graph = dependencies(modules)
    for module in modules:
        rule = rules.get(layer[module], {})
        why = (" " + rule["why"]) if rule.get("why") else ""
        for file, line, first in graph[module]:
            pending, seen = [(first, [])], set()
            while pending:
                target, path = pending.pop()
                if target in seen:
                    continue
                seen.add(target)
                if layer[target] in rule.get("forbidLayers", []):
                    through = f" (through {', '.join(path)})" if path else ""
                    yield (f"{file.as_posix()}:{line}: {layer[module]} must not depend on "
                           f"{layer[target]}{through}.{why}")
                elif not layer[target]:
                    pending += [(t, path + [target]) for _, _, t in graph[target]]


def outside_violation(file, outside):
    if outside is None or any(under(file, base) for base in outside):
        return []
    return [undeclared(f"{file.as_posix()}:1")]


def loosened(old, new):
    """What a configuration allows that an earlier one did not. Both are the parsed JSON."""
    found = []
    old_layers, new_layers = old.get("layers") or {}, new.get("layers") or {}
    for name, layer in old_layers.items():
        if name not in new_layers:
            found.append(f"layer '{name}' was removed")
            continue
        for path in layer["paths"]:
            if not any(under(Path(path), p) for p in new_layers[name].get("paths", [])):
                found.append(f"'{path}' is no longer part of {name}")
        for package in layer["packages"]:
            if not any(within(package, p) for p in new_layers[name].get("packages", [])):
                found.append(f"package {package} is no longer part of {name}")
    for name, rule in (old.get("rules") or {}).items():
        now = (new.get("rules") or {}).get(name, {})
        for target in rule.get("forbidLayers", []):
            if target not in now.get("forbidLayers", []):
                found.append(f"{name} may use {target}")
        for package in rule.get("forbidPackages", []):
            if not any(within(package, p) for p in now.get("forbidPackages", [])):
                found.append(f"{name} may use {package}")
    if old.get("outside") is not None:
        if new.get("outside") is None:
            found.append("modules without a layer are no longer reported")
        else:
            found += [f"'{p}' was added to outside" for p in new["outside"] if p not in old["outside"]]
    return found


def violations(layers, rules, outside, files):
    yield from module_violations(layers, rules, outside)
    for file in files.get(None, []):
        yield from outside_violation(file, outside)
    for layer in layers:
        for file in files.get(layer, []):
            yield from file_violations(file, layer, layers, rules.get(layer, {}))


def check_files(paths, layers, rules, outside=None):
    """Violations in the given files only, for editor hooks. A build file checks every module."""
    found, build_changed = [], False
    for raw in paths:
        file = Path(raw)
        if file.is_absolute():
            try:
                file = file.resolve().relative_to(Path.cwd().resolve())
            except ValueError:
                continue
        if not file.is_file():
            continue
        if is_build_file(file):
            build_changed = True
        elif is_source(file):
            layer = layer_of(file, layers)
            found += file_violations(file, layer, layers, rules.get(layer, {})) if layer \
                else outside_violation(file, outside)
    return (list(module_violations(layers, rules, outside)) if build_changed else []) + found


def plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--files", nargs="*", help="check only these files")
    args = parser.parse_args(argv)
    try:
        layers, rules, outside = load_config(args.config)
        if args.files is not None:
            found, checked = check_files(args.files, layers, rules, outside), plural(len(args.files), "file")
        else:
            files = source_files(layers)
            found = list(violations(layers, rules, outside, files))
            checked = plural(sum(len(f) for name, f in files.items() if name), "file")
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
