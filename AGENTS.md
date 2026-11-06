# AGENTS.md — working on Omikomorebi

This file is for coding agents (OpenCode, Claude Code, Codex, …) editing this
repository. It is **not** Omi's runtime instruction file: the agent that Omi
talks to receives `daemon/omikomorebi/chat/instructions.md`, which is written
into his workspace as `AGENTS.md`. This one is about the code.

The public map of the project is the **Architecture** section of
[README.md](README.md). Read that first; this file is the working contract.

## What this repository is

An Omarchy shell plugin, `io.github.cbeaujoin.omikomorebi`:

- **QML** — the overlay (`Overlay.qml`), the bar widget (`BarWidget.qml`), the
  views under `qml/plugins/`, and the vendored animation kit.
- **Python** — a stdlib-only daemon under `daemon/omikomorebi/`, run as the
  user service `omikomorebi.service`.
- **Data** — the kit (`vendor/omi-kit/omi.json`), the model→Omi JSON schema,
  and the settings file (`~/.config/omikomorebi/config.json`).

The plugin root is copied to `~/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/`
when installed. Editing the checkout does **not** change the running shell
until `mise run install`.

## Golden rules

- **Keep the five display layers decoupled.** `position_modes` answers *where*,
  `motion_profile` *how often on his own*, `activity` *which idle face*,
  `motion_styles` *how the transit looks*, and the kit is `animation_library`.
  A change in one must not reach into another's state. Invariants:
  - changing the dwell/profile or style never mutates geometry;
  - follow triggers work even with `motion_profile: off`;
  - a position mode owns both its `spot()` and its `tick()` — no shared wander;
  - idle moods are validated against the active level's pool, with the state
    face as the fallback;
  - sleeping stops autonomous movement and rotation and locks the position
    until wake.
- **Omi's geometry is fixed.** Do not change the avatar's face designs, the
  kit's `faces` data, or the character's proportions to make a test pass. The
  avatar must stay visually identical.
- **The daemon is stdlib-only.** Do not add a runtime dependency. `pytest` is
  the only thing in `daemon/requirements.in`, and it lives in the dev venv.
- **No symlinks inside the plugin root.** `omarchy plugin validate` (the gate)
  rejects them. The dev venv is at `~/.venvs/omikomorebi`, outside the repo.
- **`config.save()` is atomic** (temp file + `os.replace`). Keep it that way.
- **Tests never touch the live machine.** `daemon/tests/conftest.py` points
  `XDG_CONFIG_HOME`, `XDG_STATE_HOME` and `XDG_RUNTIME_DIR` at a temp sandbox.
  Never write `~/.config/omikomorebi`, a real socket, Hyprland, MPRIS, the
  mic, or an agent from a test.
- **QML cards are pure views.** They read the injected `config` and emit
  signals; writes go through the daemon's ctl dialect. No card writes a file
  or opens the socket itself.
- **Two processes, two restart paths.** Python changes need
  `systemctl --user restart omikomorebi`; QML/`manifest.json` changes need a
  full shell restart (`mise run install`). `mise run rescan` only re-reads the
  plugin registry.

## The dev loop

| Task | Command | When |
| --- | --- | --- |
| List tasks | `mise tasks` | |
| Build the dev venv | `mise run setup` | once per checkout |
| Tests | `mise run test` | after Python changes |
| Marketplace gate | `mise run gate` | after QML/manifest changes |
| Kit conformance | `mise run check-kit` | after kit changes |
| Everything | `mise run check` | before proposing a commit |
| Regenerate the kit runtime | `mise run kit` | after editing `omi.json` |
| Deploy + restart | `mise run install` | QML/manifest change |
| Read shell logs | `mise run log` | when the UI misbehaves |
| Rescan the registry | `mise run rescan` | manifest/panel changes only |
| Drive the daemon | `mise run ctl status` | when checking behaviour |

- `mise run install` rsyncs the checkout into the plugin directory (with
  `--delete`), copies the systemd unit, restarts the daemon, and restarts the
  shell. It excludes `.git`, `*.pid` and `.venv`.
- `mise run check` is the gate that matters: tests + `omarchy plugin validate`
  + Qt 6 `qmllint` + the kit conformance check. Run it before saying a change
  is done.
- If the gate prints the known `uncreatable-type` warning for `PanelWindow` in
  `OmiMenu.qml`, that is pre-existing. A **new** warning is a regression.
- `qmllint` must be Qt 6's binary (`/usr/lib/qt6/bin/qmllint`), which the task
  uses; the `qmllint` on `PATH` may be an unrelated stub.

## Change recipes

### Add or change a position mode

1. One module in `daemon/omikomorebi/desktop/position/` exposing `spot(...)`
   and `tick(...)` with the shared signature:
   `(active, box, mx, my, mw, mh, others, cursor, current)`.
2. Add it to `MODES` in `position/__init__.py`.
3. Add the settings button in `SettingsCard.qml`, and the wizard option in
   `SetupCard.qml` if it is a first-run choice.
