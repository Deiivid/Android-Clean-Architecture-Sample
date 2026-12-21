"""Tests for scripts/check_layers.py. Each test builds a tiny project and runs the script as a user would."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "kit" / "tools" / "check_layers.py"

CONFIG = {
    "layers": {
        "domain": {"paths": ["domain"], "packages": ["com.example.domain"]},
        "data": {"paths": ["data"], "packages": ["com.example.data"]},
        "presentation": {"paths": ["presentation"], "packages": ["com.example.presentation"]},
    },
    "rules": {
        "domain": {
            "forbidLayers": ["data", "presentation"],
            "forbidPackages": ["android", "androidx", "io.ktor", "org.koin"],
            "why": "domain must stay pure Kotlin.",
        },
        "presentation": {"forbidLayers": ["data"], "why": "presentation talks to domain only."},
    },
}


def kotlin(package, *imports, body="class Sample"):
    lines = [f"package {package}", ""] + [f"import {i}" for i in imports] + ["", body, ""]
    return "\n".join(lines)


class ProjectCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = dict(CONFIG)
        self.write("domain/src/Model.kt", kotlin("com.example.domain"))
        self.write("data/src/Repo.kt", kotlin("com.example.data", "com.example.domain.Model"))
        self.write("presentation/src/Screen.kt", kotlin("com.example.presentation", "com.example.domain.Model"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def run_check(self):
        (self.root / "layers.json").write_text(json.dumps(self.config))
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--config", "layers.json"],
            cwd=self.root, capture_output=True, text=True,
        )


class CheckLayersTest(ProjectCase):
    def test_clean_project_passes(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3 files", result.stdout)

    def test_presentation_importing_data_fails_with_file_line_and_rule(self):  # KIT-01
        self.write("presentation/src/Bad.kt", kotlin("com.example.presentation", "com.example.domain.Model",
                                                     "com.example.data.Repo"))
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("presentation/src/Bad.kt:4", result.stdout)
        self.assertIn("presentation must not import data", result.stdout)
        self.assertIn("com.example.data.Repo", result.stdout)
        self.assertIn("presentation talks to domain only.", result.stdout)

    def test_domain_importing_frameworks_fails(self):  # KIT-02
        for forbidden in ("android.os.Bundle", "androidx.lifecycle.ViewModel", "io.ktor.client.HttpClient",
                          "org.koin.core.module.Module"):
            with self.subTest(forbidden):
                self.write("domain/src/Bad.kt", kotlin("com.example.domain", forbidden))
                result = self.run_check()
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(f"domain/src/Bad.kt:3: domain must not import {forbidden}", result.stdout)

    def test_every_violation_is_reported(self):
        self.write("domain/src/Bad.kt", kotlin("com.example.domain", "android.os.Bundle", "com.example.data.Repo"))
        self.write("presentation/src/Bad.kt", kotlin("com.example.presentation", "com.example.data.Repo"))
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("3 violations", result.stdout)

    def test_aliases_wildcards_backticks_and_java_are_understood(self):
        self.write("domain/src/A.kt", kotlin("com.example.domain", "io.ktor.client.HttpClient as Client"))
        self.write("domain/src/B.kt", kotlin("com.example.domain", "org.koin.dsl.*"))
        self.write("domain/src/C.kt", kotlin("com.example.domain", "com.example.`data`.Repo"))
        self.write("domain/src/D.java", "package com.example.domain;\n\nimport static android.os.Build.VERSION;\n")
        result = self.run_check()
        self.assertIn("4 violations", result.stdout)

    def test_similar_package_names_do_not_match(self):
        self.write("domain/src/A.kt", kotlin("com.example.domain", "com.example.database.Row", "androidxtra.Tool"))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_text_after_the_imports_is_ignored(self):
        body = 'val code = """\nimport android.os.Bundle\n"""'
        self.write("domain/src/A.kt", "/* header\nimport android.os.Bundle\n*/\n" + kotlin("com.example.domain", body=body))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_build_folders_are_skipped(self):
        self.write("domain/build/generated/Gen.kt", kotlin("com.example.domain", "android.os.Bundle"))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_most_specific_path_wins_for_layers_inside_one_module(self):
        self.config = {
            "layers": {
                "app": {"paths": ["app/src"], "packages": ["com.example"]},
                "domain": {"paths": ["app/src/domain"], "packages": ["com.example.domain"]},
            },
            "rules": {"domain": {"forbidPackages": ["android"]}},
        }
        self.write("app/src/Main.kt", kotlin("com.example", "android.app.Activity"))
        self.write("app/src/domain/Bad.kt", kotlin("com.example.domain", "android.os.Bundle"))
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("1 violation", result.stdout)
        self.assertIn("app/src/domain/Bad.kt", result.stdout)

    def test_configuration_mistakes_never_pass_silently(self):
        cases = {
            "unknown layer": {"layers": CONFIG["layers"], "rules": {"domain": {"forbidLayers": ["ui"]}}},
            "rule for unknown layer": {"layers": CONFIG["layers"], "rules": {"ui": {"forbidPackages": ["x"]}}},
            "missing path": {"layers": {"domain": {"paths": ["nope"], "packages": ["com.example.domain"]}},
                             "rules": {}},
            "no layers": {"layers": {}, "rules": {}},
        }
        for name, config in cases.items():
            with self.subTest(name):
                self.config = config
                result = self.run_check()
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_a_layer_without_sources_is_an_error(self):
        self.write("ui/README.md", "no code here")
        self.config = {"layers": {"ui": {"paths": ["ui"], "packages": ["com.example.ui"]}}, "rules": {}}
        result = self.run_check()
        self.assertEqual(result.returncode, 2)
        self.assertIn("ui", result.stderr)

    def test_missing_config_is_an_error(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--config", "absent.json"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


class CheckOnlyGivenFilesTest(ProjectCase):
    def run_files(self, *files):
        (self.root / "layers.json").write_text(json.dumps(self.config))
        return subprocess.run([sys.executable, str(SCRIPT), "--config", "layers.json", "--files", *files],
                              cwd=self.root, capture_output=True, text=True)

    def test_only_the_given_files_are_checked(self):
        self.write("domain/src/Bad.kt", kotlin("com.example.domain", "android.os.Bundle"))
        self.assertEqual(self.run_files("domain/src/Model.kt").returncode, 0)
        result = self.run_files(str(self.root / "domain/src/Bad.kt"))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("domain/src/Bad.kt:3", result.stdout)

    def test_files_outside_layers_or_project_are_ignored(self):
        self.write("build.gradle.kts", "plugins {}")
        self.assertEqual(self.run_files("build.gradle.kts", "/elsewhere/X.kt").returncode, 0)


class RepositoryLayersTest(unittest.TestCase):
    def test_this_repository_respects_its_layers(self):  # KIT-03
        result = subprocess.run([sys.executable, str(SCRIPT)], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
