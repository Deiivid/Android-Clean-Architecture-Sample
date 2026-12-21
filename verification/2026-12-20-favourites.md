# Verification: favourites and offline retry

Device: Android emulator `sdk_gphone64_arm64` (Pixel 10 Pro AVD), Android 17 (API 37), English locale.
App: debug build of `feature/131-kit-ia` on top of `2ca3095`, with the favourites change not yet committed.
Walked with `.claude/skills/verify-on-device/SKILL.md` and `.clean-architecture/device.py`.

| Criterion | Result | Evidence |
|---|---|---|
| AC-029 The detail button reads "Add to favourites" | PASS | ![](2026-12-20-ac-029-2-detail.png) |
| AC-029 Tapping it switches to "Remove from favourites" | PASS | ![](2026-12-20-ac-029-3-marked.png) |
| AC-029 Back in the list, only Rick Sanchez's card shows a mark described as "Favourite" | PASS | ![](2026-12-20-ac-029-4-list-marked.png) |
| AC-029 Tapping again removes the mark: no "Favourite" left in the list | PASS | `device.py screen` found 0 matches |
| AC-002, AC-003 With Wi-Fi and data off, page 1 shows "No connection. Check your network and try again." and Retry | PASS | ![](2026-12-20-ac-003-offline-error.png) |
| AC-003 With the network back, Retry loads the characters | PASS | ![](2026-12-20-ac-003-retry-recovered.png) |
| No crash during the walk | PASS | `device.py crashes` reported none |
| AC-030 Favourites are lost when the app restarts | NOT CHECKED | Covered by the in-memory repository and Koin tests, not on the device |

The "Retry" button and the list cards are reported as not clickable by uiautomator even though taps work: Compose merges their semantics into the card. TalkBack was not tested.
