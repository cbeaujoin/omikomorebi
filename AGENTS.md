# AGENTS.md — working on Omikomorebi

This file is for coding agents (OpenCode, Claude Code, Codex, …) editing this
repository. It is **not** the character's runtime instruction file: the agent
the companion talks to receives `daemon/omikomorebi/chat/instructions.md`,
which is written into its workspace as `AGENTS.md`. This one is about the code.

The public map of the project is the **Architecture** section of
[README.md](README.md). Read that first; this file is the working contract.

## What this repository is

An Omarchy shell plugin, `io.github.cbeaujoin.omikomorebi`:

- **QML** — the overlay (`Overlay.qml`), the bar widget (`BarWidget.qml`), the
  views under `qml/plugins/`, and the character renderer.
- **Python** — a stdlib-only daemon under `daemon/omikomorebi/`, run as the
  user service `omikomorebi.service`.
- **Data** — the character packs under `vendor/avatars/` (`kit.json` +
  `app.json` per character), the model→character JSON schema, and the settings
  file (`~/.config/omikomorebi/config.json`).

The plugin root is copied to
`~/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/` when installed.
Editing the checkout does **not** change the running shell until
`mise run install`.

## Golden rules

- **Keep the display layers decoupled.** `placement` answers *where*,
  `roaming` *whether and when on its own*, `transit` *how the move looks*,
  `activity` *which idle face*, and the active pack is `animation_library`.
  `avatar` selects the pack; it is not another display layer and must not
  reach into the others. Invariants:
  - changing the dwell or transit never mutates geometry;
  - follows work even with `motion_profile: off`;
  - a place owns only its ordered `candidates()`; every decision to move lives
    in `roaming.py` — no `tick()` and no shared wander hidden in a place;
  - the pointer is not a general placement input; only smart follow reads it,
    and only while the pointer is inside the active window (its nearest frame
    stop). The click-safe guard in `roaming.py` pauses that move while the
    pointer is on the character;
  - idle moods are validated against the active pack's level pool, with the
    state face as the fallback;
  - sleeping stops autonomous movement and rotation and locks the position
    until wake.
- **Packs are data; the player is shared.** `kit.json` is an `omi-kit` v1 file.
  App decisions (state faces, idle tiers, anchors, motion capability) live in
  `app.json`. Never put daemon state or app tables into `kit.json`.
- **One player.** `vendor/avatars/lib/omi.js` is the unmodified official
  reference player. Do not add a second `omi.js` under `qml/`, and do not edit
  the vendored copy.
- **The workspace policy is plugin-owned.** `daemon/omikomorebi/chat/policy.py`
  writes `<agent_dir>/opencode.json` whole (OpenCode V2 `permissions` rules)
  and removes only the exact file it wrote. Never merge into a user config;
  leave a foreign file alone. `agent_ask` is the setting, applied on startup
  and on every config change.
- **The paint mapping and the mouth table are shared.** `qml/plugins/omi/Paint.js`
  is the only kit→pixel formula (whole-cell scale, pixel snapping, the one-pixel
  frame clamp, the `hole` knockout role); `qml/plugins/omi/Face.js` is the only
  place that decides whether the diamond mouth shows (including its wait for a
  spin to land); `qml/plugins/omi/Gaze.js` is the only pointer→gaze mapping.
  Never inline a second copy in the QML or in a tool: `tools/avatars/render.js`,
  `face.js` and `gaze.js` load these files.
- **Omi is upstream; Ghostmi is ours.** `vendor/avatars/omi/` is copied
  verbatim at the commit in `SOURCE.md`. The Omi design is **not** MIT. Ghostmi
  is an original MIT design; its source is
  `tools/avatars/sources/ghostmi.js`, not the generated JSON.
- **Never hand-edit generated data.** `vendor/avatars/kits.js` and
  `vendor/avatars/ghostmi/{kit.json,app.json,conformance.json}` are written by
  `node tools/avatars/build.js`. Edit the source, rebuild, commit both.
- **`vendor/a2ui/a2ui.js` is generated too.** `tools/a2ui/build.js` bundles the
  pinned `@a2ui/web_core`, lowers it for Qt's engine, patches what that engine
  cannot parse, and stamps a version + body hash in the header. Change the
  pinned version in `tools/a2ui/package.json`, run `mise run a2ui`, commit the
  bundle; never edit the file. `--verify` rebuilds and diffs, and
  `conformance.js` runs a surface inside a headless quickshell — that pair is
  the only thing standing between a silent V4 quirk and a broken chat.
- **Nodes are addressed by id, never handed around.** A `ComponentNode` held in
  a QML `var` property is copied by value when a delegate or an inline
  `Component` reads it, and its `props` signal does not survive: reads return
  empty and a Button loses its child. `A2uiEngine.js` keeps the objects and
  `A2uiNode.qml` passes `instanceId` strings. For the same reason, child
  Loaders set no explicit `height` (a Loader resizes its item to one) and
  containers lay their children out by hand — see `docs/a2ui.md`.
