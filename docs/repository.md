# Repository layout

The tree below is the whole project; the daemon module table in
[Architecture](architecture.md#the-daemon) goes deeper on the Python side.

```
omikomorebi/                        # the plugin root Omarchy loads
├── manifest.json                   # id, kinds, entryPoints, bar-widget metadata
├── Overlay.qml                     # controller: overlay surface, Omi, menu, cards, socket
├── BarWidget.qml                   # top-bar widget: state face + label, summon/close
├── integrations/                   # optional host-config snippets (never auto-installed)
│   ├── hyprland/bindings.lua       # → ~/.config/hypr/bindings.lua
│   └── omarchy/menu.jsonc          # → ~/.config/omarchy/extensions/omarchy-menu.jsonc
├── agent/                          # the umbrella for everything agent-related
│   └── skills/omikomorebi/SKILL.md # the plugin's own skill (linked into ~/.agents/skills)
├── qml/
│   └── plugins/                    # the views (the controller injects the daemon state)
│       ├── Client.qml              # the socket: pushed verbs → QML properties
│       ├── CardShell.qml           # shared panel window + keyboard shell for the cards
│       ├── ChatWindow.qml          # the chat as a normal, movable window (float/dock)
│       ├── PanelLayout.js          # one layout(ctx): where chat/settings sit
│       ├── BubbleLayout.js         # top/bottom/right/left speech bubble
│       ├── Size.js                 # the 160–320 range shared by every input
│       ├── avatar/                  # the avatar renderer: canvas, animation, paint, gaze
│       │   ├── OmiAvatar.qml       # the Canvas: kit faces, mood, mouth, squash/stretch
│       │   ├── Animations.js       # the animation library: state→face map, groups, holds
│       │   ├── Paint.js            # kit→pixel mapping shared with the render checks
│       │   ├── Face.js             # the diamond mouth's state table
│       │   ├── Gaze.js             # the pointer→gaze vector
│       │   ├── OmiMenu.qml         # the right-click menu (pure view, in the overlay window)
│       │   └── MenuRow.qml         # one menu row
│       └── cards/
│           ├── ChatCard.qml        # the character's own session transcript + composer
│           ├── SettingsCard.qml    # the section menu + Look/Movement/Behavior/Voice/Media/Agent/Animations/About
│           ├── SetupCard.qml       # the five-page first-run wizard
│           ├── SettingsIndex.js    # the settings search index (tools/qml/settings.js checks it)
│           └── ColorPicker.qml     # the ink picker
├── daemon/                         # the Python bridge daemon (separate process)
│   ├── run.py                      # entry: from omikomorebi.server import Daemon
│   ├── requirements.in             # dev toolchain the venv holds (the daemon is stdlib-only)
│   ├── schemas/
│   │   └── instruction.schema.json # the model→avatar contract (agent/contract.py enforces it)
│   ├── tests/                      # pytest suite, sandboxed per test (conftest.py)
│   └── omikomorebi/                # the package
│       ├── server.py               # socket, clients, hello replay, lifecycle, ask/listen
│       ├── commands.py             # the ctl verb table (one handle())
│       ├── loops.py                # the clocks: activity / gaze / desktop / always-listen / ptt / wake / media / agent
│       ├── config.py               # ~/.config/omikomorebi/config.json, the source of truth
│       ├── state.py                # state.json the bar reads when the socket is down
│       ├── setup/                  # first-load wiring behind omikomorebi-wire
│       │   └── wire.py             # the CLI link, the user service, voice provisioning
│       ├── agent/                  # the agent/conversation stack
│       │   ├── agents.py           # Omarchy's agent catalogue + headless argv
│       │   ├── brain.py            # resolves the LLM endpoint; asks for strict JSON
│       │   ├── agentchat.py        # the character's own session / headless transcript
│       │   ├── legacy.py           # the frozen legacy opencode.json, removed once on exact bytes
│       │   ├── contract.py         # the model→Omi gate (normalize, states, moods)
│       │   ├── skills.py           # ~/.agents/skills links: ours, Omarchy's, Mocchi's
│       │   └── instructions.md     # the agent contract: envelope, no questions, voice, FAQ
│       ├── voice/                  # hearing, speaking, and their mutes
│       │   ├── ear.py              # 16 kHz capture, RMS VAD, voxtype transcription
│       │   ├── ptt.py              # the held-key capture: start/stop, key lifecycle
│       │   ├── speak.py            # the provider seam, chunker, envelope, playback
│       │   ├── welcome.py          # localized welcome lines for the TTS sample
│       │   ├── probe.py            # the only link to tools/voice/bench (dev only)
│       │   ├── paths.py            # the voice data dir (models, venv, wakewords)
│       │   ├── wake.py             # the wake ear: arm/pause/backoff + events
│       │   ├── providers/          # one module per TTS engine
│       │   │   ├── base.py         # the Synth hand-off (wav, rate, duration)
│       │   │   ├── worker.py       # the NDJSON child-process client
│       │   │   ├── piper.py        # piper binary, voices, install probe
│       │   │   ├── kokoro.py       # Kokoro worker: assets, voices, keep-warm
│       │   │   └── pocket.py       # Pocket worker: pinned assets, keep-warm
│       │   └── mutes.py            # baseline + holders (sleep, media)
│       └── desktop/                # the desktop the character moves in
│           ├── avatars.py          # the installed packs: state faces, idle tiers, holds
│           ├── hotkey.py           # the runtime push-to-talk bind (no ~/.config writes)
│           ├── hyprland.py         # hyprctl geometry + the cursor
│           ├── placement/          # where the character can sit (one file per place)
│           │   ├── __init__.py     # candidates()/follow()/next() + the registry
│           │   ├── README.md       # the placement layer's own map
│           │   ├── common.py       # geometry, window frame/corners, gaps, the floor
│           │   ├── smart_follow.py # cursor-steered window frame
│           │   ├── window_corners.py
│           │   ├── window_perimeter.py
│           │   ├── screen_corners.py
│           │   ├── screen_perimeter.py
│           │   ├── whitespace.py   # the empty space between windows
│           │   └── manual.py       # only the user moves him
│           ├── roaming.py          # when: the dwell, the follows, the click-safe guard
│           ├── activity.py         # the idle mood rotation by level
│           └── media.py            # MPRIS + fullscreen
├── vendor/avatars/                 # the character packs + the shared player
│   ├── index.json                  # installed packs, names, licenses, default
│   ├── kits.js                     # generated QML bundle (node tools/avatars/build.js)
│   ├── lib/omi.js                  # official reference player (MIT, pinned)
│   ├── omi/                        # official character, unmodified
│   │   ├── kit.json                # official omi-kit v1 data
│   │   ├── app.json                # state faces, idle tiers, anchors, capabilities
│   │   ├── conformance.json        # upstream expected rects
│   │   ├── omi.schema.json         # the kit's JSON Schema
│   │   ├── README.md  LICENSE      # upstream docs + license (code MIT, design reserved)
│   │   └── SOURCE.md               # commit, checksums, provenance
│   └── ghostmi/                    # original MIT character
│       ├── kit.json                # omi-kit v1 data (generated)
│       ├── app.json                # state faces, idle tiers, anchors, capabilities
│       ├── conformance.json        # sampled from the official player
│       ├── LICENSE                 # MIT
│       └── README.md               # design notes
├── bin/omikomorebi-ctl             # the one CLI: ask/listen/status/config/mute/toggle/chat…
├── bin/omikomorebi-wire            # first-load wiring: the CLI link and the user service
├── systemd/omikomorebi.service     # user unit that runs daemon/run.py
├── tools/
│   ├── avatars/
│   │   ├── sources/ghostmi.js      # declarative Ghostmi source
│   │   ├── build.js                # kit/app/conformance/kits.js generator
│   │   ├── check.js                # structure, player, conformance, render, face
│   │   ├── render.js               # frames/morphs/sizes invariants (uses Paint.js)
│   │   ├── preview.js              # contact sheets + per-mode strips
│   │   ├── face.js                 # the diamond mouth's state table (uses Face.js)
│   │   └── gaze.js                 # the pointer→gaze mapping (uses Gaze.js)
│   ├── voice/                      # the umbrella for all voice tooling
│   │   ├── bench/                  # dev-only latency/RSS probe (not an Omi feature)
│   │   ├── workers/                # shared runtime pins (wire voice setup)
│   │   ├── tts/kokoro/             # the ONNX worker (runs in the 3.13 venv)
│   │   ├── tts/pocket/             # the Pocket worker, CPU pin and YAML
│   │   └── wake/wakeword/          # openWakeWord worker + the Ghostmi trainer
│   │                               #   (generate → features → train → export → evaluate)
│   ├── preview/                    # README card/tour generators
│   │   ├── build-gif.js            # root preview.gif + preview.png: social/marketplace card
│   │   └── build-tour.js           # docs/assets/tour.gif: 30-second feature tour
│   └── qml/                        # the QML checkers (also run by `mise run check`)
│       ├── bubble.js               # speech-bubble placement cases
│       ├── chat.js                 # the chat's Markdown renderer (ChatText.js)
│       ├── keyboard/               # Qt Quick Test: Tab/Return/Space + accessible names
│       ├── panel.js                # chat/settings card placement cases
│       ├── settings.js             # settings search index: anchors and expected hits
│       └── size.js                 # the shared 160–320 size range
├── docs/
│   ├── assets/                     # README images: tour GIF, idle character stills
│   └── voice/                      # the umbrella for all voice documentation
│       ├── README.md               # index: design → STT/TTS/wake → measurements
│       ├── pipeline/               # end-to-end design, phase plan, measurements
│       ├── stt/                    # voxtype: capture → VAD → transcription
│       ├── tts/                    # voice-out + Kokoro-ONNX/Pocket providers
│       └── wake/                   # openWakeWord, LiveKit-WakeWord, Ghostmi
├── mise.toml                       # the dev environment: tools + tasks (setup/test/gate/avatars/install…)
├── AGENTS.md                       # the development guide for coding agents
├── README.md
└── LICENSE
```

