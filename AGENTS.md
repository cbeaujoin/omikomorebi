# AGENTS.md — working on Omikomorebi

This file is for coding agents (OpenCode, Claude Code, Codex, …) editing this
repository. It is **not** the character's runtime instruction file: the agent
the companion talks to receives `daemon/omikomorebi/agent/instructions.md`,
which is written into its workspace as `AGENTS.md`. This one is about the code.

The public map of the project is [docs/architecture.md](docs/architecture.md);
[README.md](README.md) is the landing page. Read the map first; this file is
the working contract.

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
- **Omi is the default character.** `vendor/avatars/index.json` is the source:
  `tools/avatars/build.js` stamps `Kits.defaultAvatar` from it and the daemon
  falls back to it for an unknown id; `config.DEFAULTS["avatar"]` must agree.
  A stored choice is never overwritten.
- **One player.** `vendor/avatars/lib/omi.js` is the unmodified official
  reference player. Do not add a second `omi.js` under `qml/`, and do not edit
  the vendored copy.
- **The workspace policy is plugin-owned.** `daemon/omikomorebi/agent/policy.py`
  writes `<agent_dir>/opencode.json` whole (OpenCode V2 `permissions` rules)
  and removes only the exact file it wrote. Never merge into a user config;
  leave a foreign file alone. `agent_ask` is the setting, applied on startup
  and on every config change.
- **The paint mapping and the mouth table are shared.** `qml/plugins/avatar/Paint.js`
  is the only kit→pixel formula (whole-cell scale, pixel snapping, the one-pixel
  frame clamp, the `hole` knockout role); `qml/plugins/avatar/Face.js` is the only
  place that decides whether the diamond mouth shows (including its wait for a
  spin to land); `qml/plugins/avatar/Gaze.js` is the only pointer→gaze mapping.
  Never inline a second copy in the QML or in a tool: `tools/avatars/render.js`,
  `face.js` and `gaze.js` load these files.
- **Omi is upstream; Ghostmi is ours.** `vendor/avatars/omi/` is copied
  verbatim at the commit in `SOURCE.md`. The Omi design is **not** MIT. Ghostmi
  is an original MIT design; its source is
  `tools/avatars/sources/ghostmi.js`, not the generated JSON.
- **Never hand-edit generated data.** `vendor/avatars/kits.js` and
  `vendor/avatars/ghostmi/{kit.json,app.json,conformance.json}` are written by
  `node tools/avatars/build.js`. Edit the source, rebuild, commit both.
- **The daemon is stdlib-only.** Do not add a runtime dependency. `pytest` is
  the only thing in `daemon/requirements.in`, and it lives in the dev venv.
  Heavy voice engines run as **worker processes** (numpy/onnxruntime/torch live
  in the provisioned 3.13 venv): `voice/providers/worker.py` is the client,
  `tools/voice/tts/kokoro/kokoro_worker.py`,
  `tools/voice/tts/pocket/pocket_worker.py` and
  `tools/voice/wake/wakeword/wake_worker.py` are the programs, and the daemon
  only ever writes JSON lines to them. The umbrella tree is `tools/voice/`:
  `bench/` (dev probe), `workers/` (shared runtime pins), `tts/kokoro/`,
  `tts/pocket/` and `wake/wakeword/` (engine-owned tooling).
- **The voice bench is dev tooling, not an Omi feature.** Its meter, gate,
  summary and CLI live in `tools/voice/bench/`; `daemon/omikomorebi/voice/probe.py`
  is the only loader and `daemon.stats` the only call surface. Keep new spans
  as no-op-by-default `probe` calls at the existing voice call sites. Never
  add an `instrumentation` config key, a settings row, a `omikomorebi-ctl`
  verb or a runtime dependency for it; `voice-stats` is a tool-owned verb
  reached through the loader's dispatch fallback, not `_VERBS`. Read
  `tools/voice/bench/README.md` before changing the voice path.
- **The avatar renderer is `qml/plugins/avatar/`, not `omi/`.** `omi/` is only
  the upstream character kit under `vendor/avatars/omi/`; the QML folder draws
  any installed kit. Keep the two names distinct.
- **Agent code and assets are grouped too.** The runtime is
  `daemon/omikomorebi/agent/` (agents, brain, chat, contract, policy, skills); the
  plugin's skill lives in the root `agent/` tree (`agent/skills/`), and agent
  docs go under `docs/agent/`. Do not put new agent tooling back in `tools/`
  or a new agent doc at the `docs/` root.