- **The A2UI adapter stays a view.** `A2uiEngine.js` is a plain script (`.pragma
  library`, no `import`; Qt's engine does not allow one script to import
  another), attached to the bundle namespace by `A2uiSurface.qml`. Protocol,
  validation, binding and templates are the vendored core; the QML only maps
  resolved nodes to widgets. Do not reimplement a resolver in QML.
- **The daemon is stdlib-only.** Do not add a runtime dependency. `pytest` is
  the only thing in `daemon/requirements.in`, and it lives in the dev venv.
  Heavy voice engines run as **worker processes** (numpy/onnxruntime live in
  the provisioned 3.13 venv): `voice/providers/worker.py` is the client,
  `tools/voice/*_worker.py` are the programs, and the daemon only ever writes
  JSON lines to them.
- **No symlinks inside the plugin root.** `omarchy plugin validate` (the gate)
  rejects them. The dev venv is at `~/.venvs/omikomorebi`, outside the repo.
- **Skills are links outside the plugin.** `skills.py` links
  `~/.agents/skills/<name>` at the plugin's own `skills/` and at Mocchi's
  checkout: never copies, never replaces a real folder or a foreign link, and
  heals only its own dangling links. `skills: off` creates nothing. `HOME` is
  sandboxed in tests because `~/.agents/skills` is HOME-based.
- **Mocchi is optional, and installed only from Settings.** `install_mocchi()`
  runs `omarchy plugin add … --yes` *without* `--enable` (files only, no bar
  icon), then links. The chat must never install it: `instructions.md` offers
  the Settings → Agent → Skills row once and stops.
- **`config.save()` is atomic** (temp file + `os.replace`). Keep it that way.
- **Tests never touch the live machine.** `daemon/tests/conftest.py` points
  `HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME` and `XDG_RUNTIME_DIR` at a temp
  sandbox. Never write `~/.config/omikomorebi`, `~/.agents/skills`, a real
  socket, Hyprland, MPRIS, the mic, or an agent from a test.
- **QML cards are pure views.** They read the injected `config`/`avatar` and
  emit signals; writes go through the daemon's ctl dialect. No card writes a
  file or opens the socket itself. The one exception is the Daemon service
  row: it runs `omikomorebi-wire`, because that has to work while the daemon
  is stopped.
- **The plugin installs itself once, and only once.** `Overlay.qml` runs
  `omikomorebi-wire auto` on first load: it links `omikomorebi-ctl` and the
  user unit (never copies), starts the daemon, and respects the state marker
  `service-off`. Omarchy has no plugin dependencies and no install hook; do
  not add a second wiring path. Keep the helper idempotent and sandbox-testable
  (`daemon/tests/test_wire.py`).
- **Two processes, two restart paths.** Python changes need
  `systemctl --user restart omikomorebi`; QML/manifest/data changes need a
  full shell restart (`mise run install`). `mise run rescan` only re-reads the
  plugin registry.

## The dev loop

| Task | Command | When |
| --- | --- | --- |
| List tasks | `mise tasks` | |
| Build the dev venv | `mise run setup` | once per checkout |
| Tests | `mise run test` | after Python changes |
| Marketplace gate | `mise run gate` | after QML/manifest changes |
| Avatar checks | `mise run check-avatars` | after a pack/source change |
| Settings index | `mise run check-settings` | after adding a Section or a search entry |
| Size range | `mise run check-size` | after touching `Size.js`, the slider, the wheel or the drag |
| Preview sheets | `mise run previews` | after a visual change |
| Regenerate avatar data | `mise run avatars` | after editing `tools/avatars/sources/` |
| Rebuild the A2UI bundle | `mise run a2ui` | after changing the pinned `@a2ui/web_core` |
| Verify the A2UI bundle | `mise run a2ui --verify` | before committing a rebuild |
| Train the Ghostmi wake word | `mise run wakeword` | after editing `tools/wakeword/` (CPU, ~30 min; not in `check`) |
| Install a trained wake word | `bin/omikomorebi-wire wakeword install <dir>` | after `mise run wakeword` |
| Everything | `mise run check` | before proposing a commit |
| Deploy + restart | `mise run install` | QML/manifest/data change |
| Read shell logs | `mise run log` | when the UI misbehaves |
| Rescan the registry | `mise run rescan` | manifest/panel changes only |
| Drive the daemon | `mise run ctl status` | when checking behaviour |

- `mise run install` rsyncs the checkout into the plugin directory (with
  `--delete`), copies the systemd unit, restarts the daemon, and restarts the
  shell. It excludes `.git`, `*.pid` and `.venv`.
