---
name: setup
description: Install or update the Android Clean Architecture kit in the current Android or Kotlin Multiplatform project - detects the build, modules and layers and writes AGENTS.md, CLAUDE.md and the layer rules without overwriting existing files. Use when the user asks to set up, install or update the kit, or when .clean-architecture/layers.json is missing.
disable-model-invocation: true
---

# Set up the kit

1. Preview, without writing anything:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/tools/install.py" . --plugin --dry-run
   ```

   Show the user the detected build, layers and files. If the layers look wrong (a module missing, a wrong folder), say so before installing; they can fix `.clean-architecture/layers.json` afterwards.

2. Install:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/tools/install.py" . --plugin
   ```

   `--plugin` leaves the skills and the hook to this plugin, so they are not copied into the project. The Codex skills and hooks (`.agents/skills/`, `.codex/hooks.json`) are always written; tell Codex users to trust the hooks once with `/hooks`.

3. Check the result:

   ```bash
   python3 .clean-architecture/check_layers.py
   ```

   If it reports violations, list them for the user: they are real uses that break the layers. "Belongs to no layer" means a module or folder nobody assigned: ask the user where it goes. Do not change `layers.json` to hide them.

4. Files reported as `kept` already existed and were not touched. Their proposed version is in `.clean-architecture/proposed/`: offer to merge the useful parts, for example the Architecture and Commands sections of `AGENTS.md`.

5. Suggest adding `python3 .clean-architecture/check_layers.py` to the project's CI next to the tests, and committing `.clean-architecture/` except `proposed/`.

6. Offer the badge the installer printed for the README. Add it only if the user says yes, next to their other badges, and change nothing else in the README. `install.py --badge` prints it again.