- **Host integrations are snippets, not installs.** `integrations/` holds
  copy-paste fragments for config files the host owns, grouped by the system
  that owns the destination (`integrations/hyprland/bindings.lua`,
  `integrations/omarchy/menu.jsonc`). Nothing links or writes them: `setup/wire.py`
  installs only `bin/omikomorebi-ctl`, `bin/omikomorebi-wire` and
  `systemd/omikomorebi.service`. Keep
  that distinction — do not fold `bin/` or `systemd/` into `integrations/`, or
  call these files "installed".
- **No symlinks inside the plugin root.** `omarchy plugin validate` (the gate)
  rejects them. The dev venv is at `~/.venvs/omikomorebi`, outside the repo.
- **Skills are links outside the plugin.** `agent/skills.py` links
  `~/.agents/skills/<name>` at the plugin's own `agent/skills/` and at Mocchi's
  checkout: never copies, never replaces a real folder or a foreign link, and
  heals only its own dangling links. The default is `skills: off`, so nothing
  outside the plugin is touched until the user switches it on. `HOME` is
  sandboxed in tests because `~/.agents/skills` is HOME-based. Omarchy's own
  skills are never linked from here: their roster is *discovered* from
  `$OMARCHY_PATH/default/agents/skills` (`omarchy_skills()`, with
  `OMARCHY_FALLBACK` when the tree is absent), so a skill Omarchy adds later
  appears without an Omi release.
- **Startup writes only to the character's own workspace.** The instruction
  files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) are written when the agent
  folder is the default one, or when the file already carries the managed
  header; a user-chosen workspace never gains a file it did not have, and a
  foreign file is never replaced. The headless agents get no allow-all flag
  unless *ask before acting* is off (`agents.ALLOW_ALL`); while it is on,
  Claude's prompts go to the chat card through `daemon/omikomorebi/agent/approve_mcp.py`
  (`agentchat.APPROVAL_AGENTS`). The chat text reaches them on stdin or
  through a `0600` file, never in argv.
- **Mocchi is optional, and installed only from Settings.** `install_mocchi()`
  runs `omarchy plugin add …` *without* `--yes` or `--enable` (files only, no
  bar icon), then links. The chat must never install it: `instructions.md` offers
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
- **Approvals are polkit's, never the socket's.** `commands` calls
  `polkit.authorize()` before an allow/always, before turning `agent_ask` off,
  and before picking an agent with no approval step; denying needs no prompt.
  A client's identity is not a boundary (peer credentials, argv, cgroup, a
  compositor surface and a launch record were each bypassed by a same-user
  process), so never accept a privileged transition on the socket's word. The
  action file lives in `polkit/` and is installed root-owned by the user
  (`omikomorebi-wire polkit install`); without it an allow is refused with the
  reason, and the card must say so.
- **The plugin is built against a named Omarchy, and its core surfaces are
  registered.** `docs/compatibility.md` lists every Omarchy and Hyprland
  surface the plugin reads or calls, what each release changed under us, and
  the runbook for the next bump. The plugin detects features, never a version
  (`omarchy version` prints one — `4.6.0-1` — but a partial upgrade and a patch
  bump both lie about features): the current Omarchy and the two before it stay
  supported, and a surface that is missing switches one feature off with a
  visible note, never a crash. A new Omarchy is a dated history section
  there — what changed upstream, what we changed, what covers it now — plus a
  CHANGELOG line, never a silent fix; touching a probe, an `omarchy-*` call, a
  manifest key or a `qs.*` import means checking the register in the same
  commit.

## The dev loop