- `mise run check` is the gate that matters: tests + `omarchy plugin validate`
  + Qt 6 `qmllint` + `check-avatars` (packs, render frames, face table) +
  `check-settings` (search anchors) + `check-size` (the shared 160–320 range).
  Run it before saying a change is done.
- If the gate prints the known `uncreatable-type` warning for `PanelWindow` in
  `OmiMenu.qml`, that is pre-existing. A **new** warning is a regression.
- `qmllint` must be Qt 6's binary (`/usr/lib/qt6/bin/qmllint`), which the task
  uses; the `qmllint` on `PATH` may be an unrelated stub.

## Change recipes

### Add or change a place

1. One module in `daemon/omikomorebi/desktop/placement/` exposing
   `candidates(active, box, mx, my, mw, mh, others, current)` and the three
   flags: `FOLLOWS_WINDOWS`, `FOLLOWS_CURSOR`, `ROAMS`.
2. Add it to `PLACEMENTS` in `placement/__init__.py`.
3. Add the button in the Movement section of `SettingsCard.qml`, and the wizard
   option in `SetupCard.qml` if it is a first-run choice.
4. Add pins to `daemon/tests/test_desktop.py` for the candidate order, the
   follow, and the roam.
5. A place owns only its ordered candidates. **Do not** add a `tick()` or a
   shared wander fallback; `roaming.py` owns every move decision.

### Add a config key

1. Add it to `DEFAULTS` in `config.py` with a short comment.
2. If it replaces an old key, translate it in `_migrate()`: the read is pure,
   and an already-present new key always wins over a mapped legacy value.
3. Add the row in `SettingsCard.qml` (and `SetupCard.qml` for a first-run
   choice).
4. `commands._config_set` rejects keys not in `DEFAULTS` and the two read-only
   keys (`agent_dir`, `onboarded`); keep that gate. A key with a closed value
   set (like `avatar`) also validates its value.
5. Add a test in `daemon/tests/test_config.py` (and `test_commands.py` if the
   value is validated).

### Add a TTS engine

1. One module in `daemon/omikomorebi/voice/providers/` with `id`, `label`,
   `installed()`, `health()`, `voices()` and `synthesize(text, opts)` returning
   `base.Synth`. Register it in `providers/__init__.py`.
2. Heavy engines run in a worker: `voice/providers/worker.py` gives the spawn,
   the hello handshake and id-matched requests; ship the program under
   `tools/voice/` and provision its venv/assets from `wire.py voice setup`.
3. Add the engine to the `tts` enum and its knobs block in `config.py`; the
   daemon serialises utterances and chunks the text, so the provider only
   synthesizes one piece.
4. Tests drive a fake worker (`daemon/tests/fixtures/fake_kokoro_worker.py`
   is the shape): never load ONNX or open the mic in a test.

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
   13 lines, plus `move` at index 1 when a spot is known. Config-set pushes
   arrive before the JSON reply, in a fixed order.
5. A high-frequency verb (`pointer`) stays out of the hello replay: re-send
   it periodically, so a reconnected overlay catches up without growing the
   replay.

### Edit or add a character pack

1. Ghostmi: edit `tools/avatars/sources/ghostmi.js`; Omi: **do not edit** the
   vendored files, update the pin in `SOURCE.md` instead.
2. A new pack is a directory `vendor/avatars/<id>/` with `kit.json`,
   `app.json`, and `LICENSE`; add it to `vendor/avatars/index.json`.
3. `app.json` must carry `state_faces` (subset of `schema.STATES`),
   `idle_moods` (calm/balanced/lively, no state face, each mood once),
   `anchors` (`eyeLeft`, `eyeRight`, `mouth`, plus an optional `spin` box for
   an on-demand turn), and `capabilities.motion_styles` (`full` or
   `position`).
4. Run `mise run avatars`, then `mise run check-avatars`. The check runs the
   official player over every mode, its loop and its morphs at every size the
   app draws, and validates the official Omi conformance.
5. Run `mise run previews` and look at `ghostmi-modes.png` plus the strip for
   the mode you touched. A sheet is the shared `Paint.js` mapping, so it is
   what the canvas draws, not a sketch.
6. The daemon reads the packs through `daemon/omikomorebi/avatars.py`; do not
   add a second table in `activity.py`, `commands.py`, or the QML.

### Touch the settings card or the wizard

1. Re-read `qml/plugins/cards/SettingsCard.qml` or `SetupCard.qml` in full
   before editing: they are long, and the layout is column-based.
2. A control used by both cards lives once under `qml/plugins/cards/`: a
   primitive (`ChoiceBtn`, `Picker`, `Field`, `PlayBtn`, …) or a domain row
   (`AvatarPicker`, `VoicePicker`, `HandsFreePicker`, …). Both cards pass
   themselves as the row's `dialect`; never paste a second copy into one card.