4. Add pins to `daemon/tests/test_world.py` for both the follow and the tick.
5. `tick` is the mode's own move. **Do not** add a shared wander fallback; the
   pure-c decision is deliberate.

### Add a config key

1. Add it to `DEFAULTS` in `config.py` with a short comment.
2. If it replaces an old key, translate it in `_migrate()`: the read is pure,
   and an already-present new key always wins over a mapped legacy value.
3. Add the row in `SettingsCard.qml` (and `SetupCard.qml` for a first-run
   choice).
4. `commands._config_set` rejects keys not in `DEFAULTS` and the two read-only
   keys (`agent_dir`, `onboarded`); keep that gate.
5. Add a test in `daemon/tests/test_config.py`.

### Add a ctl verb

1. Write `fn(daemon, message) -> dict` in `commands.py`.
2. Add it to `_VERBS`.
3. Add the CLI shim in `bin/omikomorebi-ctl` if a user should reach it.
4. Add a test in `daemon/tests/test_commands.py`. Keep the contract: one JSON
   line in, one JSON line out.

### Add a pushed avatar verb

1. Add it to the `server.py` module docstring and to the `hello` replay in
   `_serve`.
2. Parse it in `qml/plugins/Client.qml`.
3. Push it from `_apply_config` if a settings change should apply live.
4. Update `daemon/tests/test_integration.py`. The hello replay is strict:
   12 lines, plus `move` at index 1 when a spot is known. Config-set pushes
   arrive before the JSON reply, in a fixed order.

### Edit the animation kit

1. Edit `vendor/omi-kit/omi.json` — the single source of truth.
2. `mise run kit` regenerates `vendor/omi-kit/omi-kit.js`. **Never** hand-edit
   the generated file.
3. `mise run check-kit` validates the cross-references and the player's rects.
4. The daemon reads `faces[].hold` and `idle_moods`; keep the ids in sync.
5. The kit has one copy in the repo. Do not add a second `omi.js` under
   `qml/`.

### Touch the settings card or the wizard

1. Re-read `qml/plugins/cards/SettingsCard.qml` or `SetupCard.qml` in full
   before editing: they are long, and the layout is column-based.
2. Keep the card a pure view: emit `patch(...)`, `mute(...)`, or a specific
   signal; do not write the config.
3. A new user-facing setting needs the matching `DEFAULTS` key, a migration
   if it replaces something, and a test.
4. QML changes need `mise run install` (full shell restart) to be visible.

## Testing rules

- Run `mise run check` before proposing a commit.
- Unit tests use the `sandbox` fixture. Monkeypatch the boundary
  (`hyprland.snapshot`, `hyprland.available`, `media.status`,
  `agentchat.ask`, `ear.*`) rather than reaching the real machine.
- `test_integration.py` drives the real socket in-process and is strict about
  wire order. The activity loop arms on its first poll instead of pushing, so
  no idle mood can land between the hello replay and the test's reads. Keep
  autonomous pushes out of those windows.
- The `Daemon` tests construct the daemon directly (no `start()`), so
  `set_state("sleeping")` runs the tuck synchronously; keep that path
  testable by monkeypatching `hyprland.snapshot`.
- Tests must not depend on the user's config, state, desktop, mic, MPRIS, or
  agent.

## Do not

- Edit `vendor/omi-kit/omi-kit.js` by hand.
- Commit `.idea/`, `*.pid`, `.pytest_cache/`, `.ruff_cache/`, or the dev venv.
- Write the live `~/.config/omikomorebi/config.json` from a test or a script.
- Launch Omi through `omarchy-agent`; the plugin/shell owns the surface.
- Wake a sleeping Omi from Settings, About, or any panel. Only a real turn
  (a sent chat message, a successful listen) or the menu's **Wake up** row
  wakes him.
- Add symlinks inside the plugin root.
- Add a second copy of the kit under `qml/`.
- Change the avatar's geometry as part of an unrelated change.
- Leave a new `qmllint` warning or a new empty test.

## Code style

- Python 3.14, `from __future__ import annotations`, type hints on public
  functions, module docstrings that explain *why*.
- Conventional names: `hyprland`, `position`, `motion`, `activity`. No "stage"
  or `behavior.World` leftovers.
- QML: `pragma ComponentBehavior: Bound`, theme colours (`root.foreground`,
  `root.accent`, `root.background`), no hard-coded panel colours; cards are
  pure views.
- Comments explain a decision, not the syntax.
- Keep the README's architecture tables in sync when a module or a setting
  changes: README and AGENTS.md are part of the code.

## Where to look

- `README.md` — the public map, usage, and the five display layers.
- `daemon/omikomorebi/chat/instructions.md` — Omi's runtime instructions.
- `docs/voxtype.md`, `docs/voice-out.md` — STT/TTS design notes.
- `daemon/omikomorebi/desktop/position/README.md` — the position layer's map.
- `vendor/omi-kit/README.md` — the kit's data format and layer ownership.
- `qml/plugins/omi/Animations.js` — the state→face map and the holds.