| Task | Command | When |
| --- | --- | --- |
| List tasks | `mise tasks` | |
| Build the dev venv | `mise run setup` | once per checkout |
| All tests | `mise run test` | after Python changes |
| Daemon tests only | `mise run daemon:test` | after a daemon-only change |
| Social preview GIF | `mise run preview:gif` | after changing the storyboard or brand copy |
| Feature tour GIF | `mise run preview:tour` | after changing the tour storyboard |
| Voice-bench tests only | `mise run voice:test` | after a bench-only change |
| Marketplace gate | `mise run qml:lint` | after QML/manifest changes |
| Settings index | `mise run qml:settings:check` | after adding a Section or a search entry |
| Size range | `mise run qml:size:check` | after touching `Size.js`, the slider, the wheel or the drag |
| Speech bubble | `mise run qml:bubble:check` | after touching bubble placement |
| Card placement | `mise run qml:panel:check` | after touching `PanelLayout.js` or the card margins |
| Chat Markdown | `mise run qml:chat:check` | after touching `ChatText.js` or how the chat renders a reply |
| Keyboard / a11y | `mise run qml:keyboard:check` | after touching a shared control (`ChoiceBtn`, `PlayBtn`, `RecBtn`, `IconAction`) |
| Regenerate avatar data | `mise run vendor:avatars:build` | after editing `tools/avatars/sources/` |
| Avatar checks | `mise run vendor:avatars:check` | after a pack/source change |
| Preview sheets | `mise run vendor:avatars:previews` | after a visual change |
| All generated bundles | `mise run vendor:build` / `mise run vendor:check` | after changing a generator |
| Wake-word venv | `mise run voice:wake:setup` | once before the first training run |
| Pocket TTS check | `mise run voice:tts:pocket:check` | after editing `tools/voice/tts/pocket/` (no install; its tests also run in `check`) |
| Provision Pocket TTS | `mise run voice:tts:pocket:setup` | once to add CPU torch and pinned assets to the shared voice venv |
| Verify Pocket assets | `mise run voice:tts:pocket:verify` | after a Pocket setup or asset change |
| Train the Ghostmi wake word | `mise run voice:wake:train` | after editing `tools/voice/wake/wakeword/` (CPU, ~30 min; not in `check`) |
| Install a trained wake word | `bin/omikomorebi-wire wakeword install <dir>` | after `mise run voice:wake:train` |
| Read voice bench counters | `mise run voice:bench:read [--json]` | while tuning the wake→TTS path (dev daemon only) |
| Everything | `mise run check` | before proposing a commit |
| Deploy + restart | `mise run install` | QML/manifest/data change |
| Read shell logs | `mise run log` | when the UI misbehaves |
| Rescan the registry | `mise run rescan` | manifest/panel changes only |
| Drive the daemon | `mise run ctl status` | when checking behaviour |

- Task names mirror the tree: `<area>:<subsystem>:<action>` —
  `voice:wake:*` (future voice tooling: `voice:stt:*`, `voice:tts:*`),
  `qml:*:check`, `vendor:avatars:*`. Whole-tree meta tasks (`setup`, `test`,
  `check`, `install`, `log`, `rescan`, `ctl`) stay unprefixed. Every renamed
  task still has its old name as a mise alias (`mise run gate` works), but new
  docs and scripts should use the canonical names. Tasks that wrap a CLI
  without a `usage` spec forward extra arguments unchanged
  (`mise run voice:bench:read --json`); do not template a nonexistent
  `{{args}}` variable into `run`.
- `mise run install` rsyncs the checkout into the plugin directory (with
  `--delete`), drops a byte-identical unit copy this task made earlier, links
  the unit through the plugin's own wiring, restarts the daemon, and restarts
  the shell. It excludes `.git`, `*.pid`, `.venv` and the caches. `mise.toml`'s
  `[env]` sets `OMIKOMOREBI_INSTALL_OVER_GIT=1`, because the development
  loop syncs over the marketplace's checkout on purpose; the task itself still
  refuses that for anyone who does not opt in.
- `mise run check` is the gate that matters: tests + `omarchy plugin validate`
  + Qt 6 `qmllint` + `vendor:avatars:check` (packs, render frames, face table)
  + `qml:settings:check` (search anchors) + `qml:size:check` (the shared
  160–320 range) + `qml:bubble:check` + `qml:chat:check` (the chat's
  Markdown renderer: escaping, theming, no image fetch) + `qml:keyboard:check`
  (Tab, Return/Space and accessible names on the shared controls) +
  `qml:panel:check` (a card opens beside Omi, never under a bar). Run it
  before saying a change is done.
- A **new** `qmllint` warning is a regression, and the gate fails on it:
  `tools/qml/lint.js` compares qmllint's JSON report with
  `tools/qml/qmllint-baseline.json`. Fix the warning; after fixing known ones,
  shrink the baseline with `mise run qml:lint:baseline`. The baseline is
  measured on Omarchy 4.6, which is the shell tree `qs.Commons`/`qs.Ui`
  resolve from: an older shell tree has different known warnings, so on 4.5
  regenerate it there rather than treating the difference as regressions.