3. Keep the card a pure view: emit `patch(...)`, `mute(...)`, or a specific
   signal; do not write the config.
4. A new user-facing setting needs the matching `DEFAULTS` key, a migration
   if it replaces something, and a test.
5. Character changes must pass the live `avatar` push (`root.avatar`) rather
   than trusting a stale `config.avatar`.
6. QML changes need `mise run install` (full shell restart) to be visible.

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

- Edit `vendor/avatars/kits.js`, `vendor/avatars/ghostmi/kit.json`,
  `app.json`, or `conformance.json` by hand.
- Edit the vendored official Omi `kit.json`, `omi.js`, or `LICENSE`.
- Add a second copy of the player under `qml/`.
- Put app tables (`state_faces`, `idle_moods`, anchors) inside `kit.json`.
- Change Ghostmi's geometry as part of an unrelated change.
- Commit `.idea/`, `*.pid`, `.pytest_cache/`, `.ruff_cache/`, or the dev venv.
- Write the live `~/.config/omikomorebi/config.json` from a test or a script.
- Launch the companion through `omarchy-agent`; the plugin/shell owns the
  surface.
- Wake a sleeping character from Settings or any panel. Only a real turn (a
  sent chat message, a successful listen) or the menu's **Wake up** row wakes
  it.
- Add symlinks inside the plugin root.
- Leave a new `qmllint` warning or a new empty test.

## Code style

- Python 3.14, `from __future__ import annotations`, type hints on public
  functions, module docstrings that explain *why*.
- Conventional names: `hyprland`, `placement`, `roaming`, `activity`, `avatars`.
  No "stage" or `behavior.World` leftovers.
- QML: `pragma ComponentBehavior: Bound`, theme colours (`root.foreground`,
  `root.accent`, `root.background`), no hard-coded panel colours; cards are
  pure views.
- Comments explain a decision, not the syntax.
- Keep the README's architecture tables in sync when a module, a setting, a
  pack, or a third-party component changes: README, AGENTS.md, THIRD_PARTY.md
  and the in-app **About** card (`SettingsCard.qml`) are part of the code. Its
  character paragraph and credits list are the ones users actually see, so a
  provenance change (inspiration, licence, vendor) that lands only in a file
  has landed nowhere. The Ghostty note is the cautionary example: it was in
  README and THIRD_PARTY.md for two releases before About said it.
- A new user-facing row in `SettingsCard.qml` also needs its entry in
  `qml/plugins/cards/SettingsIndex.js`; the search index check fails otherwise.

## Where to look

- `README.md` — the public map, usage, and the five display layers.
- `THIRD_PARTY.md` — what is MIT, what is the Omi design, and what is not.
- `vendor/avatars/README.md` — the pack layout and the app metadata.
- `vendor/avatars/omi/README.md` — the official kit's data format and layer
  ownership.
- `daemon/omikomorebi/chat/instructions.md` — the character's runtime
  instructions.
- `vendor/a2ui/README.md` — what the generated A2UI bundle is and how to update
  it; `docs/a2ui.md` — the protocol, the V4 gaps, and the renderer contract.
- `docs/voxtype.md`, `docs/voice-out.md` — STT/TTS design notes;
  `docs/voice-v2-measurements.md` — what the voice stack costs here.
- `docs/voice-pipeline-architecture.md`, `docs/wakeword-openwakeword.md`,
  `docs/tts-kokoro-onnx.md`, `docs/voice-v2-implementation-plan.md` — the
  voice-v2 design set (wake word, Kokoro, worker processes); the contract and
  the shipped record of the implementation phases.
- `docs/wakeword-ghostmi-metrics.md` — the trained openWakeWord head as
  measured; `docs/wakeword-ghostmi-download.md` — the plan for publishing it
  as a hash-pinned download; `docs/wakeword-livekit.md` — the LiveKit-WakeWord
  v2 engine, the four installed models and how they were trained.
- `daemon/omikomorebi/desktop/placement/README.md` — the placement layer's map.
- `qml/plugins/omi/Animations.js` — the per-character state→mode map and holds.
- `qml/plugins/omi/Paint.js` — the kit→pixel mapping the canvas and the checks
  share; `qml/plugins/omi/Face.js` — the diamond mouth's state table;
  `qml/plugins/omi/Gaze.js` — the pointer→gaze vector.
- `tools/avatars/render.js` — frames, morphs and sizes; `face.js` and `gaze.js`
  — the mouth and gaze scenarios; `preview.js` — the sheets.
- `tools/settings.js`, `qml/plugins/cards/SettingsIndex.js` — the settings
  search index and the anchor checks.
- `daemon/omikomorebi/loops.py` — the gaze feed (Hyprland's global cursor at
  4 Hz) next to the desktop, activity, media and listen loops.
