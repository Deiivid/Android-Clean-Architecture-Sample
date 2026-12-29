"""Tests for kit/tools/install.py on throwaway Kotlin Toolchain and Gradle projects."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
INSTALL = KIT / "tools" / "install.py"


def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def source(self, path, package, *imports):
        self.write(path, "\n".join([f"package {package}", ""] + [f"import {i}" for i in imports] + ["", "class X", ""]))

    def install(self, *args):
        return subprocess.run([sys.executable, str(INSTALL), str(self.root), *args],
                              capture_output=True, text=True)

    def check(self):
        return subprocess.run([sys.executable, ".clean-architecture/check_layers.py"], cwd=self.root,
                              capture_output=True, text=True)

    def toolchain_project(self):
        self.write("kotlin", "#!/bin/sh\n")
        self.write("project.yaml", "modules:\n  - app\n  - domain\n  - data\n  - presentation\n")
        self.write("app/module.yaml", "product: android/app\n")
        for layer in ("domain", "data", "presentation"):
            self.write(f"{layer}/module.yaml", "product:\n  type: kmp/lib\n  platforms: [android, iosArm64]\n")
        self.source("domain/src/com/acme/domain/user/User.kt", "com.acme.domain.user")
        self.source("domain/src/com/acme/domain/order/Order.kt", "com.acme.domain.order")
        self.source("data/src/com/acme/data/UserApi.kt", "com.acme.data", "io.ktor.client.HttpClient",
                    "org.koin.core.module.Module", "com.acme.domain.user.User")
        self.source("presentation/src/com/acme/presentation/UserScreen.kt", "com.acme.presentation",
                    "androidx.compose.runtime.Composable", "com.acme.domain.user.User")
        self.source("app/src/com/acme/App.kt", "com.acme", "android.app.Application")

    def gradle_project(self):
        self.write("gradlew", "#!/bin/sh\n")
        self.write("settings.gradle.kts", 'rootProject.name = "acme"\n// include(":old")\ninclude(":app", ":core:domain", ":core:data")\ninclude(":feature:ui")\n')
        self.write("app/build.gradle.kts", 'plugins { id("com.android.application") }\nandroid { namespace = "com.acme" }\n')
        for module in ("core/domain", "core/data", "feature/ui"):
            self.write(f"{module}/build.gradle.kts", 'plugins { id("com.android.library") }\n')
        self.source("core/domain/src/main/kotlin/com/acme/domain/User.kt", "com.acme.domain")
        self.source("core/data/src/main/kotlin/com/acme/data/UserRepository.kt", "com.acme.data",
                    "retrofit2.Retrofit", "dagger.hilt.InstallIn", "com.acme.domain.User")
        self.source("feature/ui/src/main/kotlin/com/acme/ui/UserScreen.kt", "com.acme.ui", "com.acme.domain.User")


class InstallTest(InstallCase):
    def test_toolchain_project_gets_rules_skills_and_a_passing_check(self):  # KIT-04
        self.toolchain_project()
        before = {k: v for k, v in snapshot(self.root).items()}
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        for rel in ("AGENTS.md", "CLAUDE.md", ".clean-architecture/layers.json", ".clean-architecture/check_layers.py",
                    ".clean-architecture/hook_check.py", ".clean-architecture/device.py", ".claude/settings.json",
                    ".claude/skills/new-feature/SKILL.md", ".claude/skills/verify-on-device/SKILL.md"):
            self.assertTrue((self.root / rel).is_file(), rel)
        after = snapshot(self.root)
        self.assertEqual({k: after[k] for k in before}, before, "the installer changed a project file")
        self.assertEqual((self.root / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        config = json.loads((self.root / ".clean-architecture/layers.json").read_text())
        self.assertEqual(config["layers"]["domain"], {"paths": ["domain"], "packages": ["com.acme.domain"]})
        self.assertEqual(config["rules"]["presentation"]["forbidLayers"], ["data"])
        agents = (self.root / "AGENTS.md").read_text()
        self.assertIn("`./kotlin test`", agents)
        self.assertIn("Koin", agents)
        self.assertIn("Build: toolchain.", result.stdout)
        check = self.check()
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_gradle_project_with_nested_modules(self):  # KIT-04
        self.gradle_project()
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.root / ".clean-architecture/layers.json").read_text())
        self.assertEqual(config["layers"]["domain"]["paths"], ["core/domain"])
        self.assertEqual(config["layers"]["presentation"]["paths"], ["feature/ui"])
        self.assertNotIn("old", json.dumps(config))
        agents = (self.root / "AGENTS.md").read_text()
        for command in ("./gradlew test", "./gradlew lint", "./gradlew assembleDebug"):
            self.assertIn(command, agents)
        self.assertIn("Hilt", agents)
        self.assertEqual(self.check().returncode, 0)
        self.source("feature/ui/src/main/kotlin/com/acme/ui/Bad.kt", "com.acme.ui", "com.acme.data.UserRepository")
        check = self.check()
        self.assertEqual(check.returncode, 1)
        self.assertIn("presentation must not import data", check.stdout)

    def test_single_module_with_layer_packages(self):  # KIT-04
        self.write("settings.gradle", "include ':app'\n")
        self.write("app/build.gradle", "apply plugin: 'com.android.application'\nandroid { }\n")
        base = "app/src/main/java/com/acme"
        self.source(f"{base}/MainActivity.kt", "com.acme", "android.app.Activity")
        self.source(f"{base}/domain/User.kt", "com.acme.domain")
        self.source(f"{base}/data/Repo.kt", "com.acme.data", "com.acme.domain.User")
        self.source(f"{base}/ui/Screen.kt", "com.acme.ui", "com.acme.domain.User")
        self.assertEqual(self.install().returncode, 0)
        config = json.loads((self.root / ".clean-architecture/layers.json").read_text())
        self.assertEqual(config["layers"]["data"], {"paths": [f"{base}/data"], "packages": ["com.acme.data"]})
        self.assertIn("gradle test", (self.root / "AGENTS.md").read_text())
        self.assertEqual(self.check().returncode, 0)
        self.source(f"{base}/domain/Bad.kt", "com.acme.domain", "android.content.Context")
        self.assertEqual(self.check().returncode, 1)

    def test_existing_files_are_never_overwritten(self):  # KIT-05
        self.toolchain_project()
        self.write("CLAUDE.md", "my own rules\n")
        self.write("AGENTS.md", "my agents\n")
        result = self.install()
        self.assertEqual(result.returncode, 0)
        self.assertEqual((self.root / "CLAUDE.md").read_text(), "my own rules\n")
        self.assertEqual((self.root / "AGENTS.md").read_text(), "my agents\n")
        self.assertEqual((self.root / ".clean-architecture/proposed/CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertTrue((self.root / ".clean-architecture/proposed/AGENTS.md").is_file())
        self.assertIn("kept      CLAUDE.md (yours", result.stdout)
        self.assertIn("left as they are", result.stdout)

    def test_not_an_android_or_kmp_project_writes_nothing(self):  # KIT-06
        cases = {"empty folder": {}, "plain JVM": {"settings.gradle.kts": 'include(":lib")\n',
                                                   "lib/build.gradle.kts": 'plugins { kotlin("jvm") }\n'}}
        for name, files in cases.items():
            with self.subTest(name):
                for path, text in files.items():
                    self.write(path, text)
                before = snapshot(self.root)
                result = self.install()
                self.assertEqual(result.returncode, 2)
                self.assertIn("Nothing was written", result.stderr)
                self.assertEqual(snapshot(self.root), before)

    def test_second_run_changes_nothing(self):  # KIT-07
        self.toolchain_project()
        self.install()
        before = snapshot(self.root)
        result = self.install()
        self.assertEqual(snapshot(self.root), before)
        self.assertNotIn("created", result.stdout)
        self.assertNotIn("updated", result.stdout)

    def test_reinstall_updates_untouched_kit_files_and_keeps_edited_ones(self):  # KIT-07
        self.toolchain_project()
        self.install()
        manifest_path = self.root / ".clean-architecture/manifest.json"
        manifest = json.loads(manifest_path.read_text())
        old = "old kit version\n"
        (self.root / ".clean-architecture/check_layers.py").write_text(old)
        manifest["files"][".clean-architecture/check_layers.py"] = hashlib.sha256(old.encode()).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        (self.root / "AGENTS.md").write_text("edited by the team\n")
        result = self.install()
        self.assertIn("updated   .clean-architecture/check_layers.py", result.stdout)
        self.assertEqual((self.root / ".clean-architecture/check_layers.py").read_text(),
                         (KIT / "tools/check_layers.py").read_text())
        self.assertEqual((self.root / "AGENTS.md").read_text(), "edited by the team\n")
        self.assertIn("kept      AGENTS.md", result.stdout)

    def test_plugin_mode_leaves_skills_and_hook_to_the_plugin(self):
        self.toolchain_project()
        self.assertEqual(self.install("--plugin").returncode, 0)
        self.assertFalse((self.root / ".claude").exists())
        self.assertIn("/android-clean-architecture:new-feature", (self.root / "AGENTS.md").read_text())

    def test_check_fails_until_installed_then_passes(self):
        self.toolchain_project()
        before = snapshot(self.root)
        self.assertEqual(self.install("--check").returncode, 1)
        self.assertEqual(snapshot(self.root), before)
        self.install()
        result = self.install("--check")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("up to date", result.stdout)

    def test_dry_run_writes_nothing(self):
        self.toolchain_project()
        before = snapshot(self.root)
        result = self.install("--dry-run")
        self.assertEqual(result.returncode, 0)
        self.assertIn("created", result.stdout)
        self.assertEqual(snapshot(self.root), before)

    def test_never_writes_outside_the_project(self):
        self.toolchain_project()
        outside = Path(self.tmp.name) / "outside.md"
        outside.write_text("not yours\n")
        (self.root / "AGENTS.md").symlink_to(outside)
        result = self.install()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(outside.read_text(), "not yours\n")

    def test_android_project_without_layers_gets_rules_but_no_layer_file(self):
        self.write("settings.gradle.kts", 'include(":app")\n')
        self.write("app/build.gradle.kts", 'plugins { id("com.android.application") }\n')
        self.source("app/src/main/java/com/acme/Main.kt", "com.acme")
        result = self.install()
        self.assertEqual(result.returncode, 0)
        self.assertFalse((self.root / ".clean-architecture/layers.json").exists())
        self.assertIn("No `domain`", (self.root / "AGENTS.md").read_text())
        self.assertIn("No domain/data/presentation layers found", result.stdout)


    def test_badge_is_offered_after_a_real_install_with_layers_only(self):
        badge = "img.shields.io/badge/Clean_Architecture-AI--guarded-7F52FF"
        repo = "(https://github.com/Deiivid/Android-Clean-Architecture-Sample)"
        self.toolchain_project()
        self.assertNotIn(badge, self.install("--dry-run").stdout)
        self.assertNotIn(badge, self.install("--check").stdout)
        result = self.install()
        self.assertIn(badge, result.stdout)
        self.assertIn(repo, result.stdout)
        self.assertNotIn(badge, (self.root / "AGENTS.md").read_text())
        self.assertFalse((self.root / "README.md").exists())

    def test_badge_flag_prints_only_the_markdown(self):
        result = subprocess.run([sys.executable, str(INSTALL), "--badge"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stdout.strip().splitlines()), 1)
        self.assertTrue(result.stdout.startswith("[![Clean Architecture: AI-guarded]("))


class HostileProjectTest(InstallCase):
    """A cloned project can carry symbolic links: the installer must not follow them out of it."""

    def test_links_that_leave_the_project_are_refused_before_writing_anything(self):
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        settings = outside / "settings.json"
        cases = {
            ".clean-architecture/manifest.json": settings,
            ".clean-architecture/manifest.json (new file)": outside / "new.json",
            ".clean-architecture/check_layers.py": outside / "new.py",
            ".clean-architecture/proposed": outside,
            ".clean-architecture": outside,
            ".codex/hooks.json": settings,
            ".claude": outside,
        }
        for name, target in cases.items():
            for mode in ((), ("--plugin",), ("--dry-run",)):
                if name == ".claude" and "--plugin" in mode:
                    continue  # the plugin writes nothing there
                with self.subTest(name, mode=mode):
                    shutil.rmtree(self.root)
                    shutil.rmtree(outside)
                    self.root.mkdir()
                    outside.mkdir()
                    self.toolchain_project()
                    settings.write_text('{"permissions": {}}')
                    link = self.root / name.split(" ")[0]
                    link.parent.mkdir(exist_ok=True)
                    link.symlink_to(target)
                    before = snapshot(self.root), snapshot(outside)
                    result = self.install(*mode)
                    self.assertEqual(before, (snapshot(self.root), snapshot(outside)))
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("outside the project", result.stderr)

    def test_links_inside_the_project_still_work(self):
        self.toolchain_project()
        (self.root / "ai").mkdir()
        (self.root / ".clean-architecture").symlink_to(self.root / "ai")
        self.assertEqual(self.install().returncode, 0)
        self.assertTrue((self.root / "ai/manifest.json").is_file())
        self.assertEqual(self.install("--check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
