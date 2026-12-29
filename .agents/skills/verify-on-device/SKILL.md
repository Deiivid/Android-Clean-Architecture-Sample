---
name: verify-on-device
description: Check acceptance criteria on a real Android device or emulator - install the app, walk each criterion, cut and restore the network, capture screenshots and write a report. Use after a feature or fix, before saying it works, or when asked to test the app on a phone or emulator.
---

# Verify on device

Tests prove the logic; this proves what a person sees. Read the screen as text with the helper, take screenshots only as evidence.

```bash
python3 .clean-architecture/device.py --help
```

## 1. Prepare

- Pick the criteria to check: the ones the change touches, from the issue, spec or test plan. Write them down as a list before starting.
- `device.py devices` must show one device. If none, start an emulator (`emulator -list-avds`, then `emulator -avd NAME &`) or ask the user to connect one. Use `--serial` when there are several.
- Build and install the debug app with the project's command from `AGENTS.md` (for example `./gradlew installDebug`, or build and `adb install -r` the APK). Find the package name in the app module's build file or manifest.

## 2. Walk each criterion

```bash
python3 .clean-architecture/device.py launch com.example.app
python3 .clean-architecture/device.py wait "Expected title"
python3 .clean-architecture/device.py screen
python3 .clean-architecture/device.py tap "Retry"
python3 .clean-architecture/device.py scroll down
python3 .clean-architecture/device.py shot verification/2026-01-31-ac-005-error.png
```

- For each criterion: put the app in the "Given" state, do the "When", read the screen and compare with the "Then". Take one screenshot per criterion.
- Offline and error paths: `network off`, trigger the action, check the message and the retry; then `network on`, retry and check that the content comes back.
- Accessibility: every action must expose a text or description in `screen`. An icon without a description is a failure.
- After the walk, `device.py crashes PACKAGE` must report no crashes.
- Always restore what you changed: `network on`.

## 3. Report

Write `verification/<date>-<topic>.md` next to the screenshots:

```markdown
# Verification: <topic>
Device: <model>, Android <version> (API <level>). App: <commit or version>.

| Criterion | Result | Evidence |
|---|---|---|
| AC-005 Retry after a failed page | PASS | ![](2026-01-31-ac-005-error.png) |
```

Report PASS only for what you saw. Mark anything you could not reach as NOT CHECKED with the reason, and a mismatch as FAIL with what appeared instead.
