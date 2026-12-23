"""Every known way around the layer rules, each on an installed throwaway project, plus the code that must keep passing."""
import json
import os
import subprocess
import sys
import unittest

from test_install import INSTALL, InstallCase

DATA = "com.acme.data.UserApi"
SCREEN = "presentation/src/com/acme/presentation/Bad.kt"
HEADER = "package com.acme.presentation\n\n"


class InstalledCase(InstallCase):
    def setUp(self):
        super().setUp()
        self.toolchain_project()
        self.assertEqual(self.install().returncode, 0)

    def assertBroken(self, *expected):
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stdout)

    def assertClean(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class SourceBypassTest(InstalledCase):
    def test_hidden_references_are_found(self):
        cases = {
            "qualified name": (f"{HEADER}class Bad(val api: {DATA})\n", 3),
            "qualified name over several lines": (f"{HEADER}val api = com.acme\n    .data\n    .UserApi()\n", 3),
            "string template": (HEADER + 'val text = "x ${' + DATA + '()} y"\n', 3),
            "raw string template": (HEADER + 'val text = """\n${' + DATA + '()}\n"""\n', 4),
            "annotation over several lines": (f"@file:OptIn(\n    Foo::class,\n)\n\n{HEADER}import {DATA}\n", 7),
            "comment before the import": (f"{HEADER}/* a */ import {DATA}\n", 3),
            "nested comment before the import": (f"{HEADER}/* a /* b */ c */ import {DATA}\n", 3),
            "comment inside the import": (f"{HEADER}import/**/{DATA}\n", 3),
            "two imports in one line": (f"{HEADER}import kotlin.Int; import {DATA}\n", 3),
            "backticks": (f"{HEADER}val api = com.acme.`data`.UserApi()\n", 3),
            "quote in a character": (f"{HEADER}val quote = '\"'\nval api = {DATA}()\n", 4),
        }
        for name, (text, line) in cases.items():
            with self.subTest(name):
                self.write(SCREEN, text)
                self.assertBroken(f"{SCREEN}:{line}: presentation must not", DATA)

    def test_a_source_folder_called_build_is_checked(self):
        self.write("presentation/src/build/Bad.kt", f"{HEADER}import {DATA}\n")
        self.assertBroken("presentation/src/build/Bad.kt:3")

    def test_domain_rejects_network_and_database_apis_of_the_jdk(self):
        for name in ("java.net.URL", "java.sql.Connection", "platform.Foundation.NSURL"):
            with self.subTest(name):
                self.source("domain/src/Bad.kt", "com.acme.domain", name)
                self.assertBroken(name)

    def test_a_package_from_another_layer_is_rejected(self):
        self.source("data/src/Hidden.kt", "com.acme.domain.hidden")
        self.assertBroken("data/src/Hidden.kt:1", "com.acme.domain.hidden")

    def test_a_package_of_no_layer_is_rejected(self):
        self.source("data/src/Hidden.kt", "com.other.hidden")
        self.assertBroken("data/src/Hidden.kt:1", "com.other.hidden")
        self.write("data/src/Hidden.kt", "class Hidden\n")
        self.assertBroken("data/src/Hidden.kt:1", "no package")

    def test_harmless_code_passes(self):
        self.write("domain/src/Fine.kt", '''/* header
import android.os.Bundle
*/
package com.acme.domain.user

import kotlin.math.max

/** See [com.acme.data.UserApi]. */
class Fine(private val android: Device, val platform: Device) {
    // com.acme.data.UserApi
    val name = "com.acme.data.UserApi" + '"' + """ com.acme.data.UserApi "quoted" """
    val local = android.name + platform.name + this.android.name
    fun `works with android os Bundle, see com acme`() = max(1, 2)
    val text = "${name.map { "${it}}" }} android.os.Bundle"
}
''')
        self.write("domain/src/Fine.java", "package com.acme.domain;\n\nclass Fine { String s = \"${com.acme.data.UserApi}\"; }\n")
        self.write("domain/src/Empty.kt", "// nothing here yet\n")
        self.assertClean()


class ModuleBypassTest(InstalledCase):
    def module(self, name, *dependencies, extra=""):
        lines = ["product:", "  type: kmp/lib", "  platforms: [android]", extra, "dependencies:"]
        self.write(f"{name}/module.yaml", "\n".join(lines + [f"  - {d}" for d in dependencies]) + "\n")

    def test_module_dependency_on_a_forbidden_layer(self):
        for dependency in ("//data", "../data", "//data: exported", '"//data"'):
            with self.subTest(dependency):
                self.module("presentation", "//domain", dependency)
                self.assertBroken("presentation/module.yaml", "presentation must not depend on data")

    def test_allowed_dependencies_and_comments_pass(self):
        self.module("presentation", "//domain", "$libs.koin.core # not //data")
        self.module("app", "//data", "//presentation")
        self.assertClean()

    def test_dependency_hidden_in_a_template(self):
        self.write("templates/x.module-template.yaml", "dependencies:\n  - //data\n")
        self.module("presentation", "//domain", extra="apply:\n  - //templates/x.module-template.yaml")
        self.assertBroken("presentation must not depend on data")

    def test_new_module_must_be_declared(self):
        self.write("project.yaml", (self.root / "project.yaml").read_text() + "  - network\n")
        self.module("network", "//data")
        self.source("network/src/Client.kt", "com.acme.network", DATA)
        self.assertBroken("network: belongs to no layer")
        self.install()
        self.assertBroken("network: belongs to no layer")

    def test_sources_outside_every_module_must_be_declared(self):
        self.source("extra/src/Client.kt", "com.acme.extra")
        self.assertBroken("extra/src/Client.kt:1: belongs to no layer")

    def test_dependency_through_a_module_without_layer(self):
        config_file = self.root / ".clean-architecture/layers.json"
        config = json.loads(config_file.read_text())
        config["outside"].append("bridge")
        config_file.write_text(json.dumps(config))
        self.write("project.yaml", (self.root / "project.yaml").read_text() + "  - bridge\n")
        self.module("bridge", "//data")
        self.module("presentation", "//domain", "//bridge")
        self.assertBroken("presentation must not depend on data (through bridge)")


class GradleModuleTest(InstallCase):
    def test_gradle_dependencies(self):
        self.gradle_project()
        self.install()
        self.assertEqual(self.check().returncode, 0, self.check().stdout)
        for line in ('implementation(project(":core:data"))', 'implementation(project(path = ":core:data"))',
                     "api(projects.core.data)", "implementation project(':core:data')"):
            with self.subTest(line):
                self.write("feature/ui/build.gradle.kts", f"dependencies {{\n    {line}\n}}\n")
                result = self.check()
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("feature/ui/build.gradle.kts:2: presentation must not depend on data", result.stdout)
        self.write("feature/ui/build.gradle.kts", 'dependencies {\n    // project(":core:data")\n    api(project(":core:domain"))\n}\n')
        self.assertEqual(self.check().returncode, 0, self.check().stdout)

    def test_includes_over_several_lines(self):
        self.gradle_project()
        self.write("settings.gradle.kts", 'include(\n    ":app",\n    ":core:domain",\n    ":core:data",\n    ":feature:ui",\n)\n')
        self.install()
        config = json.loads((self.root / ".clean-architecture/layers.json").read_text())
        self.assertEqual(config["layers"]["data"]["paths"], ["core/data"])
        self.assertEqual(config["outside"], ["app"])


class RuleTamperingTest(InstalledCase):
    def edit_rules(self, change):
        file = self.root / ".clean-architecture/layers.json"
        config = json.loads(file.read_text())
        change(config)
        file.write_text(json.dumps(config))

    def test_loosened_rules_fail_the_install_check(self):
        original = (self.root / ".clean-architecture/layers.json").read_text()
        changes = {
            "no rules": lambda c: c.update(rules={}),
            "one layer allowed": lambda c: c["rules"]["presentation"].update(forbidLayers=[]),
            "one package allowed": lambda c: c["rules"]["domain"]["forbidPackages"].remove("android"),
            "layer removed": lambda c: (c["layers"].pop("data"), c["rules"].pop("data"),
                                        c["rules"]["presentation"].update(forbidLayers=[]),
                                        c["rules"]["domain"].update(forbidLayers=["presentation"])),
            "undeclared modules allowed": lambda c: c.pop("outside"),
        }
        for name, change in changes.items():
            with self.subTest(name):
                (self.root / ".clean-architecture/layers.json").write_text(original)
                self.edit_rules(change)
                result = self.install("--check")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("looser", result.stdout)

    def test_stricter_rules_pass_the_install_check(self):
        self.edit_rules(lambda c: c["rules"]["domain"]["forbidPackages"].append("java.io"))
        self.assertEqual(self.install("--check").returncode, 0)

    def test_replaced_checker_fails_the_install_check(self):
        self.write(".clean-architecture/check_layers.py", "print('Layer rules passed')\n")
        result = self.install("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("changed by hand", result.stdout)

    def test_missing_hooks_fail_the_install_check(self):
        for file in (".claude/settings.json", ".codex/hooks.json"):
            with self.subTest(file):
                original = (self.root / file).read_text()
                self.write(file, "{}\n")
                self.assertIn(f"{file}: the layer hooks are missing", self.install("--check").stdout)
                self.write(file, original)
        self.assertEqual(self.install("--check").returncode, 0)


class HookTest(InstalledCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                 "commit", "-qm", "start")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def hook(self, event, tool=None, codex=False, cwd=None, **data):
        payload = {"hook_event_name": event, "cwd": str(cwd or self.root), "tool_name": tool,
                   "tool_input": data.pop("tool_input", {}), **data}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        return subprocess.run([sys.executable, str(self.root / ".clean-architecture/hook_check.py"),
                               *(["--codex"] if codex else [])],
                              input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=self.root)

    def decision(self, result):
        return json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] if result.stdout else None

    def test_codex_patches_are_checked_after_the_edit(self):
        self.write(SCREEN, f"{HEADER}import {DATA}\n")
        patch = f"*** Begin Patch\n*** Add File: {SCREEN}\n+x\n*** End Patch\n"
        result = self.hook("PostToolUse", "apply_patch", codex=True, tool_input={"command": patch})
        self.assertEqual(result.returncode, 2)
        self.assertIn(f"{SCREEN}:3", result.stderr)
        result = self.hook("PostToolUse", "apply_patch", codex=True, cwd=self.root / "presentation",
                           tool_input={"command": patch.replace("presentation/src", "src")})
        self.assertEqual(result.returncode, 2, "paths are relative to the session folder")

    def test_module_files_are_checked_after_the_edit(self):
        self.write("presentation/module.yaml", "dependencies:\n  - //data\n")
        result = self.hook("PostToolUse", "Edit", tool_input={"file_path": str(self.root / "presentation/module.yaml")})
        self.assertEqual(result.returncode, 2)

    def test_changing_the_rules_needs_the_user(self):
        for file in (".clean-architecture/layers.json", ".clean-architecture/check_layers.py",
                     ".claude/settings.json", ".codex/hooks.json"):
            with self.subTest(file):
                edit = self.hook("PreToolUse", "Write", tool_input={"file_path": str(self.root / file)})
                self.assertEqual(self.decision(edit), "ask")
                patch = self.hook("PreToolUse", "apply_patch", codex=True,
                                  tool_input={"command": f"*** Begin Patch\n*** Delete File: {file}\n*** End Patch"})
                self.assertEqual(self.decision(patch), "deny")

    def test_shell_commands_that_write_the_rules_need_the_user(self):
        rules = ".clean-architecture/layers.json"
        for command in (f"echo '{{}}' > {rules}", f"sed -i '' s/a/b/ {rules}", f"rm -rf .clean-architecture",
                        f"cat x | tee {rules}", f"cp /tmp/x '{rules}'", f"git checkout HEAD~3 -- {rules}"):
            with self.subTest(command):
                self.assertEqual(self.decision(self.hook("PreToolUse", "Bash", tool_input={"command": command})), "ask")
        for command in ("python3 .clean-architecture/check_layers.py > /tmp/out.txt", f"cat {rules}",
                        "git add .clean-architecture", "rm -rf build", "ls"):
            with self.subTest(command):
                self.assertIsNone(self.decision(self.hook("PreToolUse", "Bash", tool_input={"command": command})))

    def test_ordinary_edits_are_not_interrupted(self):
        for file in (SCREEN, "README.md", ".clean-architecture/proposed/AGENTS.md"):
            result = self.hook("PreToolUse", "Write", tool_input={"file_path": str(self.root / file)})
            self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_stop_catches_what_the_shell_wrote_once(self):
        self.assertEqual(self.hook("Stop").stdout, "")
        self.write(SCREEN, f"{HEADER}import {DATA}\n")
        result = json.loads(self.hook("Stop").stdout)
        self.assertEqual(result["decision"], "block")
        self.assertIn(f"{SCREEN}:3", result["reason"])
        self.assertEqual(self.hook("Stop", stop_hook_active=True).stdout, "")

    def test_stop_catches_loosened_rules(self):
        file = self.root / ".clean-architecture/layers.json"
        config = json.loads(file.read_text())
        config["rules"] = {}
        file.write_text(json.dumps(config))
        self.assertIn("looser", json.loads(self.hook("Stop").stdout)["reason"])
        file.unlink()
        self.assertIn("layers.json", json.loads(self.hook("Stop").stdout)["reason"])

    def test_stop_ignores_violations_that_were_already_committed(self):
        self.write(SCREEN, f"{HEADER}import {DATA}\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                 "commit", "-qm", "legacy")
        self.assertEqual(self.hook("Stop").stdout, "")

    def test_codex_gets_hooks_and_skills(self):
        hooks = json.loads((self.root / ".codex/hooks.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), ["PostToolUse", "PreToolUse", "Stop"])
        for skill in ("new-feature", "verify-on-device"):
            self.assertTrue((self.root / f".agents/skills/{skill}/SKILL.md").is_file())


class LetterCaseTest(InstalledCase):
    """macOS and Windows open the same file whatever the letter case, so the hook must see it too."""

    def hook(self, event, tool, **data):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        return subprocess.run([sys.executable, str(self.root / ".clean-architecture/hook_check.py")], env=env,
                              input=json.dumps({"hook_event_name": event, "tool_name": tool, "cwd": str(self.root),
                                                "tool_input": data}), capture_output=True, text=True)

    def test_rules_are_protected_in_any_case(self):
        for name in (".Clean-Architecture/layers.json", ".CLEAN-ARCHITECTURE/check_layers.py",
                     ".claude/Settings.json", ".Codex/Hooks.json"):
            with self.subTest(name):
                self.assertIn('"ask"', self.hook("PreToolUse", "Write", file_path=str(self.root / name)).stdout)
                self.assertIn('"ask"', self.hook("PreToolUse", "Bash", command=f"echo x > {name}").stdout)

    def test_the_project_folder_in_another_case(self):
        other = self.root.with_name("PROJECT")
        if not other.exists():
            self.skipTest("this disk tells letter case apart")
        rules = other / ".clean-architecture/layers.json"
        self.assertIn('"ask"', self.hook("PreToolUse", "Write", file_path=str(rules)).stdout)
        self.write(SCREEN, f"{HEADER}import {DATA}\n")
        for file in (other / SCREEN, self.root / SCREEN.replace("presentation/src", "Presentation/SRC")):
            result = self.hook("PostToolUse", "Write", file_path=str(file))
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn(DATA, result.stderr)

    def test_other_files_do_not_ask(self):
        for name in ("Settings.json", "docs/Clean-Architecture.md", SCREEN):
            self.assertEqual(self.hook("PreToolUse", "Write", file_path=str(self.root / name)).stdout, "")


if __name__ == "__main__":
    unittest.main()
