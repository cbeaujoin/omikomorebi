# Architecture

Omikomorebi is two long-lived processes and one data contract between them.
This is the public map: what runs, what the five display layers decide, and
where each piece lives. [Repository layout](repository.md) lists every
directory; [Contributing](contributing.md) covers the checks.

## How it works on this machine

| Stage | What runs | Where it comes from |
| --- | --- | --- |
| Hear you | `voxtype transcribe` on a 16 kHz capture (`voice/ear.py`) | the voxtype plugin already installed |
| Think | your configured agent, in the character's own session (`agent/agentchat.py`); an OpenAI-compatible endpoint is the no-agent fallback (`agent/brain.py`) | resolved at runtime, nothing baked in |
| Speak (optional) | piper, Kokoro-ONNX or Pocket TTS through the provider seam (`voice/speak.py`) | the engine and assets you installed; the daemon only drives workers |
| Draw | QML shapes in the overlay the shell already runs (`Overlay.qml`, `OmiAvatar.qml`) | this repository — the geometry is code |
| Place | Hyprland's IPC socket (`hyprctl` as fallback) → `desktop/hyprland.py` → `desktop/placement/` → `desktop/roaming.py` | this repository |
| React | MPRIS players and the fullscreen window (`desktop/media.py`) | the desktop |

Nothing here is compiled for or pinned to a particular GPU, model, or account.

## Characters and the five display layers

The **character** (`avatar`) is a cross-cutting choice: it selects an
`omi-kit` pack, not a sixth display layer. The five display layers stay
independent of the pack's geometry.

| Layer | Question it answers | Setting | Values |
| --- | --- | --- | --- |
| `animation_library` | Which modes exist? | `avatar` + the pack's kit | Ghostmi's 20 modes; Omi's official 30 modes |
| `placement` | Where can the character sit? | `position_mode` | smart_follow, window_corners, window_perimeter, screen_corners, screen_perimeter, whitespace, free_placement (or manual) |
| `roaming` | Does it move on its own? | `motion_profile` | off, calm 60 s, normal 20 s, energetic 8 s (not smart follow/manual) |
| `activity` | Which face does it show on its own? | `idle_activity` | off, calm, balanced, lively |
| `transit` | How does a move look? | `motion_style` (+ `motion_on`) | calm, bouncy, jelly, rolling, teleport, matrix-stylized, matrix-particle; or instant |

```
avatar ──> animation_library ──> the face on screen
              ▲       ▲
 state_faces ─┘       └─ idle_moods     (the pack's app.json)

Hyprland ──> hyprland.py ──> placement ──> roaming ──> transit
                              (where:      (when: the   (how: the
                               candidates)  dwell)       springs)
```

**`animation_library` — the vocabulary.** Each pack has two files. `kit.json`
is pure `omi-kit` v1 design data: `modes`, pieces, `animations`, `morph`,
`gaze`. `app.json` is ours: `state_faces` maps daemon states to modes,
`idle_moods` names each activity tier, `anchors` locates the eyes, mouth and
(optionally) the spin target for the drawn effects, and `capabilities` says
whether the character may deform, is a solid knockout body, or turns.
The QML player reads `kit.json`; the daemon reads both. A mode is a list of
rectangles in one colour — the ink chosen in Look. A pack may also declare a
`hole` role: those rectangles are erased from the ink (a knockout), which is
how Omi's solid body carries its `>_` face. Ghostmi 0.27.12 does the opposite —
it draws no fill at all, only a `frame` contour plus an `aura` ring at lower
opacity — so its face and drawn effects are ordinary ink. The shared
`Paint.js` names the role; the canvas erases it and the preview sheets mask it
out.

**`placement` — the where.** `desktop/placement/` holds one module per place.
Each exposes `candidates(...)` only: the spots, in the order the place means
(follow preference, clockwise walk, gaps by distance). It also declares
`FOLLOWS_WINDOWS`, `FOLLOWS_CURSOR` and `ROAMS`. The dispatcher adds the
focused monitor, the mapped windows, the final clamp, and the floor fallback;
sleeping uses `empty_corner()` instead, because it is a one-shot tuck, not a
place. Seven places share the same contract: smart follow, window corners,
window perimeter, screen corners, screen perimeter, whitespace and manual.

