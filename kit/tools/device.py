#!/usr/bin/env python3
"""Drive an Android device or emulator through adb, as text, for agents checking acceptance criteria.

    python3 .clean-architecture/device.py [--serial ID] COMMAND ...

    devices                 list connected devices
    launch PACKAGE          clear the crash log and start the app's launcher activity
    screen                  print what is on screen: text, descriptions, clickable marks, centers
    wait TEXT [--timeout S] wait until TEXT is on screen (exit 1 if it never appears)
    tap TEXT                tap the element whose text or description is TEXT (exact first, then contains)
    scroll down|up          swipe the screen
    back                    press Back
    network off|on          turn Wi-Fi and mobile data off or on
    shot FILE.png           save a screenshot
    crashes PACKAGE         print fatal crashes since launch (exit 1 if any)

adb is found through $ADB, $ANDROID_HOME, $ANDROID_SDK_ROOT, the PATH or Android Studio's default SDK.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

DUMP = "/sdcard/clean-architecture-ui.xml"


def adb_path():
    if os.environ.get("ADB"):
        return os.environ["ADB"]
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(var):
            candidate = Path(os.environ[var]) / "platform-tools" / "adb"
            if candidate.exists():
                return str(candidate)
    found = shutil.which("adb")
    if found:
        return found
    for home in (Path.home() / "Library/Android/sdk", Path.home() / "Android/Sdk"):
        if (home / "platform-tools/adb").exists():
            return str(home / "platform-tools/adb")
    sys.exit("device: adb not found. Install the Android SDK platform-tools or set ANDROID_HOME.")


class Device:
    def __init__(self, serial=None):
        self.base = [adb_path()] + (["-s", serial] if serial else [])

    def run(self, *args, binary=False):
        result = subprocess.run(self.base + list(args), capture_output=True)
        if result.returncode:
            sys.exit(f"device: adb {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}")
        return result.stdout if binary else result.stdout.decode(errors="replace")

    def shell(self, *args):
        return self.run("shell", *args)

    def nodes(self):
        self.shell("uiautomator", "dump", DUMP)
        xml = self.run("exec-out", "cat", DUMP)
        start = xml.find("<?xml")
        root = ET.fromstring(xml[start:] if start >= 0 else xml)
        found = []

        def visit(node, inside_clickable):
            # Compose merges a card's semantics: its texts sit in children of the clickable node.
            clickable = inside_clickable or node.get("clickable") == "true"
            text, desc = node.get("text", "").strip(), node.get("content-desc", "").strip()
            bounds = re.findall(r"\d+", node.get("bounds", ""))
            if (text or desc) and len(bounds) == 4:
                x1, y1, x2, y2 = map(int, bounds)
                found.append({"text": text, "desc": desc, "clickable": clickable,
                              "center": ((x1 + x2) // 2, (y1 + y2) // 2)})
            for child in node.findall("node"):
                visit(child, clickable)

        for top in root.findall("node"):
            visit(top, False)
        return found

    def size(self):
        match = re.search(r"(\d+)x(\d+)", self.shell("wm", "size").splitlines()[-1])
        return (int(match.group(1)), int(match.group(2))) if match else (1080, 2400)


def label(node):
    parts = [f'"{node["text"]}"'] if node["text"] else []
    if node["desc"] and node["desc"] != node["text"]:
        parts.append(f'desc="{node["desc"]}"')
    if node["clickable"]:
        parts.append("[clickable]")
    return " ".join(parts) + f" @{node['center'][0]},{node['center'][1]}"


def find(nodes, text):
    for exact in (True, False):
        for node in nodes:
            values = (node["text"], node["desc"])
            if any((v == text) if exact else (text.lower() in v.lower()) for v in values if v):
                return node
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--serial", help="device id from `devices`, when more than one is connected")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("devices")
    sub.add_parser("launch").add_argument("package")
    sub.add_parser("screen")
    wait = sub.add_parser("wait")
    wait.add_argument("text")
    wait.add_argument("--timeout", type=float, default=15)
    sub.add_parser("tap").add_argument("text")
    sub.add_parser("scroll").add_argument("direction", choices=["down", "up"])
    sub.add_parser("back")
    sub.add_parser("network").add_argument("state", choices=["off", "on"])
    sub.add_parser("shot").add_argument("file")
    sub.add_parser("crashes").add_argument("package")
    args = parser.parse_args(argv)
    device = Device(args.serial)

    if args.command == "devices":
        print(device.run("devices").strip())
    elif args.command == "launch":
        device.run("logcat", "-b", "crash", "-c")
        device.shell("monkey", "-p", args.package, "-c", "android.intent.category.LAUNCHER", "1")
        print(f"Launched {args.package}.")
    elif args.command == "screen":
        for node in device.nodes():
            print(label(node))
    elif args.command == "wait":
        deadline = time.monotonic() + args.timeout
        while True:
            node = find(device.nodes(), args.text)
            if node:
                print(f"Found {label(node)}")
                break
            if time.monotonic() >= deadline:
                print(f'"{args.text}" did not appear within {args.timeout:g} s.', file=sys.stderr)
                return 1
            time.sleep(1)
    elif args.command == "tap":
        node = find(device.nodes(), args.text)
        if not node:
            print(f'Nothing on screen matches "{args.text}". Run `screen` to see what is there.', file=sys.stderr)
            return 1
        device.shell("input", "tap", str(node["center"][0]), str(node["center"][1]))
        print(f"Tapped {label(node)}")
    elif args.command == "scroll":
        width, height = device.size()
        top, bottom = height // 4, height * 3 // 4
        start, end = (bottom, top) if args.direction == "down" else (top, bottom)
        device.shell("input", "swipe", str(width // 2), str(start), str(width // 2), str(end), "300")
        print(f"Scrolled {args.direction}.")
    elif args.command == "back":
        device.shell("input", "keyevent", "KEYCODE_BACK")
        print("Pressed Back.")
    elif args.command == "network":
        verb = "enable" if args.state == "on" else "disable"
        device.shell("svc", "wifi", verb)
        device.shell("svc", "data", verb)
        print(f"Wi-Fi and mobile data {args.state}.")
    elif args.command == "shot":
        Path(args.file).parent.mkdir(parents=True, exist_ok=True)
        Path(args.file).write_bytes(device.run("exec-out", "screencap", "-p", binary=True))
        print(f"Saved {args.file}.")
    elif args.command == "crashes":
        log = device.run("logcat", "-b", "crash", "-d")
        crashes = [line for line in log.splitlines() if args.package in line or "FATAL EXCEPTION" in line]
        if crashes:
            print("\n".join(crashes))
            return 1
        print(f"No crashes for {args.package} since launch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
