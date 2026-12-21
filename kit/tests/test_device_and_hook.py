"""Tests for kit/tools/device.py (against a fake adb) and kit/tools/hook_check.py (with Claude Code's hook JSON)."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"

SCREEN = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node text="" content-desc="" clickable="false" bounds="[0,0][1080,2400]">
<node text="Personajes" content-desc="" clickable="false" bounds="[40,200][540,280]" />
<node text="" content-desc="Añadir a favoritos" clickable="true" bounds="[900,100][1000,200]" />
<node text="Reintentar" content-desc="" clickable="true" bounds="[400,1000][680,1100]" />
<node text="" content-desc="" clickable="true" bounds="[0,1200][1080,1500]">
<node text="Rick Sanchez" content-desc="" clickable="false" bounds="[300,1250][700,1300]" />
</node>
</node></hierarchy>"""

FAKE_ADB = textwrap.dedent('''\
    #!/usr/bin/env python3
    import os, sys
    args = sys.argv[1:]
    with open(os.environ["FAKE_ADB_LOG"], "a") as log:
        log.write(" ".join(args) + "\\n")
    if args[:2] == ["exec-out", "cat"]:
        sys.stdout.write(open(os.environ["FAKE_ADB_SCREEN"]).read())
    elif args[:2] == ["exec-out", "screencap"]:
        sys.stdout.buffer.write(b"\\x89PNG fake")
    elif args[:3] == ["shell", "wm", "size"]:
        print("Physical size: 1080x2400")
    elif args[:4] == ["logcat", "-b", "crash", "-d"]:
        sys.stdout.write(os.environ.get("FAKE_ADB_CRASH", ""))
    elif args == ["devices"]:
        print("List of devices attached\\nemulator-5554\\tdevice")
''')


class DeviceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        adb = base / "adb"
        adb.write_text(FAKE_ADB)
        adb.chmod(0o755)
        (base / "screen.xml").write_text(SCREEN)
        self.log = base / "adb.log"
        self.env = dict(os.environ, ADB=str(adb), FAKE_ADB_LOG=str(self.log), FAKE_ADB_SCREEN=str(base / "screen.xml"))
        self.base = base

    def tearDown(self):
        self.tmp.cleanup()

    def device(self, *args, **env):
        return subprocess.run([sys.executable, str(TOOLS / "device.py"), *args], capture_output=True, text=True,
                              env=dict(self.env, **env))

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_screen_lists_text_descriptions_and_clickable_centers(self):
        result = self.device("screen")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"Personajes" @290,240', result.stdout)
        self.assertIn('desc="Añadir a favoritos" [clickable] @950,150', result.stdout)
        self.assertIn('"Rick Sanchez" [clickable] @500,1275', result.stdout, "text inside a clickable card")

    def test_tap_finds_by_description_exact_then_partial(self):
        self.device("tap", "Añadir a favoritos")
        self.device("tap", "reintent")
        taps = [c for c in self.calls() if c.startswith("shell input tap")]
        self.assertEqual(taps, ["shell input tap 950 150", "shell input tap 540 1050"])

    def test_tap_on_missing_text_fails_without_tapping(self):
        result = self.device("tap", "Borrar todo")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(any("input tap" in c for c in self.calls()))

    def test_wait_fails_when_text_never_appears(self):
        result = self.device("wait", "Episodios", "--timeout", "0")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.device("wait", "Personajes", "--timeout", "0").returncode, 0)

    def test_network_turns_wifi_and_data_off_and_on(self):
        self.device("network", "off")
        self.device("network", "on")
        self.assertEqual([c for c in self.calls() if c.startswith("shell svc")],
                         ["shell svc wifi disable", "shell svc data disable",
                          "shell svc wifi enable", "shell svc data enable"])

    def test_launch_clears_crashes_and_crashes_reports_them(self):
        self.device("launch", "com.acme")
        self.assertEqual(self.calls()[:2], ["logcat -b crash -c",
                                            "shell monkey -p com.acme -c android.intent.category.LAUNCHER 1"])
        self.assertEqual(self.device("crashes", "com.acme").returncode, 0)
        crash = "E AndroidRuntime: FATAL EXCEPTION: main\nE AndroidRuntime: Process: com.acme, PID: 1\n"
        result = self.device("crashes", "com.acme", FAKE_ADB_CRASH=crash)
        self.assertEqual(result.returncode, 1)
        self.assertIn("FATAL EXCEPTION", result.stdout)

    def test_shot_saves_the_png_and_scroll_swipes_inside_the_screen(self):
        target = self.base / "out" / "shot.png"
        self.device("shot", str(target))
        self.assertTrue(target.read_bytes().startswith(b"\x89PNG"))
        self.device("scroll", "down")
        self.assertIn("shell input swipe 540 1800 540 600 300", self.calls())

    def test_serial_is_passed_to_adb(self):
        self.device("--serial", "emulator-5556", "back")
        self.assertEqual(self.calls(), ["-s emulator-5556 shell input keyevent KEYCODE_BACK"])


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        config = {
            "layers": {"domain": {"paths": ["domain"], "packages": ["com.acme.domain"]},
                       "data": {"paths": ["data"], "packages": ["com.acme.data"]}},
            "rules": {"domain": {"forbidLayers": ["data"], "forbidPackages": ["android"], "why": "Keep it pure."}},
        }
        (self.root / ".clean-architecture").mkdir()
        (self.root / ".clean-architecture/layers.json").write_text(json.dumps(config))
        self.write("domain/src/User.kt", "package com.acme.domain\n\nclass User\n")
        self.write("data/src/Repo.kt", "package com.acme.data\n\nimport android.content.Context\n\nclass Repo\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def hook(self, file, tool="Edit", project=None):
        event = {"session_id": "s", "hook_event_name": "PostToolUse", "cwd": str(project or self.root),
                 "tool_name": tool, "tool_input": {"file_path": str(file)}, "tool_response": {}}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        return subprocess.run([sys.executable, str(TOOLS / "hook_check.py")], input=json.dumps(event),
                              capture_output=True, text=True, env=env, cwd=self.tmp.name)

    def test_breaking_edit_is_reported_to_claude_with_exit_2(self):  # KIT-10
        bad = self.write("domain/src/Bad.kt", "package com.acme.domain\n\nimport com.acme.data.Repo\n\nclass Bad\n")
        result = self.hook(bad)
        self.assertEqual(result.returncode, 2)
        self.assertIn("domain/src/Bad.kt:3: domain must not import data (com.acme.data.Repo). Keep it pure.",
                      result.stderr)

    def test_clean_edit_is_silent(self):  # KIT-10
        result = self.hook(self.root / "domain/src/User.kt", tool="Write")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_files_without_rules_or_outside_layers_are_silent(self):
        for file in (self.root / "data/src/Repo.kt", self.write("README.md", "x"), self.write("app/Main.kt", "")):
            with self.subTest(file.name):
                self.assertEqual(self.hook(file).returncode, 0)

    def test_projects_without_the_kit_are_ignored(self):
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        bad = other / "Bad.kt"
        bad.write_text("package x\n\nimport android.os.Bundle\n")
        self.assertEqual(self.hook(bad, project=other).returncode, 0)

    def test_garbage_input_never_blocks(self):
        result = subprocess.run([sys.executable, str(TOOLS / "hook_check.py")], input="not json",
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