**`roaming` — the when.** `desktop/roaming.py` owns the dwell clock, the
follow triggers, and the 48 px minimum move. A window switch follows only for
window placements and only when `follow_active` is on; a monitor change follows
any placement; smart follow follows the cursor's nearest **offered** frame stop (the two middle-of-an-edge stops are disabled; see Movement). A cursor
crossing windows never triggers a move. Otherwise the place roams to its next
candidate after the profile's dwell. Nothing moves while asleep, talking,
thinking, with a bubble up, or while a panel is open, and a change during a
panel is followed when it closes. While the pointer is on the character, a
cursor-steered move waits (click safety).

**`activity` — the face on its own.** `desktop/activity.py` picks one activity
by state. `IdleActivity` rotates the moods the active pack's `idle_moods`
level allows — one showing per `hold + 0.62 + 0.22` seconds, never repeating
the current mood; the first poll only arms, so a mood cannot land in the middle
of the hello replay. `SleepingActivity` is quiet. An agent's explicit reaction
is a second gate: `Daemon._deliver` only pushes a mood that the level's pool
allows.

**`transit` — the look of a move.** `Overlay.qml` holds the spring
presets. `calm`, `bouncy`, `jelly` and `rolling` are different spring/damping
pairs; `teleport` collapses a full-motion character to a CRT line, jumps, and
reopens; `matrix-stylized` glides near-critically and glitches the face;
`matrix-particle` is underdamped and dissolves it into points. `motion_on`
switches the transit without changing the cadence.

The pack's `capabilities.motion_styles` gates that. Ghostmi is `full`; Omi is
`position`. For Omi the same spring carries him, but the deformation is zeroed:
jelly and the matrix styles fall back to a position spring, teleport becomes an
instant jump, and the hover breath is off. The stored style is not rewritten,
so switching back to Ghostmi restores the full effect.

The invariants that keep the layers decoupled:

- Changing the profile or the style never mutates the geometry; follow
  triggers still work with roaming off.
- A place owns only its candidates; the roaming policy owns every decision to
  move. No place inherits another's wander, and no `tick` hides in a mode.
- Idle moods are validated against the active pack's level pool. State faces
  are never part of the rotation; the state channel always shows them. A
  refused mood leaves the character on its state face.
- Sleeping stops autonomous movement and the rotation, and locks the position
  until wake.
- A transit style is presentation only; it never chooses a spot.
- Switching the character does not change position, cadence, activity, or the
  stored motion setting.

## The shell (QML)

- `Overlay.qml` — the controller: the overlay surface, the character, the menu,
  the cards, the socket, and the transit styles.
- `qml/plugins/Client.qml` — the socket. Pushed verbs become QML properties;
  ctl replies come back as JSON on the same connection. `avatar` is one of them.
- `qml/plugins/CardShell.qml` — the shared panel window and keyboard shell.
- `qml/plugins/PanelLayout.js` — where the chat and settings sit; they stack at
  the screen edge and stay out of the bars' reserved zones (Hyprland's
  `reserved`, read in `Overlay.qml`).
- `qml/plugins/BubbleLayout.js` — the speech bubble's top/bottom/right/left
  choice; `qml/plugins/Size.js` — the one 160–320 character range.
- `qml/plugins/avatar/OmiAvatar.qml` — the Canvas: the active kit's modes, mood,
  mouth, squash/stretch, the CRT line, and the matrix glitch/dissolve. It reads
  the pack's anchors and capabilities; the kit itself is data.
- `qml/plugins/avatar/Animations.js` — the per-character library: state→mode map,
  groups, holds, and the gallery ordering.
- `qml/plugins/avatar/OmiMenu.qml`, `MenuRow.qml` — the right-click menu.
- `qml/plugins/cards/ChatCard.qml`, `SettingsCard.qml`, `ColorPicker.qml` — the
  chat, the settings sections (including Character), and the ink picker.
- `vendor/avatars/kits.js` — generated: every pack's kit and app table bundled
  for the QML. Do not edit it by hand.

The daemon pushes `state`, `mood`, `move`, `size`, `ink`, `avatar`, `mute`,
`media`, `vanish`, `motion`, `motionon`, `always`, `musicmode`,
`starthidden`, `bubble:<text>`, and `tts:play {...}`. A reconnecting avatar
gets the full state replayed on `hello`; the bubble is on-screen text, not
state, so it is not replayed.