- A binding to a property that does not exist (`Could not find property …`)
  fails the whole QML document at load — the overlay then never creates its
  layer surface — so the gate always fails on it, baseline or not.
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
4. `commands._config_set` rejects keys not in `DEFAULTS` and the three
   companion-owned keys (`agent_dir`, `onboarded`, `onboarding_version`); keep
   that gate. The wizard writes the last two only through the `setup done`
   verb, which also records the manifest version so a restart does not reopen
   setup. A key with a closed value set (like `avatar`) also validates its value.
5. Add a test in `daemon/tests/test_config.py` (and `test_commands.py` if the
   value is validated).

### Add a TTS engine

1. One module in `daemon/omikomorebi/voice/providers/` with `id`, `label`,
   `installed()`, `health()`, `voices()` and `synthesize(text, opts)` returning
   `base.Synth`. Register it in `providers/__init__.py`. Pocket TTS follows
   this worker path in the existing venv (see
   `docs/voice/tts/tts-pocket.md`); do not add a second venv or a binary build.
2. Heavy engines run in a worker: `voice/providers/worker.py` gives the spawn,
   the hello handshake and id-matched requests; ship the program under its
   engine folder in `tools/voice/` and provision its venv/assets from
   `omikomorebi-wire voice setup` (or `voice pocket setup` for Pocket's CPU-index
   install).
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
   line in, one JSON line out. Development-only bench verbs are the exception:
   they belong in `tools/voice/bench/meter.py` and are reached through
   `probe.verb()`, so Omi's user-facing verb table stays unchanged.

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
3. `app.json` must carry `state_faces` (subset of `contract.STATES`),
   `idle_moods` (calm/balanced/lively, no state face, each mood once),
   `anchors` (`eyeLeft`, `eyeRight`, `mouth`, plus an optional `spin` box for
   an on-demand turn), and `capabilities.motion_styles` (`full` or
   `position`).
4. Run `mise run vendor:avatars:build`, then `mise run vendor:avatars:check`. The check runs the
   official player over every mode, its loop and its morphs at every size the
   app draws, and validates the official Omi conformance.
5. Run `mise run vendor:avatars:previews` and look at `ghostmi-modes.png` plus the strip for
   the mode you touched. A sheet is the shared `Paint.js` mapping, so it is
   what the canvas draws, not a sketch.
6. The daemon reads the packs through `daemon/omikomorebi/desktop/avatars.py`; do not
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
  `root.accent`, `root.background`, `root.urgent` for errors and recording),
  no hard-coded panel colours; text takes the shell's font through the card's
  `fontFamily` and `fontPx(n)` (n is the design size at the default 12 px
  base); cards are pure views.
- Comments explain a decision, not the syntax.
- Keep the public docs in sync when a module, a setting, a pack, or a
  third-party component changes: `README.md` (landing page), `docs/`
  (architecture, usage guides, credits), AGENTS.md, THIRD_PARTY.md and the
  in-app **About** card (`SettingsCard.qml`) are part of the code. The About
  card's character paragraph and credits list are what users see, so a
  provenance change (inspiration, licence, vendor) that lands only in a file
  has landed nowhere. The Ghostty note is the cautionary example: it was in
  README and THIRD_PARTY.md for two releases before About said it.
- A new user-facing row in `SettingsCard.qml` also needs its entry in
  `qml/plugins/cards/SettingsIndex.js`; the search index check fails otherwise.

## Release and PR

- Work happens on `dev`. Every pull request targets `master` and is **squashed**
  on merge: one commit per release.
- A release bumps the version in the three places that must agree:
  `manifest.json` (`version`), the README badge, and a dated `CHANGELOG.md`
  section. The tag (`v<version>`) is cut on `master` after the merge, together
  with the release.
- Before opening the PR: `mise run check` green and the tree clean. The PR
  body names the version and highlights the changelog.
- The marketplace validates the **exact commit SHA**
  (plugins.omarchy.org/publish.html): never force-push an open PR; fixes land
  as new commits until the merge.
- After the merge and the tag: request the listing update through the
  marketplace's verify-plugin template (omacom/omarchy-plugin-marketplace),
  and confirm the installed plugin matches the tag.
- The marketplace checklist the gate already covers: the manifest at the
  repository root, a README with install/usage/removal, LICENSE, no symlinks,
  `omarchy plugin validate`, and Qt 6's `qmllint`.