## Avatar packs

```
vendor/avatars/
├── index.json                # installed packs, names, licenses, the default
├── kits.js                   # generated bundle for the QML (do not edit)
├── lib/omi.js                # the official reference player (MIT, pinned)
├── omi/                      # the official character, unmodified
│   ├── kit.json  app.json  conformance.json  omi.schema.json
│   ├── README.md  LICENSE     # upstream license: code MIT, design reserved
│   └── SOURCE.md              # commit, checksums, provenance
└── ghostmi/                  # the original MIT character
    ├── kit.json              # omi-kit v1 data
    ├── app.json              # state faces, idle tiers, anchors, capabilities
    ├── conformance.json      # sampled from the official player
    ├── LICENSE               # MIT
    └── README.md
```

- **One player.** `vendor/avatars/lib/omi.js` is the unmodified official
  reference player. Every pack is `omi-kit` v1, so the same player draws all of
  them. No second player lives under `qml/`.
- **One kit per pack.** `kit.json` is the design. Do not put app decisions in
  it; `app.json` is where the state table, idle tiers, anchors, and motion
  capability live.
- **Ghostmi is ours.** `tools/avatars/sources/ghostmi.js` is the declarative
  source; `tools/avatars/build.js` writes `kit.json`, `app.json`,
  `conformance.json`, and the `kits.js` bundle. `tools/avatars/check.js`
  validates every pack, the official Omi conformance, the bundle, and the
  render invariants.
- **The paint mapping is shared.** `qml/plugins/avatar/Paint.js` turns kit units
  into device pixels for the canvas and for `tools/avatars/render.js`, so the
  checks exercise the shipped formula. `qml/plugins/avatar/Face.js` owns the
  diamond mouth's state table.
- **Omi is upstream.** The official pack's `kit.json`, `omi.js`,
  `conformance.json`, `omi.schema.json`, `README.md`, and `LICENSE` are copied
  verbatim at a pinned commit (`SOURCE.md`). The design is not MIT; see
  [Credits](../README.md#credits).

`mise run vendor:avatars:build` regenerates the generated files; `mise run vendor:avatars:check`
runs the build check, the pack and conformance checks, every mode's render
frames at the sizes the app uses, and the mouth state table. `mise run vendor:avatars:previews`
writes contact sheets and per-mode strips to `/tmp/omikomorebi-previews`.


## The daemon

The package is grouped by feature: **`agent/`** is the conversation stack
(the `~/.agents/skills` links and the model→Omi contract),
**`voice/`** is hearing, speaking, their mute composition, and the dev bench
loader, **`desktop/`** is the desktop layer — reading it (`hyprland`), placing
Omi (`position`), deciding when he moves (`motion`), the face he shows on his
own (`activity`), and the installed pack registry (`avatars`) — and
**`setup/`** is the first-load wiring behind `omikomorebi-wire`.
The daemon's plumbing and shared state stay at the top. It is stdlib-only.

| Module | Behaviour |
| --- | --- |
| `server.py` | The `Daemon`: owns the unix socket (`$XDG_RUNTIME_DIR/omikomorebi.sock`) and its clients, replays the full state to an avatar on `hello` (including `avatar`), and holds the shared state. `start()` also removes a pre-1.1.1 managed `opencode.json` once, on an exact byte match only (see `agent/legacy.py`). `ask` sends the turn into the character's agent session and delivers the reply as the bubble (`_speak` runs voice-out on its own thread); `listen` runs the ears and then `ask`. |
| `commands.py` | The whole ctl surface, one JSON line in, one JSON line out: a verb table (`ask`, `listen`, `say`, `config`, `config set`, `setup done`, `agent pick`, `mute`, `place`, `chat`, `forget`, `tts test`, `status`, `cancel`, `panel`, `size`, `tts`, `reset`, `backend`, `set`, `ping`) with `handle()` as the only entry point. The terminal, the settings card, and the bar all speak this one dialect. |
| `config.py` | `~/.config/omikomorebi/config.json`, the single source of truth: `DEFAULTS`, atomic `update()` (nested dicts merge, scalars replace), `enabled()` (voice is on = tts ≠ off and voice not muted), `set_provider`; `reply.speak` decides whether the agent's reply is voiced, `language` is the character's reply language, and `onboarded` plus `onboarding_version` gate the first-run wizard (written only by `setup done`, so a restart of the same version stays quiet and a plugin update offers setup once). The display settings are `position_mode`, `idle_activity`, `motion_profile`, and `motion_style` (plus the visual `motion_on` switch); `avatar` selects the character pack. An older file's `position`/`world`/`world_dwell`/`motion` are translated once on read. |
| `desktop/avatars.py` | The installed pack registry: reads `vendor/avatars/index.json`, `kit.json`, and `app.json`; normalizes an unknown avatar to the default; exposes `state_faces`, `idle_moods`, `modes`, and `hold` per character. The daemon has no second copy of the tables. |
| `loops.py` | The eight background clocks. `activity_loop`: a ~1 s poll that lets the idle rotation show the next mood; sleeping stays quiet. `gaze_loop`: reads Hyprland's global cursor at 4 Hz (re-sent every 2 s when still) so the eyes can follow the pointer over a click-through overlay. `desktop_loop`: one snapshot per 2 s tick — `Roaming.decide` follows the placement's declared triggers, roams after the profile's dwell, and the loop pushes the move. `always_loop`: runs `ear.stream` (the VAD capture) while Always listen is on, not muted, the character is idle, no phrase is in flight, no ear-blocking panel is open (settings, setup, the menu — the chat does not count), and the wake ear is not armed (one capture loop, one microphone). `ptt_loop`: reapplies the runtime push-to-talk key every 30 s, so a compositor reload that dropped it heals. `wake_loop`: every 0.5 s asks `voice/wake.py` whether the wake worker should be armed, so a crash is retried off the socket path and a mute releases the microphone quickly. `media_loop`: MPRIS + fullscreen every 3 s; pushes `vanish`/`media` and engages/releases the media mutes. `agent_loop`: the chat queue — it drains pending chat turns one at a time (the turn lock serialises them) and reports a failed turn in the chat. |
| `state.py` | The state file (`$XDG_STATE_HOME/omikomorebi/state.json`) the bar reads when the socket is down, written atomically. It carries `state`, `bubble`, and `avatar`, so the bar draws the right character too. |
| `agent/agents.py` | Omarchy's agent contract: `default_agent()` reads the user's choice live, `resolve()` applies the `agent` setting over it (adopting an installed default once), and the table holds what Omi needs to drive each agent headlessly plus the reasoned `INTERACTIVE_ONLY` list. `tests/test_agents.py` checks both against the live menu and `omarchy-agent`. `catalogue()` is the settings card's list. |
| `agent/brain.py` | The no-agent fallback: resolves an OpenAI-compatible endpoint and asks it for one strict JSON pet object. The normal voice path goes through the agent session instead; the Brain keeps Omi answering when no agent is drivable, and powers `omikomorebi-ctl --loopback`. |
| `agent/agentchat.py` | The character's own chat session — never the user's current one. OpenCode: a dedicated session named after the active character in the `agent_dir` workspace, created and read through OpenCode's service API, remembered in `$XDG_STATE_HOME/omikomorebi/chat.json`. Other agents: their non-interactive mode runs in the same folder, and the daemon keeps the transcript there. |
| `agent/contract.py` | The only gate between the model and Omi: the shared state vocabulary (`offline`, `idle`, `listening`, `transcribing`, `thinking`, `speaking`, `sleeping`, `error`), the mood set, text flattened and bounded to 240 characters, unknown moods/expressions/actions dropped. The contract is `daemon/schemas/instruction.schema.json`. |
| `agent/legacy.py` | The frozen tombstone of the deleted `agent/policy.py`: a byte-exact copy of the managed `<agent_dir>/opencode.json` pre-1.1.1 daemons wrote, and `remove_if_managed()` — unlink on an exact byte match only, never merge, never rewrite. `Daemon.start()` calls it once. |
| `agent/skills.py` | The `~/.agents/skills` links: ours at the plugin's `agent/skills/`, Omarchy's, and the optional Mocchi pack. Never copies, never replaces a real folder or a foreign link, heals only its own dangling links, and `skills: off` creates nothing. |
| `agent/instructions.md` | The editable contract (content, not code): the JSON envelope, the no-questions rule, the character's voice, and a standing-answers section. It is written to the workspace as `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and carried inline in the first turn of a session. |
| `voice/ear.py` | The ears: 16 kHz mono capture (`pw-record` or `arecord`, the source discovered via pactl/wpctl). `hear()` records one shot and transcribes it; `stream()` is the Always listen capture with a pure-Python RMS VAD. `transcribe()` calls `voxtype transcribe` with a per-call config that writes the language to voxtype's active engine key (`config schema --json` supplies the picker's choices), then falls back to `whisper`/`whisper-cli` and a `WHISPER_API_BASE` endpoint. |
| `voice/ptt.py` | Push to talk: the held-key capture state machine. `start()` takes the shared busy slot and records; `stop()` (the key's release) transcribes and asks. It pauses an armed wake ear for the hold (resumed on release), and refuses while another turn holds the slot or Omi is thinking/speaking, and the chat's cancel drops the phrase. It also owns the key's lifecycle: `tick()` installs/removes it and `shutdown()` takes it back. |
| `voice/speak.py` | Voice-out facade: the provider seam (`provider()`, `chunk_texts()`, `synthesize()`), the shared `envelope()` mouth curve and `play()` sink. Everything raises on failure; the caller skips. |
| `voice/providers/` | The engines behind that seam: `piper.py` (binary, voices, install probe), `kokoro.py` and `pocket.py` (worker clients, assets, keep-warm), `worker.py` (the NDJSON child-process client the worker engines share) and `base.py` (the `Synth` hand-off). A streaming engine registers here without `server.py` learning its name. |
| `voice/mutes.py` | Mute composition: the config's `muted` booleans are the baseline; holders add on top — `sleep` holds both keys while the character is asleep, `media` holds whatever the media settings ask for while music plays. A release recomputes from the baseline, so a user write mid-hold survives. |
| `desktop/hotkey.py` | The push-to-talk key, installed at runtime with `hyprctl eval` and never written into `~/.config/hypr`. Follows Omarchy's `o.bind_hold` recipe: a press bind and a transparent, non-consuming release bind, both described so `hyprctl binds` can tell ours from a user's F8. Key and modifier mask are matched together (Omarchy's SUPER+mouse:272 drag is not our bare mouse:272), a mouse button's press is non-consuming so the click still reaches the window, and a foreign bind wins — PTT then has no key. |
| `desktop/hyprland.py` | The only place that reads Hyprland, over its request socket with `hyprctl` as the fallback (no process per read): `available()`, `snapshot()` (clients, monitors, active window), `active()`, `monitor()`, `cursor()` (for the gaze and smart follow), and `inside()` (the click-safe guard). Pure reads, no policy. |
| `desktop/placement/` | The seven places. Each module exposes `candidates(...)` and the `FOLLOWS_WINDOWS` / `FOLLOWS_CURSOR` / `ROAMS` flags; `__init__.py` resolves the monitor, filters on-screen spots, picks a follow (nearest or cursor) or the next roam, and falls back to the floor. `common.py` holds the geometry, window frame/corners, perimeter stops, whitespace gaps, overlap scoring, and the sleep tuck. |
| `desktop/roaming.py` | The `Roaming` class: current spot, dwell clock, active-window and monitor tracking, the cursor target for smart follow, and the click-safe guard. `decide()` follows where the place declares, roams after the profile's dwell (off/calm 60 s/normal 20 s/energetic 8 s), skips moves under 48 px, and waits while a panel, a bubble, sleep or the pointer holds it. `on_move()` adopts a user drag. |
| `desktop/activity.py` | The autonomous face. `IdleActivity` rotates the moods the `idle_activity` level allows (the kit's `idle_moods` table, cumulative: calm 4, balanced 13, lively 23; state faces are never listed; `off` rotates nothing), one showing per `hold + 0.62 + 0.22` s, never repeating the current mood; the first poll arms instead of showing. `SleepingActivity` is quiet; an open panel pauses the rotation. `hold()` mirrors `Animations.hold()` from the kit's authoring file. |
| `desktop/media.py` | `status()` → `{kind: none/music/video, fullscreen: bool}`: any MPRIS player at `Playing` (a video player counts as video when its track is a video file, or a stream it shows in a window) plus Hyprland's fullscreen active window. |
| `setup/wire.py` | The code behind `omikomorebi-wire`: links the CLI and the systemd user unit (never copies), respects the `service-off` marker, and provisions the optional voice/wakeword engines. Idempotent because the shell calls it on every load. |