## Where to look

- `README.md` — the landing page: pitch, install, the 30-second tour, and a
  short Usage.
- `docs/README.md` — the documentation index.
- `docs/architecture.md` — the public map: the processes, the five display
  layers, the shell, the packs, and the daemon.
- `docs/compatibility.md` — the Omarchy/Hyprland register: every core surface
  the plugin reads, what each release changed under it, and the bump runbook.
- `docs/repository.md` — every directory and what owns it.
- `docs/contributing.md` — the tests and the gate, a feature PR, and review
  with your own agent.
- `docs/usage/` — chat and skills, settings, placement, the CLI.
- `docs/characters.md`, `docs/security.md`, `docs/troubleshooting.md`,
  `docs/credits.md` — character provenance, the privacy model, failure modes,
  and credits.
- `THIRD_PARTY.md` — what is MIT, what is the Omi design, and what is not.
- `integrations/` — optional snippets for host-owned config (Hyprland binding,
  Omarchy menu); shipped but never auto-installed.
- `vendor/avatars/README.md` — the pack layout and the app metadata.
- `vendor/avatars/omi/README.md` — the official kit's data format and layer
  ownership.
- `agent/` — the agent assets: the plugin's own
  `agent/skills/omikomorebi/SKILL.md` (the daemon side is
  `daemon/omikomorebi/agent/`).
- `daemon/omikomorebi/agent/instructions.md` — the character's runtime
  instructions.
- `docs/voice/README.md` — the index of every voice doc (and the dev bench);
  voice docs mirror `tools/voice/`, so a new one goes in `pipeline/`,
  `stt/`, `tts/` or `wake/`, never at the old `docs/` root.
- `docs/voice/pipeline/voice-pipeline-architecture.md` — end-to-end flow, budgets
  and §10 (how to observe it with the bench);
  `docs/voice/pipeline/voice-v2-implementation-plan.md` — phases, files, tests;
  `docs/voice/pipeline/voice-v2-measurements.md` — what the voice stack costs here.
- `docs/voice/stt/voxtype.md`, `docs/voice/tts/voice-out.md` — STT/TTS design notes;
  `docs/voice/tts/tts-kokoro-onnx.md` — the provider seam and Kokoro-ONNX;
  `docs/voice/tts/tts-pocket.md` — the phase-8 Pocket TTS worker in the
  existing voice venv (implemented, unreleased).
- `docs/voice/wake/wakeword-openwakeword.md` — wake word and Ghostmi training;
  `docs/voice/wake/wakeword-livekit.md` — the v2 engine and its four models;
  `docs/voice/wake/wakeword-ghostmi-metrics.md` — the trained head as measured;
  `docs/voice/wake/wakeword-ghostmi-download.md` — the pinned-download plan.
- `tools/voice/bench/README.md` — the development-only latency/RSS/counter
  probe; `daemon/omikomorebi/voice/probe.py` is the tiny loader, not the feature.
- `daemon/omikomorebi/desktop/placement/README.md` — the placement layer's map.
- `qml/plugins/avatar/Animations.js` — the per-character state→mode map and
  holds; `OmiAvatar.attention` overlays the kit's warning face while a
  permission waits, so the cue is on the character too.
- `qml/plugins/avatar/Paint.js` — the kit→pixel mapping the canvas and the checks
  share; `qml/plugins/avatar/Face.js` — the diamond mouth's state table;
  `qml/plugins/avatar/Gaze.js` — the pointer→gaze vector.
- `tools/avatars/render.js` — frames, morphs and sizes; `face.js` and `gaze.js`
  — the mouth and gaze scenarios; `preview.js` — the sheets.
- `tools/qml/settings.js`, `qml/plugins/cards/SettingsIndex.js` — the settings
  search index and the anchor checks.
- `tools/preview/` — the generators for the root `preview.gif` social/marketplace
  card and the `docs/assets/tour.gif` feature tour.
- `daemon/omikomorebi/notify.py` — the one desktop notification Omi sends (a
  pending permission), and its `Answer` action.
- `daemon/omikomorebi/desktop/agentwin.py` — the agent window's memory: focus
  the window that is already open, or launch one and focus it once.
- `daemon/omikomorebi/loops.py` — the gaze feed (Hyprland's global cursor at
  4 Hz) next to the desktop, activity, media and listen loops.
