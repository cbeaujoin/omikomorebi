# Changelog

All notable changes to Omikomorebi. The project follows a simple release log;
versions are `MAJOR.MINOR.PATCH`.

## 1.1.3 — 2026-12-16

The *bound channel* release: the second marketplace finding, on 1.1.2.

- **The overlay role belongs to one shell instance.** Recognising the shell by
  its binary and its arguments was not enough: any process of the user can
  start `quickshell -n -p /usr/share/omarchy/shell`. The daemon now binds the
  role to the first verified shell, by pid and start time, and refuses a
  different instance while that one is alive; the role moves only when the
  process is gone (a shell restart), and a reused pid does not inherit it.
- **A decision names a request the daemon issued.** `chat permission` refuses
  an id it never issued, instead of treating any `omi…` id as an answer. A
  click that lands after its request timed out or was settled still resolves
  quietly, because the daemon remembers what it issued for ten minutes.

## 1.1.2 — 2026-12-16

The *trusted channel* release: a marketplace review found that the daemon
believed whatever connected and said `hello`.

- **Only the shell is the overlay.** `hello` was the only proof a client needed
  to be the overlay, and the card's own actions follow from that role: any
  process of the user — including an agent that can run the ctl CLI — could
  answer its own pending permission request, turn *ask before acting* off
  through the card's ctl dialect, or pick an agent that cannot ask. The daemon
  now reads the kernel's peer credentials and grants the overlay role only to
  the Omarchy shell process (a `quickshell` running Omarchy's shell profile, or
  an older `omarchy-shell`); anything else gets an error instead of the state
  replay.
- **A permission answer is the card's.** `chat permission` is refused without
  the overlay connection, so the answer is the click and not a ctl line. A
  headless agent's own prompt stays bound to the per-run token its MCP server
  is started with, and README and `docs/security.md` describe the socket the
  way it now behaves.

## 1.1.1 — 2026-12-16

The *approval* release: what testing 1.1.0's Claude card found on a real
desktop, and the first finding of the marketplace security review — the answer
takes effect at the click, the wait for it no longer counts against the run,
only the turn that asked can be answered, and the card shows what it
authorizes.

- **An answered request leaves the list at once.** `reply_permission()`
  answered the request and then listed the pending ones, but the waiting
  thread only drops its entry afterwards: the reply still carried the row the
  user had just answered, so the cue stayed on until the next watcher tick and
  the panel kept an answered row clickable until its next poll. A pending
  request is now one nobody has answered yet.

- **Waiting for the user is not the agent being slow.** The run's limit
  covered the whole process, and the card's own wait ran inside it: a run
  nobody was watching was killed with "took too long and was stopped" although
  Claude had been sitting on the answer, and answering at 2.5 minutes left one
  minute of work. The run now records how long each card held it, and its
  deadline is pushed back by that much.

- **Only the turn that asked is answered.** `approve_mcp.py` was addressed by
  the socket path alone, so another process of the same user that found it (a
  second `claude -p` with the same MCP config) had its request parked on Omi's
  turn and denied when that turn ended. Each run now hands its own MCP server
  a token, and the request must carry it.

- **The card shows what it authorizes, and "always" pins one target.** A
  marketplace review found the card showed a single field: a Write card showed
  the path and hid the content it would write, a Task card showed the
  description and hid the prompt, and a long command lost its tail without a
  word. The detail now carries every argument, marks what it had to cut and
  names the count it left out, and the card shows five lines of it. "Always"
  also pinned every non-shell tool by name alone — one Write allowed writing
  any file for the conversation — so it now pins the command, the file, the
  page or the search (the exact request when a tool has no target), and the
  card says which.

- **The Omarchy register.** `docs/compatibility.md` lists every Omarchy and
  Hyprland surface the plugin reads or calls — the plugin API, the shell's
  `qs.*` QML, the agent registry, the native skills, the installers and
  notification helper, Hyprland's geometry — with what each release changed
  under us, the support window (the current release and the two before it,
  detected by feature rather than version), and the runbook for adopting the
  next Omarchy. The 4.5 → 4.6 migration is written down as the worked example.

- **The About card and the agent know the desktop.** About prints the installed
  Omarchy release (`omarchy version`, replayed by the daemon) beside the plugin
  version, and **open an issue** starts a GitHub issue with both versions
  already in the body and nothing else. The agent's contract carries the same
  release under "The desktop", so a triage answer or a bug report names the
  machine it came from.

The permission card's look and the unanswered-request timeout were not checked
on the machine that found these (the screen locked mid-test); a desktop with
Claude Code and *ask before acting* on is what confirms them.

## 1.1.0 — 2026-12-10

The *community review* release: seventy-nine changes from @dragosol's review
of 1.0.0 — the wire, the placement, the voice path, a private-file pass, the
chat's own Markdown, the cards at a fractional scale, and a gate that fails on
a new `qmllint` warning.

- **A switched-off service stays off, and an update reaches it.** The summon,
  the bar click and the boot fallback go through `omikomorebi-wire start`,
  which returns early while `off` is recorded — `disable` alone never blocked
  `systemctl start`. The unit is linked, never copied, by every install path;
  because `disable` unlinks a unit that `systemctl link` created, `off` puts
  the definition back, so it stops and disables the service without
  uninstalling it. `omikomorebi-wire` is linked next to the CLI, `uninstall`
  stops the service and removes every link before `omarchy plugin remove`, and
  a daemon still running code from before an update restarts on the next shell
  load. Both helpers run with the system python, not a mise shim, which
  refuses a folder whose `mise.toml` is untrusted, and `omikomorebi-ctl
  --version` prints the plugin version from `manifest.json` with no daemon.

- **Omi stays on the screen he is on, at the right size.** Monitors are
  measured in logical pixels (a 2880×1800 output at 1.6 is 1800×1125), a
  rotated output swaps its sides, and the placement avoids the monitor's real
  `reserved` zones instead of a fixed 52 px bar. The overlay follows him to
  the monitor he is on, so a card opens beside him there; the drag and the
  wheel stay in that screen's frame; windows on workspaces that are not shown
  stop being obstacles; a placed spot is clamped onto a monitor; and an output
  removed under him re-places him and brings the layer surface back. A stopped
  daemon keeps your character in the offline state file, and the bar keeps
  reading it until the daemon creates it.

- **The ear uses the microphone you chose.** Push to talk and the chat's mic
  read `listen.source`; voxtype's VAD report lines are dropped and "no speech
  detected" is an empty capture; an armed wake ear is paused for a PTT hold
  instead of refusing the key; the whisper fallback reads its own private
  transcript; and turning the ear on arms an installed model when the stored
  one is missing. The push-to-talk Lua is written with UTF-8 literals, so a
  non-ASCII home path no longer drops the bind.

- **Agents: one turn at a time, and prompts on the card.** Cancel stops the
  run it abandoned, not only the wait. Claude's headless prompts land on the
  chat card through a small MCP tool; an agent with no approval step (`pi`) is
  named as such in Settings and cannot be picked from a ctl line, and only the
  Settings card can turn ask-before-acting off — the CLI the model is taught
  to use cannot. `muse` gets its allow flags before `--prompt-file`, the
  no-agent brain caps its empty-answer retry at 8192 tokens, `claude -p` no
  longer leaves a session file per turn, and the live-menu test accepts the
  agents Omarchy retired.

- **Mocchi's install follows the terminal it opened.** The row used to keep
  offering install for a pack whose checkout had already landed, because the
  answer Omarchy asks for is given in a terminal the card does not see. It now
  waits three minutes, reading the skill rows every two seconds (a plain
  `status`, never the install verb, which would open a terminal each time), and
  links the pack with `link` as soon as it is installed — also when that
  terminal was closed right after the clone, and with skills off, since the
  user asked for that pack. Installed ends the wait, so a link that fails is
  reported once instead of retried; three minutes without the pack brings the
  install button back.

- **The chat renders what the agent wrote, as itself.** Replies go through the
  plugin's own Markdown renderer (code, tables and links in the theme),
  everything HTML-escaped first: an image is shown as a link and never
  fetched, `~~pair~~` is the only strikethrough, a home path stays a path,
  and an agent's error is shown as written. The chat opens at the newest
  message and stops yanking a reader who scrolled up; the popped-out window
  survives video; and the companion contract no longer rides in `chat.json`.
  A refused send (the agent is already working) clears the card's guard and
  puts the draft back; Escape interrupts a live turn and leaves the chat open
  (with nothing running it closes the chat), and closing the panel with the
  close button or the mouth leaves the turn running, so its reply still
  bubbles.

- **The desktop is read once, not four times a second.** Hyprland is queried
  over its IPC socket instead of one `hyprctl` per gaze tick; the idle loops
  do not read at all when nothing can move or nobody is there to see it; the
  avatar ticks only while visible and repaints only when its pixels change;
  the Pocket worker stops flooding the journal; a video player playing a song
  is music, not video; the bar glyph and the sleeping face run at 20 fps
  instead of every vblank; and a background loop retries after an error
  instead of stopping for the session (`Daemon.panels` is locked).

- **The cards follow your theme, at any scale, from the keyboard.** The ink
  defaults to the theme accent (a stored choice is never rewritten); a
  `config set` value of the wrong type is refused, and a section already
  stored as one keeps its defaults, with serialised writes and a temp file per
  save. The urgent colour, the shell font and the device-pixel snapping
  follow at 1.6, and every text in the cards follows the shell font and the
  base size; rows and help text stop clipping (the wizard pages scroll); a
  selected chip stays readable on every theme; the roaming note prints once;
  and the chat and settings cards stay out of the bar. Every control takes
  Tab and Return/Space and describes itself to a screen reader — the section
  rows, search results, character cards, the pickers (Up/Down move them too),
  the chat's actions and its mic, stop and send buttons, and Omi's right-click
  menu, which takes the keyboard only while it is open; Tab scrolls a long
  settings section to the focused row. The wake test's start and stop are
  callable again, a speech bubble takes the click that opens the chat, a held
  Omi keeps the whole screen's input, and the wheel adds up its deltas before
  resizing him. The card window declares its own pointer shape (over a window
  border Hyprland's resize grab still wins: see troubleshooting).

- **Private by default, and the gate fails on a new warning.** The socket
  lives in the runtime dir, never `/tmp`; config, state and chat are `0600` in
  `0700` folders; wake transcripts stay out of the journal; an agent reply can
  never fetch an image; the Mocchi install is confirmed in a terminal by the
  user, and the README's install line leaves Omarchy's own trust and enable
  questions in place (no `--yes`); and the MIT licence carries its standard
  liability clause. `qmllint`
  fails on any warning not in the committed baseline (a binding to a property
  that does not exist can never enter it), the baseline is measured on Omarchy
  4.6, Ghostmi's generated JSON is one rect per line, and the architecture
  and security docs were brought in line with the code.

Thanks to @dragosol, whose review of 1.0.0 produced the proposals and the
patches behind most of this list.

## 1.0.1 — 2026-12-09

The *ask before acting* release: a pending permission is noticed everywhere,
the character's face follows the turn, and the agent's own window opens once.

- **The skills list is Omarchy's own.** The roster is discovered from Omarchy's
  installed skills tree (curated labels, a fallback roster for older installs),
  so the seven skills Omarchy 4.6 ships — and anything it adds later — appear
  without an Omi release. The empty chat offers four starters that name the
  `omarchy-make-*` skills, only for skills Omarchy has linked.
- **A pending permission is no longer only in the panel.** The bubble stays on
  "Can I run that?" and never fades, the character wears the kit's warning
  face, the bar pulses **needs you**, and a sticky notification offers
  **Answer**, which summons the chat. Omi does not fall asleep while it
  waits. Answering or denying clears every cue at the click; a request OpenCode
  already resolved — answered in the TUI, answered twice, or expired — reads
  as an answer, not an error; and the panel shows a second request as soon as
  it arrives.
- **The face follows the turn.** Sending from the chat is a thinking turn, and
  the reply of a finished turn is bubbled and spoken when voice output is on —
  the envelope's `bubble`, never its display detail — whichever agent ran it.
  The idle mood rotation holds its face while a request waits.
- **The agent's own window opens once and focused.** Its Hyprland address is
  remembered, so a second click focuses the TUI instead of stacking another
  window; the focus goes through the dispatcher string Hyprland 0.57 kept.
- Fixes: a resolved permission request no longer answers with a 404; the
  permission watcher never disarms, so no request between two polls is
  missed; the notification fires once per request, and later than the request
  if the chat had your attention when it arrived.

## 1.0.0 — 2026-12-07

First public release: the marketplace install, the Omi/Ghostmi characters,
the chat and voice pipeline, placement and motion, and the optional Pocket TTS
worker below.

- Agent-composed chat controls (A2UI) moved to the `feat/a2ui` branch. The
  dedicated `agent/tools/a2ui/` toolchain, its generated QML/JS bundle, and
  its protocol seam in the daemon and overlay are removed from `dev`.
- Marketplace review pass — startup now touches less. The skill links are
  opt-in (`skills` defaults to `off`); the reply contract is written only into
  the character's own workspace, and a file without the managed header is never
  replaced; the headless agents keep their own approval policy unless *ask
  before acting* is turned off (the allow-all flags live in `agents.ALLOW_ALL`);
  and the chat text reaches an agent on its stdin — or a private `0600` file —
  instead of sitting in its process arguments. The chat's **terminal** hand-off
  no longer forwards the draft either: it opens an empty interactive session and
  leaves the draft on the clipboard, because `omarchy agent prompt` would put it
  in an argument and pre-approve it whatever *ask before acting* says.
- The agent roster survives Omarchy 4.6. That release dropped the menu's
  `setup.default.agent.*` section, which left the plugin with no agents at all
  (Settings → Agent empty, and the chat answering "unknown agent"). When the
  menu carries no agent rows, the roster is now `omarchy-default-agent`'s own
  catalogue; `commandcode` and `kiro-cli`, which Omarchy's own migration
  retired, are gone from the interactive-only table.
- Pocket TTS is the third optional TTS provider, behind the existing worker seam.

- Settings → Voice and the first-run wizard offer `off / piper / kokoro /
  pocket`. Pocket shares the existing Python 3.13 voice venv — no second venv,
  AUR build, cargo/cmake step or daemon dependency — and keeps its model
  between lines behind a bounded keep-warm setting.
- `omikomorebi-wire voice pocket status|setup|verify|remove` installs CPU-only
  torch from PyTorch's index, refuses any `nvidia-*` wheel, and pins the
  English model, tokenizer and all 27 upstream voice embeddings by size and
  sha256. The generated local YAML keeps synthesis offline; the card offers
  every pinned voice as `name (language)` and never clones an arbitrary voice.
  The picker no longer depends on the last setup's manifest or the reply/hearing
  language: an undownloaded embedding stays selectable with a `(not installed)`
  marker. Pocket's disk preflight now charges only the missing pinned files
  (plus a fresh-venv budget), so a refresh is no longer refused by Kokoro's
  flat 5 GB rule on a disk that already holds the venv and model.
- `mise run voice:tts:pocket:check|setup|verify` mirrors the tool tree. Tests
  use a fake NDJSON worker in a sandbox: no torch, model download, mic, live
  config or desktop. The dev bench stays opt-in with a `pocket.rss` span and a
  live Pocket row beside Kokoro and wake.
- The `voice:bench:read` and `voice:tts:pocket:setup` mise wrappers forward
  extra arguments to their CLIs (`mise run voice:bench:read --json`) instead of
  templating a nonexistent `{{args}}` variable; both task descriptions and the
  bench README now use the working form.
- README, AGENTS.md, THIRD_PARTY.md and the in-app About card name Pocket's MIT
  code, CC BY 4.0 model and the per-voice CC0/CC BY notices; the three upstream
  non-commercial voices are pinned with their CC BY-NC / CC BY-NC-ND terms
  spelled out. `tts-pocket.md` carries a manual handoff
  with the exact bench/restore commands; no release version or live
  spoken-turn measurement is claimed here.
- Settings and the wizard no longer deadlock speech: **speak replies** stays
  clickable while Voice is off (the valid ready-but-silent state), and the
  provider voice/model rows hide until a provider is chosen. All four engine
  buttons become available as soon as speech is enabled.
- The wizard now inherits the Settings dropdown placement: no card pins a
  popup side, the picker re-clamps after its height changes, and a page scroll
  closes an open list instead of leaving it stranded outside the frame.
- Finishing or skipping setup uses a companion-owned `setup done` verb, not a
  rejected `config set` patch. It records the manifest version, so setup opens
  on the first run and once after a plugin update — never on every shell
  restart or reinstall of the same version.
- The TTS sample is no longer stuck in English. Settings, the wizard and
  `omikomorebi-ctl tts test` speak "Hello, I am Omi." from a 20-language table
  in `voice/welcome.py`: reply language first, hearing language when replies
  match the user, English otherwise. The ctl reply and CLI print the chosen
  line and language. A test keeps that table in step with the language picker;
  no config key or runtime dependency is added.
- The daemon's feature folders are complete: `agent/skills.py`,
  `agent/contract.py` (was `schema.py`), `voice/probe.py`,
  `desktop/avatars.py` and the new `setup/wire.py` sit with the stacks they
  serve. The top level keeps only plumbing (`server`, `commands`, `config`,
  `state`, `loops`). The public commands are unchanged: `omikomorebi-wire`
  still links the CLI/service and provisions voice and wakeword engines.
- The three QML meta-checkers move from `tools/` to `tools/qml/`
  (`bubble.js`, `settings.js`, `size.js`); the `qml:*:check` mise tasks and
  their callers follow the new path.
- The default character is now consistently Omi: `vendor/avatars/index.json`
  names it, the regenerated `kits.js` stamps it as `Kits.defaultAvatar`, and
  the daemon's unknown-id fallback uses it. `config.DEFAULTS["avatar"]`
  already matched; a stored character choice is still never overwritten.
  The index lists Omi first, so Settings → Look and the wizard show Omi on
  the left and Ghostmi on the right, and the licence note under them
  describes Omi first. Each card's character is centred and live, like the
  bar icon: it shows its own animated face for the companion's current
  state instead of a still idle frame.
- The right-click menu works when the GPU is nearly full. It was a second
  full-screen layer window, which needs a whole-screen buffer each time it
  opens; with VRAM taken (a local LLM) Qt's EGL surface allocation failed
  (`EGL_BAD_ALLOC`), so the layer mapped but never drew or took input. The
  menu is now drawn inside the overlay's existing window, whose input mask
  widens to the whole screen while the menu is open, so an outside click
  still dismisses it.
- Omi's mouth is clickable again: the click target grows around the
  `anchors.mouth` centre to at least 60 kit units a side (Ghostmi's box).
  Omi's thin 52×20 anchor was only about 18×7 px at 160 px. The talking bar
  is still drawn at the anchor.

Tests: 562 (549 daemon, 13 bench).

## 0.32.0 — 2026-11-27

A structural release: the repository now mirrors the features it ships.

- A development-only voice bench lives in `tools/voice/bench/`, loaded through
  the tiny `daemon/omikomorebi/probe.py` hook. It is opt-in
  (`OMIKOMOREBI_VOICE_BENCH=1`), stdlib-only, bounded, and read-only from the
  CLI: no config key, Settings row, runtime dependency or new ctl verb. Read
  it with `mise run voice:bench:read`.
- Voice tooling and docs share one umbrella: `tools/voice/{bench,workers,
  tts/kokoro,wake/wakeword}` and `docs/voice/{pipeline,stt,tts,wake}`. The
  wake-word, Kokoro and wire paths follow the new layout.
- Agent code and assets are grouped: the runtime is
  `daemon/omikomorebi/agent/`, the plugin skill and the A2UI toolchain live in
  `agent/`, and the protocol note is `docs/agent/a2ui.md`. Skill links point
  at the new path.
- The QML avatar renderer is `qml/plugins/avatar/` (the upstream character kit
  is still `vendor/avatars/omi/`), and the optional copy-paste snippets for
  Hyprland and Omarchy config now live in `integrations/{hyprland,omarchy}`.
- mise task names mirror the tree as `area:subsystem:action` — for example
  `qml:settings:check` and `voice:wake:train` — with every old name kept as an
  alias. The task file is ordered by workflow, then alphabetically by subtree.

Tests: 505 (493 daemon, 12 bench), the marketplace gate, avatar checks and
the headless A2UI conformance run.

## 0.31.0 — 2026-11-25

The first-run wizard is now the same UI as Settings, in five focused pages.

- The wizard and Settings share their controls (choices, pickers, sliders,
  character cards, ink, size, eyes, movement, moods, voice, hands-free, reply,
  agent, ask-before-acting, skills, language) instead of keeping two copies
  that drift apart.
- **Look → Movement → Behavior → Language & Voice → Agent**: character, ink,
  size, eyes and transit first; placement/follow/roaming next; idle mood, rest
  and startup after that; languages and the whole voice/hands-free block; then
  the agent, permissions and skills.
- Omi is the default character (the official Omarchy mascot), with the Omarchy
  ink preset (`#9ece6a`) and eyes following the pointer. Ghostmi is still one
  click away, and Omi's forbidden motion styles are disabled rather than
  offered and then ignored.
- Voice off now makes Settings → Voice present only **bubble only** for agent
  replies, and the wizard's test and preview actions are drawn play/stop
  controls rather than text buttons.
- Missing speech tools are installable from the card: the voxtype row opens
  Omarchy's dictation installer, piper opens Omarchy's app installer, and
  Kokoro / wake models keep their `omikomorebi-wire voice setup` terminal
  guidance. The wake word is labelled experimental and disabled while no model
  is installed.
- The mouth and the right-click menu stay out of the way while the wizard is
  open; the wizard owns the next turn until **Finish** or **skip setup**.
- Ask-before-acting is on by default for new configs.

Tests: 490 (+1: the config reply reports whether the voxtype installer has
something to install).

## 0.30.0 — 2026-11-24

The push-to-talk chord is captured by pressing it, mouse buttons included.

- Settings → Voice → **Push-to-talk key** is no longer a text field: press
  **record**, then the key or mouse button itself. The card dims to a capture
  veil; the chord is written in Hyprland's syntax for you. Modifier-only
  presses wait for the rest of the chord, Escape (or the veil's **cancel**)
  backs out, and leaving the section, switching the mode off or reopening the
  card ends a capture that was left running.
- Mouse buttons are first-class: **left, right, middle, side, extra, forward
  and back** become `mouse:272`…`mouse:278` (Qt's button flags map straight
  onto the evdev codes on Wayland). The field shows them as words — “ALT +
  side button” — while the config keeps Hyprland's name.
- A mouse button's **press** bind is non-consuming, so a click still reaches
  the window under the pointer (a bare `mouse:272` that swallowed every left
  click would break the desktop); a keyboard key keeps its consuming press.
- `hotkey` now matches a bind on its key *and* modifier mask, the way
  Hyprland does: Omarchy's `SUPER + mouse:272` window drag does not own a bare
  `mouse:272`, and a foreign `SUPER + F8` does not reserve F8 itself.
- The field is bound to the config rather than assigned, so it shows what the
  daemon actually bound — including a refusal — instead of the guess.
- Release docs pass: the README's placements, hands-free modes and
  troubleshooting match the shipped settings; the voice/wake HOWTOs now say
  which phases shipped instead of calling them plans; `docs/voxtype.md` is
  checked against voxtype 1.2.2; and THIRD_PARTY credits voxtype itself.

Tests: 489 (+4: key/mask split, the mouse press's non-consuming opts, a
foreign bind under other modifiers, and our halves under a mask).

## 0.29.2 — 2026-11-24

Hands-free modes are two buttons per line.

- The four choices (off / wake word / always listen / push to talk) no longer
  crowd one row: a two-column grid gives each half the card's width, so the
  labels fit without shrinking the targets.

## 0.29.1 — 2026-11-24

The push-to-talk key is a setting, shown while the mode is selected.

- Settings → Voice → **Push-to-talk key** is a field in Hyprland's key syntax
  (`F8`, `ALT + F8`, `SUPER + space`) and only appears while push to talk is
  the chosen hands-free mode. Clearing it returns to the default F8. The
  daemon applies a change immediately: the old binding is unbound before the
  new one goes in, and a hold whose release the rebind swallowed ends instead
  of recording to the cap.
- The daemon's config reply carries the key's live state while the mode is on
  (`ptt: {enabled, key, bound}`), so the card can say when another binding
  already owns the chosen key — Omi leaves that binding alone and reports it
  instead of stealing it.
- `listen.ptt_key` defaults to `"F8"`; `hotkey` now takes the key as a
  parameter, and the mode's description, README, `docs/voxtype.md` and the ctl
  help name the configured key instead of assuming F8.

Tests: 485 (+2: the key setting rebinds old→new, and padding/empty returns to
the default).

## 0.29.0 — 2026-11-24

Push to talk: hold F8, talk to Omi, let go to send.

- **A fourth hands-free mode** beside off / wake word / always listen. Hold
  **F8** and Omi records through his own ear (the same voxtype transcription as
  `listen`); release and the phrase becomes a chat turn. Only one of the three
  modes is active at a time, chosen in Settings → Voice.
- **Omi's key, not voxtype's.** The key is installed at runtime with
  `hyprctl eval` (a press bind plus Omarchy's transparent, non-consuming
  release bind) and unbound when the mode is off or the daemon stops. Nothing
  is written into `~/.config/hypr`; voxtype's own dictation keys and config
  are untouched. A foreign binding on F8 wins: PTT then reports no key instead
  of stealing it. A compositor reload that drops the runtime binding is healed
  within 30 s.
- **One turn at a time, and it now belongs to an owner.** PTT refuses while
  the wake ear is armed, another capture holds the shared slot, or Omi is
  thinking/speaking; the chat's cancel button drops the phrase instead of
  sending it. Silence/noise transcripts leave no turn behind. The shared slot
  records *who* holds it: the wake loop disarms twice a second while its ear is
  off, and its cleanup used to end whatever capture held the slot — which made
  a held F8 flip back to idle within half a second. Only the owner can release
  it now.
- `omikomorebi-ctl ptt [start|stop|status]` drives the capture; `status` also
  says whether the key is bound.
- Settings → Voice names the mode and its key; the README, module table and
  `docs/voxtype.md` describe it.
- The agent contract now asks for controls when an answer offers options
  (choices, ideas, proposals) instead of a markdown list, while a plain answer
  still skips `ui`.

Tests: 483 (+19: the capture round trip, noise, cancel, every refusal, the
wake tick that must not end it, turn ownership, the ctl verb,
install/remove/shutdown, the Lua shape, the ctl path, and half/foreign binds).

## 0.28.12 — 2026-11-23

A foreign hearing language now switches voxtype's model, or says why it cannot.

- voxtype's default whisper model is **`base.en`, English-only**: no `language`
  value makes it transcribe French, so picking a hearing language looked like a
  no-op. When the setting asks for another language and the configured model is
  a `.en` one, the per-call config now switches to its multilingual sibling
  (`base` for `base.en`) **if that model is installed**; if it is not, the model
  is left alone and the daemon logs once that `base.en` is English-only and
  which model to install.
- Settings → Voice → hearing language now says it too: when the language is not
  English and voxtype reports an English-only model, a line under the picker
  names the model and how to replace it. The daemon's config reply carries
  `voxtype: {model, english_only}` (a file read, no spawn) for that.
- README: the hearing-language row notes the multilingual-model requirement.

Tests: 464 (+4: the switch, the missing sibling, English untouched, the
report).

## 0.28.11 — 2026-11-23

The reply language reaches the running session, and hearing language is not it.

- **Reply language** (`language`) now lives in the contract as its own
  "## Language" section, filled in by `agentchat.instructions()`: "Always
  answer in Français, whatever language the request is in." when set, "Answer
  in the user's language" when empty. It reaches the agent through the
  workspace file *and* the inline first-turn contract.
- Changing it now **re-instructs the current session** on the next turn.
  OpenCode received the contract once per session, so a language change made
  midway had no effect until a new session — which is why the reply stayed
  English after switching.
- The **hearing language** (`listen.language`) is voxtype's only: it decides
  what gets transcribed, never what Omi answers in. The README's Voice row now
  says so, next to the reply language that does.

Tests: 460 (+3: the contract line, the empty default, and the re-instruction).

## 0.28.10 — 2026-11-23

Always listen says when the microphone is silent.

- The always-listen loop now reports a dead input once: if the capture device
  stays below 4.0 RMS for ten seconds, it logs `the microphone is silent
  (<source>) — check its mute switch or the input device`, and `the microphone
  is back` when audio returns. An open, uncorked capture stream that only
  delivers zeros used to look exactly like a working ear that heard nothing.
- Measured here: the daemon held the Plantronics source (live `pw-record`,
  state idle, always on, no mutes) while the device delivered a peak of 45 in
  3 s — digital silence. `ear.transcribe()` on a synthesized clip still
  transcribes, so the pipeline is fine; the microphone is what is dead.

Tests: 457.

## 0.28.9 — 2026-11-23

The settings panel's close is the chat's drawn cross.

- `close` in Settings → header is the same ✕ glyph as the chat, with a tooltip,
  instead of a word button. The glyph control moved out of `ChatCard.qml` into
  `qml/plugins/cards/IconAction.qml` so both panels share one drawing; the chat
  themes it once through a small `Action` wrapper, the settings card sets the
  three colours at the usage.
- The glyphs, hover well and tooltip are unchanged; only their home is.

Tests: 455.

## 0.28.8 — 2026-11-23

The Voice mutes obey the same rule as the right-click menu, and a duplicate
property can no longer ship silently.

- **Mute listening** is disabled while no hands-free mode is on, and **mute
  voice** is disabled while Voice is off — the rule the menu applies by hiding
  the row, kept here as a disabled row so the card does not reflow. The note
  under them says why ("Listening is off: mute listening has nothing to hold
  until Always listen or a wake word is on.", and the same for Voice).
- `mise run check-settings` now fails on a root property declared twice in
  `SettingsCard.qml`. A duplicate is a load-time "Duplicate property name"
  that qmllint does not report: it slipped through once and the whole settings
  card stopped opening, with `mise run check` still green. Nested components
  may still reuse a name (`Btn.active`).

Tests: 455.

## 0.28.7 — 2026-11-23

The transcript scrolls with a bar, and "Ask that again" asks the question again.

- The chat history has a thin scrollbar (as needed, 4 px, muted until pressed),
  with a little air on the right so a right-aligned message never sits under it.
- **"Ask that again" was repeating the last follow-up.** `lastUser` took the
  last user message, which after a *Continue* press is "Go on." — so it and
  "Continue" sent the same turn. It now skips the panel's own follow-ups
  ("Go on.", "Explain that more simply, in a few sentences.") and card presses
  (`[ui] …`), and returns the last question you actually asked.

Tests: 455.

## 0.28.6 — 2026-11-23

The chat header speaks the same glyph language as the rest of the panel.

- `new`, `open`, `terminal`, `float`/`dock` and `close` are drawn, not written:
  a plus, an external-link window, a `>_` prompt, two windows / one window, and
  a cross. Each has a tooltip ("New session", "Open in opencode", "Send the
  draft to a terminal", "Float in its own window" / "Dock to the panel",
  "Close") and the same soft hover well, so the header stops competing with
  the conversation for width.
- The window's own title bar still closes it; the header's cross closes the
  chat panel, as before.
- **The follow-ups come back as soon as the answer is on screen.** They were
  greyed out until the daemon's `busy` flag cleared, which OpenCode keeps true
  for a few seconds after the reply has landed — so a turn looked stuck. The
  panel now ends its own guard when the answer arrives (the guard is what
  prevents a double send; `busy` is the daemon's business). Typing and card
  presses follow the same rule, and the daemon still refuses a real second
  turn with a notice.

Tests: 455.

## 0.28.5 — 2026-11-23

Chat actions and copying, in the place you would look for them.

- **Copy is on each message.** The row-level `copy` button (which always copied
  the last answer) is gone: every message — a bubble or a card — shows a small
  copy icon in its top-right corner while hovered, and the icon turns into ✓
  for a moment after the copy. The text copied is the message's own text, cards
  included.
- **`again` / `continue` / `simpler`** replace `retry` / `go on` / `simpler` as
  drawn glyphs, not words: a loop, an arrow and three shortening lines, in the
  same Canvas language as the play and record controls, with a tooltip each and
  no frame (a hover well only). The three now send at most once: the panel
  guards the turn itself
  (`sending`), because the daemon's `busy` arrives a poll later and a quick
  double-click used to send the same question twice. Typing and pressing
  Enter is guarded the same way. The guard clears when the answer lands.
- The A2UI action row is no longer reachable while a turn is in flight.

Tests: 455.

## 0.28.4 — 2026-11-23

A card is a choice, not a panel of live buttons once it has been answered.

- Pressing a control now answers its surface: the controls stop accepting input
  (the card dims slightly, the cursor stays an arrow) and the pressed control
  keeps a solid accent border, so it reads as "you chose this". Pressing again
  is refused — the action is already a turn the agent has handled.
- The state survives the panel: a card that a `[ui]` turn follows is drawn
  answered when the chat is reopened, derived from the transcript rather than
  stored, so nothing new is written to disk.

Tests: 455.

## 0.28.3 — 2026-11-23

The controls are under the answer, and a control press reads like an action.

- **The text comes first, then the controls.** The surface used to be drawn
  above the answer's bubble, so a card read "buttons, then the sentence that
  introduces them". The bubble is at the top of the row now and the surface
  sits under it, which is how the answer is written.
- **A control press is not raw JSON in the transcript.** The agent still gets
  `[ui] pick {"choice":"leftovers"}` — that is the action it must act on — but
  the panel shows `picked leftovers` (or `pressed save (name: Omi, …)` when the
  context has several fields). Both the OpenCode session and the headless
  transcript go through the same shaping.
- The agent is told not to repeat the options as a markdown list in `detail`
  when they are the buttons: one introducing sentence is enough.

Tests: 455.

## 0.28.2 — 2026-11-23

- A control press is acknowledged: the chat's activity line shows
  `sent: <action>` for a couple of seconds, so a click that is being processed
  never looks like a dead button. A click that cannot reach its surface, or that
  does not dispatch, now says so in the shell log instead of failing silently.
- The A2UI engine re-reads a surface as plain JSON before validating it. A
  payload that reaches the renderer through a QML `var` property can arrive as
  a QVariantList/Map, and the validator's array checks then see an object —
  which is exactly the shape a panel hands its delegates.
- The agent is told not to duplicate a button's label as a sibling `Text`: the
  extra copy is not clickable, which reads as a broken control.
- The bar widget follows the character's ink. It mirrors `ink` in
  `state.json` with the state and the pack, so changing the ink in Settings
  recolours the face on the bar as well as the overlay; "theme" still means the
  bar's accent, and error/offline keep their state colours.

Tests: 453.

## 0.28.1 — 2026-11-23

Three fixes around the new controls and the character switch.

- **Controls are clickable.** `A2uiNode` holds the surface in a `var` property
  and handed it down with `Qt.binding`; a binding assigned to a `var` property
  is not kept live, so every child node (and every button) had `host: null` and
  a click dispatched into nothing — silently. The property is typed
  (`QtObject`) and the child loaders assign it explicitly, keeping it in step
  when a delegate settles. The conformance test now asserts that a rendered
  button can reach the surface and dispatch, which is what would have caught it.
- **Settings → Agent → Controls.** The draw controls / text only row was
  written into the Voice column by mistake; it is in Agent, where the docs and
  the search entry ("controls", "a2ui") point. Both searches are now checked.
- **A Ghostmi transit no longer looks selected on Omi.** Switching from a
  full-motion character with jelly/rolling/teleport/matrix/particles to Omi kept
  the style highlighted on a disabled button. The panel marks the style the
  character *actually* uses (Omi falls back to bouncy or calm, as the overlay
  already did) and says so under the row; the stored style is kept for the
  character that can do it. `Overlay.motionName` now also degrades teleport,
  whose CRT jump needs full motion, so the highlight and the runtime agree.
- Clicking a control while the agent is busy is no longer swallowed: the daemon
  refuses the second turn with a notice, which is feedback.

Tests: 453.

## 0.28.0 — 2026-11-23

The chat can draw the agent's own controls, and the third-party notices say who
inspired what.

- **A2UI in the chat.** With Settings → Agent → **draw controls** on, an
  answer's envelope may carry a `ui` key: an array of A2UI 1.0 messages the
  panel draws natively under the text — a choice of options, a small form, a
  checklist, a card. The markdown `detail` stays the answer, so the bubble, the
  voice read-out and the transcript keep working; a control's context comes
  back as `[ui] <name> {…}` and closes the loop through the same conversation.
  Off by default, and off means the daemon does not even forward the block.
- **The renderer is ours; the protocol is not.** `@a2ui/web_core` 0.15.0 plus
  its v1.0 basic catalog are vendored as `vendor/a2ui/a2ui.js` (Apache-2.0),
  built by `tools/a2ui/build.js` with esbuild + Babel, three asserted regex
  patches and a small prelude. That prelude is load-bearing: Qt 6.12's engine
  has no `globalThis`, no `\p{…}` regex escapes and no `Object.hasOwn` /
  `flatMap` / `matchAll`, and a missing built-in inside a module initializer
  fails silently. `mise run check-a2ui` runs a real surface through a headless
  quickshell (surface, `@path` binding, template expansion, field write,
  action, rejected payload) — the only test that proves the right engine.
- The renderer (`A2uiSurface.qml`, `A2uiNode.qml`, `A2uiEngine.js`) draws
  Column, Row, List, Card, Text, Button, TextField, CheckBox, Slider,
  ChoicePicker, Divider, Image and Icon; anything else keeps its slot as a
  placeholder, so a newer agent cannot break an older panel. `MAX_UI` caps a
  surface at 20 kB. Nodes are addressed by id (a node in a QML `var` property is
  copied by value, losing its bindings), child loaders set no explicit height
  (a Loader resizes its item), and containers position their children by hand
  because a positioner keeps the first-pass geometry of asynchronously loaded
  children.
- **Provenance, fixed where users look.** The in-app About card now says
  Ghostmi is *inspired by the Ghostty mascot* (it had been in the README and
  THIRD_PARTY for two releases, but not in About), and THIRD_PARTY.md gained
  the sections it was missing: A2UI, Omarchy, Mocchi (optional, MIT, never
  vendored), and Pawmpt (inspiration, no code). LICENSE closes with a pointer:
  it covers this project's code and Ghostmi, not the Omi design, the vendored
  A2UI core, or the Ghostty trademark.
- The Movement section's **demo** word button is now the same play icon the
  voice and animations previews use.

Tests: 453.

## 0.27.17 — 2026-11-23

The hearing check shows the whole capture, honours 2/4/8 s, and the voxtype
button is a cog.

- The record control flashed for less than a second because the wake
  supervisor ticks twice a second even with the ear off, and its `_disarm()`
  called `Daemon.end_wake_turn()`, which set `idle` whenever the state
  happened to be `listening`. It now only ends a turn the wake itself began
  (`_always_busy`), so a manual listen keeps its state for the whole capture.
- A `listen` without an explicit length used a hardcoded 4 s, so the 8 s choice
  was ignored. `_listen` now passes 0 and `Daemon.listen` falls back to
  `listen.seconds`; `omikomorebi-ctl listen` sends no length when no argument
  is given. The chat's microphone button follows the same setting.
- The voxtype settings button is a cog (the Nerd Font gear the Behavior
  section already uses) instead of a microphone, so the row has one microphone
  and one configuration wheel.

Tests: 448.

## 0.27.16 — 2026-11-23

The hearing check records; the animation player is one control.

- The hearing row's control is now a record dot, not a play triangle: the
  action captures the microphone for the chosen seconds, transcribes it with
  voxtype and sends it to Omi as a turn. While the mic is open it turns into a
  red stop square with the same breathing ring the chat card's dictate button
  wears, and the card now says what the button does (the microphone glyph
  beside it opens the voxtype app, not the check).
- `listeningNow` means the capture only: once voxtype is transcribing there is
  nothing to stop, so the control is back to its resting shape.
- Animations: the worded `play` / `stop` pair is one play/stop control, driven
  by the avatar's `playActive`, so it shows the stop square exactly while the
  selected mode is playing on the desktop.

Tests: 446.

## 0.27.15 — 2026-11-23

The settings card's test buttons are a play/stop control.

- The three test actions in Settings — the hearing check, the wake ear's 30 s
  score log and the TTS sample — are one drawn control: a play triangle at
  rest, a stop square while the thing it started is running. The shape is
  drawn in a Canvas, so it does not depend on the font that landed.
- Stop works: the voice sample and the hearing check send `cancel`; the wake
  window gets a real early stop (`wake stop`, and `omikomorebi-ctl wake stop`),
  which closes the summary and drops the ear out of verbose mode instead of
  leaving it running for the rest of the 30 s.
- `daemonState` is threaded from the client so the wait between a click and a
  push already reads as running.
- The Setup card keeps its worded `test` button; it is the first-run wizard,
  not Settings.

Tests: 446.

## 0.27.14 — 2026-11-23

The turn is quick now.

- The spin drops from 1.45 s to 0.65 s, with a 0.2 s rest at each end and a
  0.85 s hold. With the pack's 0.84 s morph, a hand spin is home in 1.7 s
  instead of 2.6 s.

Tests: 445.

## 0.27.13 — 2026-11-23

A quicker turn, a lower mouth, and an aura that breathes.

- The spin is 1.45 s instead of 2.2 s (0.3 s rest at each end, hold 1.75 s);
  the player's timer follows the mode's `hold`, so one click still lands
  exactly on the landing pose.
- The mouth box moves from the body's centreline (150–210) down to 180–240, so
  the diamond sits in the lower third under the face instead of mid-body.
- The aura pulses: an `aura` animation loops it between 45 % and 16 % opacity
  every 2.1 s. `Animations.loopMs` ignores it (like the eye blink), so the
  listening pulse still measures the mode's own loop.

Tests: 445.

## 0.27.12 — 2026-11-23

Ghostmi is a hollow outline with an aura, and its face is ink.

- The body is no longer a solid sheet: only the silhouette's 10-unit border is
  drawn (a wall with an empty inside), derived from the same solid geometry,
  so the stepped dome, the sides, the scalloped hem and the notch between the
  lobes keep their shape.
- A second contour, the `aura`, rings the wall one cell further out — the same
  ring the thinking snake runs on — at 45 % opacity.
- The face flips from a knockout to ink: `hole` pieces became `eye` ink, so
  the `>_` prompt, the eyes, the heart, the question mark and the blush are
  drawn solid inside the hollow instead of showing the desktop. Gaze roles,
  and `capabilities.knockout` (which also decides whether the diamond mouth
  and the settings cog are cutouts), follow.
- The official breath and the 2.2 s squash spin are unchanged.

Tests: 445.

## 0.27.11 — 2026-11-23

The tentative ripple is gone; Ghostmi breathes like the mascot.

- All tentacle/stripe effects are removed. The idle loop is now the official
  animation's motion, measured from its frames: a slow centred breath, about
  8 % shorter and a hair wider at the bottom of the cycle, with a two-unit
  float. The whole sheet scales together, so the stepped hem follows.
- The 2.2 s squash spin is unchanged.

Tests: 445.

## 0.27.10 — 2026-11-23

The whole body shimmers, on one clock.

- Above the hem, the body's cells alternate between two synchronized opacity
  phases (`tentacle-a`/`tentacle-b`): a thin light band travels across the
  sheet instead of only the top and bottom moving. The hem keeps the stronger
  jitter+fade ripple. No per-cell delay anywhere.

Tests: 445.

## 0.27.9 — 2026-11-23

One ripple, not three bands.

- The whole body now uses the same `tentacle` animation as the hem, with no
  per-cell delay: every cell starts its cycle together, so head, body and feet
  ripple in one phase. Adjacent cells still take opposite `mx`/`my`, which
  keeps the edge a thin zigzag. The fade at the extremes is 0.65.

Tests: 445.

## 0.27.8 — 2026-11-23

Experiment: the tentacle ripple on the whole body.

- Every 10-unit cell of the sheet now carries the ripple: `tentacle-body`
  (gentle) on the body, `tentacle` (strong) on the hem, each cell staggered.
  The solid fill reads as a ribbed, breathing curtain with visible columns.
- Revert to 0.27.7 for the hem-only version if this is not it.

Tests: 445.

## 0.27.7 — 2026-11-23

Back to 0.27.0, with the old hem ripple.

- The tree is 0.27.0 again: the sharp scalloped hem, the original 2.2 s
  squash spin (back in the balanced idle rotation), no 2-D twirl.
- The one addition: every 10-unit cell of the hem carries the pre-refactor
  `tentacle` animation — a few units of horizontal/vertical jitter with a
  fade, on staggered delays — so the stepped edge shimmers like the old
  Ghostmi hem. At rest the scallop is unchanged.
- 0.27.1 through 0.27.6 (blobs, sway, twirl, lobe stretch, tip-only ripple)
  are withdrawn.

Tests: 445.

## 0.27.0 — 2026-11-23

Ghostmi is redrawn as the Ghostty mascot, and it really spins.

- **A solid sheet, not an outline.** The body is one silhouette — rounded cowl,
  wide body, three-lobed wavy hem — and the face is cut out of the ink with the
  kit's new `hole` role. The canvas erases those rects, so the `>_` prompt
  face, the expressions, the diamond mouth and the settings cog read as
  cutouts (the same trick the mascot uses). `Paint.js` names the role; the
  preview sheets mask it, so what you inspect is what the canvas draws.
- **Every face redrawn on the new body:** idle/logo, thinking, working,
  listening, typing, speaking, sleeping, warning, success, laughing, love,
  wink, shy, confused, sad, excited, party, peek, and the new `spin`. The
  mouth anchor, the eye anchors, the state vocabulary and the motion
  capabilities are unchanged; gaze moves the cutouts, so the eyes still follow
  the pointer.
- **A real spin.** `spin` is a kit mode whose body animation squashes the
  whole sheet horizontally to an edge and opens it again (one turn around the
  vertical axis), not a 2-D rotation of the item. It is in the balanced idle
  pool, so it appears on its own, and it is the pack's occasional `turn` as
  well. A still click on the hem (`anchors.spin`) spins it once by hand; a
  pack without the anchor keeps the ordinary poke. The turn ends exactly on
  the mood's hold, so the idle rotation never cuts a half-spin.
- Docs: README, the pack README and THIRD_PARTY describe the new look and the
  inspiration (original geometry; no Ghostty asset or frame is included).
- **A second wake engine: LiveKit-WakeWord v2.** `tools/voice/wake_worker.py`
  now routes by the model file: a self-contained ONNX with a `chunk` input
  runs the v2 streaming contract (1,280-sample steps, state tensors, 25-frame
  warm-up); everything else stays openWakeWord (the built-ins and the v1
  head). One `predict()`/`reset()` seam, no new runtime dependency.
- **Four v2 models installed** — `ghostmi`, `hey_ghostmi`, `omi`, `hey_omi`,
  about 7 MB each, threshold 0.5. `hey_ghostmi` detects 81.5 % of the
  held-out test clips at that threshold with no false accepts; the one-word
  models are weaker (36.8 % / 43.8 % / 20.5 %) and voice-dependent, and the
  docs say so plainly. Speech came from LiveKit Inference TTS for the first
  phrase (the project's quota ran out there), then local piper, Kokoro-82M
  phoneme voices, LFM3 and VoxCPM2 voice design; evaluation is on held-out
  piper voices.
- `docs/wakeword-livekit.md` records the engine contract, the four models and
  their metrics, the gated test-source workaround and the out-of-repo harness
  (`livekit-wakeword-build/`).

Tests: 445.

## 0.26.0 — 2026-11-23

The chat stops getting in the way of hands-free, and its microphone behaves
like a microphone.

- **The chat no longer pauses the ears.** Settings, the setup wizard and the
  menu still do — you are configuring Omi, not talking to him — but the chat
  is the conversation surface: in Wake word the name keeps working with the
  panel open, and in Always listen a phrase lands in the conversation you are
  reading. One rule (`Daemon.ear_panel_open()`) now feeds both capture loops,
  and the chat's dictation button is hidden in Always listen, where the ear
  already owns the microphone.
- **The dictation button looks like a recorder.** While capturing it fills
  with the accent, turns its icon, and breathes a ring; the tooltip says
  *Stop listening*. A second click ends the capture early instead of waiting
  out the configured 4/8 s: `ear.record` polls a cancel predicate and
  pw-record/arecord finalise the WAV on SIGINT, and a cancelled capture is
  never transcribed — the turn is dropped, not half-sent to the agent.

Tests: 445.

## 0.25.2 — 2026-11-23

- Settings › Voice: the wake word's **test** button leaves the mode row (where
  it read as a fourth listening mode) and sits beside the model picker. It is
  an action, not a mode: it streams the ear's live scores to the journal for
  30 s, and the summary appears under the sliders.
- **Fixed:** a spoken reply could lose its bubble mid-sentence. The reading
  clock is short by design (2.2 s + 55 ms per character, capped at 15 s) and
  it kept running while the voice was still talking, so a long answer
  disappeared from screen before the audio ended. The daemon now holds the
  bubble while a line is being spoken and only starts the reading pause when
  the last clip is done — the overlay's own timer already expected this.
- The daemon logs one line per spoken turn — `speaking N chars in M piece(s)
  via piper` — so a doubled answer can be told apart from a doubled turn: two
  lines mean two turns reached the voice, one line means the playback path.

Tests: 441.

## 0.25.1 — 2026-11-22

One microphone, one listening mode.

- **Fixed:** the documented rule "at most one capture loop runs" was never
  implemented — with `listen.always` and `wakeword.enabled` both true, the
  daemon's VAD stream and the wake worker captured the same device at once.
  Any phrase became a turn through Always listen (so the name was never
  needed), CPU was spent twice, and the always-listen transcript could keep
  the wake word. `always_allowed()` now requires `not wake.armed()`: the wake
  ear owns the stream while it is armed. The one case where both settings
  still make sense is fallback — a missing model or a worker backing off
  leaves `armed()` false, so Always listen covers the gap and hands the mic
  back when the ear returns. Two tests cover both directions. The loop also
  takes the wake ear's other guards: an open panel pauses it like the ear
  (you are reading the card, not talking to Omi).
- Settings › Voice merges the two sections into **Hands-free listening**:
  *off* / *wake word* / *always listen* as one choice, with the model,
  threshold, trailing silence, test and armed status shown only in wake mode.
  The card keeps no place where both can be lit; the daemon rule still backs
  a hand-edited config. The first-run wizard follows the same rule (arming
  the wake word turns Always listen off and vice versa), and the search index
  entry becomes `sec-listening`, still answering `wake word` and
  `always listen`.

Tests: 440.

## 0.25.0 — 2026-11-22

The custom wake word has a trainer, and Ghostmi is real.

- `tools/wakeword/` trains one openWakeWord head end to end: piper renders six
  spellings of "ghostmi" across six voices and 3×3 rate/tempo variants, adds
  15 near-misses and 35 ordinary-phrase distractors, augments with 30 MIT
  room impulse responses, gain, noise and shifts, and trains a 16×96 → 128 →
  128 → 1 head over the frozen embedding backbone. Negatives are mined hard
  every 1,000 steps and trained through a short trailing pause; positives stay
  at the phrase end. The pipeline reproduces the data from `pin.json`, keeps
  its work under `$WAKEWORD_DIR`, and never installs torch into the runtime
  venv.
- `mise run wakeword-setup` creates the Python 3.12 training venv;
  `mise run wakeword` runs generate → features → train → export → evaluate →
  runtime check. `bin/omikomorebi-wire wakeword install <dir>` copies
  `model.onnx` + `meta.json` into the voice data dir (validating the id), and
  `wakeword list` prints threshold, recall and FA/hour for what is installed.
  The daemon already lists custom models before the built-ins.
- `docs/wakeword-ghostmi-metrics.md` records the shipped model: threshold
  **0.60**, 93.6 % held-out window recall, zero false-accept events in 2.14 h
  of background, 0.04 % adversarial windows, all 65 held-out clips detected and
  none of the 300 near-miss/distractor clips above threshold through
  openWakeWord's own `Model.predict`. The measured model is a local artefact
  (ACAV100M features are CC-BY-NC-SA-4.0) and is not committed.
- `docs/wakeword-openwakeword.md` §8 is the as-built method; `THIRD_PARTY.md`
  already lists the engine, backbone and training data.
- Fixes: `Overlay.qml` passes the pushed `wakeTest` summary to the settings
  card, and the card's test button is a `wakeTestRequested` signal — the old
  `wakeTest` signal shared its name with the `wakeTest` property.

Tests: 436.

## 0.24.5 — 2026-11-23

Closing the voice-v2 loose ends.

- `wake test` now reports instead of only logging: the daemon keeps a
  calibration window (samples, median, max, wakes) and pushes it once a second
  as `waketest {json}`; the settings card shows it under the wake controls, and
  `omikomorebi-ctl wake test` waits for the window and prints the final line.
- `THIRD_PARTY.md` gains the voice stack: piper (GPL-3.0), kokoro-onnx (MIT),
  the Kokoro-82M model (Apache-2.0), espeak-ng (GPL-3.0, in the worker),
  openWakeWord (Apache-2.0), silero-vad (MIT), and the training datasets —
  including the non-commercial/share-alike terms of the ACAV100M features,
  which make a trained model a local artefact rather than something to commit.
- The shared-microphone check is recorded in
  `docs/voice-v2-measurements.md`: two concurrent capture clients on one
  PipeWire node, no error.

Tests: 433.
## 0.24.4 — 2026-11-23

Omi's mouth is back where the kit puts it.

- Reverted 0.24.3: the lip-sync bar hangs from the **bottom** edge of Omi's
  mouth box again (`anchors.mouth` = [124, 200, 176, 220], so a closed mouth
  sits at y=216 and a fully open one fills 200–220). That is the position the
  Omi app metadata defines and the look it has had since 0.3.0; 0.24.3 had
  anchored it to the box's top edge (200).
- Omi only: the bar is drawn only when `talking_mouth` is on, and Ghostmi's
  diamond (150–210) is untouched.

Tests: 432.
## 0.24.3 — 2026-11-23

The talking mouth sits under the eyes again.

- History: 0.1.0 drew Omi's lip-sync bar from kit y=200 **downward** — the top
  edge of the mouth box. 0.3.0, which gave each character its own mouth box,
  anchored the bar to the box's **bottom** (y=220) and opened it upward, so a
  barely-open mouth hung ~16 kit units lower (≈6 px at size 160, ≈11 px at
  320). That is the "a little bit too low" mouth.
- The bar hangs from the box's top edge again and opens downward, the 0.1.0
  geometry; the hover bar follows it. The per-character box and Ghostmi's
  diamond are unchanged.

Tests: 432.
## 0.24.2 — 2026-11-23

A maximized window is not a fullscreen one.

- The media watcher hid Omi for any Hyprland `fullscreen` value above zero,
  which includes **maximize** (mode 1) — the "tiled fullscreen" a window gets
  when it fills the monitor but keeps the bar and the desktop. Only the real
  fullscreen modes (2 and 3) make him step aside now; a maximized or tiled
  window keeps him visible, and smart follow parks him in the top middle.
- `media.is_fullscreen(active)` is the one place that reads the enum, with
  tests for 0/1/2/3, strings and missing values.
- The Media help, the README section and the settings table say which is
  which.

Tests: 432.
## 0.24.1 — 2026-11-23

No room outside means top middle.

- When the active window leaves no outside position at all (full-screen or
  maximised), smart follow now forces the **top middle** instead of the
  least-covering rim stop: the strip above an app's content is the most
  consistently unused space on screen. The choice ignores the pointer and any
  spot another placement left behind.
- The card's help, the README row and the placement README say so.

Tests: 429.
## 0.24.0 — 2026-11-23

Smart follow, again: outside the window, nearest stop.

- Reverted 0.18.20 and 0.18.21, whose cell rules were not the behaviour we
  wanted: the top and bottom middles are offered again, and the pointer no
  longer has to find a stop inside its own cell.
- The rule is now simply **the character never covers the active window**. The
  pointer's cell *asks for* a frame position (a weighted pair at the corners);
  when that position has no room outside — its perch would be clamped onto the
  window at a screen edge — the follow takes the **nearest position that is
  outside**, ignoring the cell. ML falls back to MR, TL to TR, and so on, so a
  blocked cell mirrors or slides instead of sitting on the window.
- A blocked corner falls back the same way (its weighted choice only names the
  wanted point); a corner with one usable choice uses it.
- The centre cell stays a dead zone: a diagonal corner steps to that side's
  middle, otherwise the current spot is kept; anything inside the window is
  replaced by the nearest outside position.
- A full-screen window has no outside position: the follow takes the stop
  that covers it least, nearest to the current spot, so an interior spot is
  moved to the rim and a rim spot is kept (no crawling as the pointer moves).

Tests: 428.

## 0.23.0 — 2026-11-22

The wake word and Kokoro in the settings card (voice-v2, phase 5).

- **Settings → Voice → Wake word**: on/off, a model picker (a custom model
  from `wakewords/`, then the built-ins, with “(not installed)” written where
  it applies), a threshold slider, a trailing-silence slider, a `test` button
  that logs live scores for 30 s, and a status line: off, starting, armed with
  the wake count, unavailable with the exact fix, or the last error.
- The card is still a pure view: it reads `wake`/`wake_models` from the config
  reply and patches `wakeword.*`. A wakeword patch now arms (or stands down)
  before the reply is built (`wake.tick(wait=1.0)`), so the toggle shows the
  real armed state instead of a stale “starting”.
- The first-run wizard's voice step asks “hands-free?” and only offers it
  when a model is installed; the summary line includes Wake.
- Search index: “Wake word” and the Kokoro section are indexed and checked
  (`mise run check-settings`).

Tests: 430.
## 0.22.0 — 2026-11-22

The wake turn, and the echo guard (voice-v2, phase 4).

- A wake now runs the whole chain: `listening` at the trigger, the worker's
  command WAV, `voxtype transcribe` with the pinned language, the same noise
  filter as Always listen, a leading wake word stripped, then the normal
  `ask` — so the reply is a bubble and, when voice is on, speech.
- `Daemon.take_utterance` refuses a stale clip (a command with no wake turn)
  and unlinks it; the busy slot is held from the trigger to the end of the
  turn, so Always listen and a second wake cannot overlap it.
- **Echo guard**: `_speak` pauses the wake ear before synthesis and resumes it
  after the last clip plus a 250 ms room tail; `wakeword.echo_guard: "off"`
  is the documented escape hatch. `wakeword.pause_on_media` stands the ear
  down while music plays (off by default).
- An empty command (`empty`) frees the turn and returns to idle; a mute,
  sleep or panel in the middle of a turn releases the busy slot and stops the
  ear.
- The worker now waits for the daemon's verdict after a wake (`accept` or
  `drop`), so a wake that is dropped because Omi is busy never captures and
  never leaves its audio in the model's feature window. The model is reset
  after a captured command and after any skipped inference, which is what
  stopped a re-trigger loop on stale features.
- `wake heard '<text>'` joins the journal, so a turn can be verified from the
  terminal.
- Tests: a simulated wake + utterance drives the turn (transcript, wake-word
  strip, noise, muted, busy slot, verdict ops), the guard's pause/resume
  ordering (and its off switch), and the media pause.

Tests: 428.
## 0.21.0 — 2026-11-22

The wake word (voice-v2, phase 3): the ear, its toggle, and its events.

- `omikomorebi-wire voice setup` now also installs `openwakeword` (with
  `--no-deps`: it hard-requires tflite-runtime, which has no Python 3.13
  wheel and which the ONNX path never imports) and downloads its built-in
  models, recording them in `assets.json`. `voice status` shows the wake
  worker and model count.
- `tools/voice/wake_worker.py` owns the microphone and the model: 80 ms
  frames at 16 kHz, `Model(..., inference_framework="onnx")`, a score floor
  for reporting, a debounce/cooldown, and a silero VAD that ends the command
  after `vad.min_silence_ms` (or gives up with `empty`). It accepts
  pause/resume by reason so the echo guard can compose.
- `voice/wake.py` is the daemon's seam: it arms only when the setting is on,
  a model exists, listening is not muted, Omi is not asleep, no panel is open
  and no turn is in flight — otherwise it **stops** the worker and releases
  the mic. Crashes retry with 2 s → 30 s backoff. A wake is dropped unless
  Omi is idle, and logged as `omikomorebi: wake <model> <score>`.
- Runtime surface: `omikomorebi-ctl wake on|off|status|test`, a `wake <0|1>`
  push (and one more hello-replay line), `wake`/`wake_models` in the config
  reply, and the `wakeword` config block with every knob bounded
  (`threshold`, `cooldown_s`, `input_gain`, the VAD timings, `echo_guard`).
- `wake test` logs the live scores for 30 s so the threshold can be
  calibrated before the settings card exists.
- The worker captures on its own thread (the op loop keeps reading
  pause/resume/stop), reports a dead capture with `pw-record`'s own error,
  and the daemon retries with 2 s → 30 s backoff instead of respawning every
  tick. Any change to the model, source, threshold or VAD timings re-arms
  within one supervisor tick (0.5 s).
- Phase 4 (the turn: utterance → transcribe → ask) and the echo guard's
  playback reason are not wired yet; the utterance is logged and unlinked.

Tests: 417.
## 0.20.0 — 2026-11-22

Kokoro-ONNX as a second voice (voice-v2, phase 2).

- `tts: "kokoro"` speaks through `kokoro-onnx` in a worker process: the daemon
  is still stdlib-only, and a disabled engine still costs no process and no
  RAM. Voice (`af_heart`, 54 names), blending, speed 0.5–2.0 and language are
  honoured; the model stays warm for `kokoro.keep_warm_s` (0 = unload after
  each line), and the worker is reaped on a provider switch or daemon stop.
- Sentences are chunked in the daemon (`speak.chunk_texts`) and the next chunk
  is synthesized while the current one plays, so Kokoro's 24 kHz clips start
  fast and have no audible gap. `tts:play` already carries `seq`/`parts`.
- `omikomorebi-wire voice status|setup|verify|remove` provisions everything
  under `~/.local/share/omikomorebi/voice`: a Python 3.13 venv (kokoro-onnx
  0.6.1, onnxruntime, numpy), the worker script, and the model/voices assets
  with size + sha256 checks (fp32/fp16/int8, default fp32), an offline
  `--from-dir`, a `--mirror`, and a smoke synthesis. Nothing is installed into
  the plugin folder or the system Python.
- Settings → Voice: an engine row (off/piper/kokoro), a Kokoro voice picker
  and speed, and the exact install hint when the worker is missing; the config
  reply carries `kokoro_ready`, `kokoro_voices` and `kokoro_health`.
- `omikomorebi-ctl voice doctor` prints every engine's health; `tts kokoro`
  switches, and the `tts` enum has three values (validated in config).
- Empty `kokoro.model`/`kokoro.voices` mean the data dir's own models folder.
- Measured here: cold first clip 0.96 s, warm 0.46 s, 488 MiB resident
  (`docs/voice-v2-measurements.md`).

Tests: 400.
## 0.19.0 — 2026-11-22

The TTS provider seam (voice-v2, phase 1).

- `voice/speak.py` is a facade now: `provider(settings)` selects the engine,
  `chunk_texts()` splits a spoken line for streaming, `synthesize()` returns a
  `Synth` (temp WAV, sample rate, duration), and `envelope()`/`play()` stay the
  shared lip-sync and playback sink.
- piper moved to `voice/providers/piper.py` unchanged: PATH then
  `~/.local/bin`, the voices from disk (current one first, `(missing)` when the
  file is gone), `length_scale`, the 180 s timeout and the empty-file failure.
  `voice/providers/base.py` holds the `Synth` record, and the registry in
  `voice/providers/__init__.py` is where a second engine registers.
- `Daemon._speak` plays a line chunk by chunk and pushes `tts:play` with
  `seq`/`parts` (optional; an overlay that ignores them still plays every
  clip). A failed first chunk is still a silent skip; a failed later chunk
  stops the line and keeps what was already heard.
- No user-visible change with `tts: piper`: the spoken line is capped at the
  240-character bubble limit, at the chunk threshold, so a piper reply is
  still exactly one clip.
- `config` gains the inert `kokoro` block (the settings shape for the next
  phase); the `tts` enum stays `off | piper` until that provider registers.
- Docs: the voice-v2 design set — `voice-pipeline-architecture.md`,
  `wakeword-openwakeword.md`, `tts-kokoro-onnx.md`,
  `voice-v2-implementation-plan.md` — with the six decisions settled.

Tests: 376.
## 0.18.19 — 2026-11-13

The Voice row picks from the voices you have, and says when piper is missing.

- The `piper.model` text field is a picker of the `.onnx` voices found on the
  machine: everything in `~/.local/share/piper/voices`, plus the folder of the
  configured model when it lives elsewhere. The configured voice is always the
  first row, marked `(missing)` when its file is gone, so the list can never
  hide the model the daemon would try to use.
- The picker and **test** are greyed while Voice is off, and while piper is not
  installed: speaking a sample through a provider that is off (or absent) did
  nothing, and a stale path looked like a working voice.
- The config reply carries the catalogue and `piper_installed`, so the card
  reports the machine instead of guessing. No install is managed: piper is
  still the user's `uv tool install piper-tts` (or the AUR package), and a
  voice is still their own file — the note under the picker says which when it
  is missing.
- `speak.binary()` is the one place that resolves the executable (PATH, then
  `~/.local/bin` where uv puts it); `speak.installed()`, `speak.catalogue()`
  and the synthesis path all use it.
- The test sandbox now points `XDG_DATA_HOME` at the temp root and the default
  piper model at a sandbox path, so the catalogue never reads the real
  `~/.local/share/piper`.

Tests: 362.
## 0.18.18 — 2026-11-12

The menu's config refresh lives on the right-click now.

- Asking for a fresh config when the menu opens moved from a root-level
  `onMenuOpenChanged` handler to the right-click branch that toggles
  `menuOpen`. Quickshell logged the handler as "Property value set multiple
  times" on load; the behaviour is the same.
- `mise run install` restarts the shell, which closes the overlay: after an
  install, summon it back with `omikomorebi-ctl show` (or the bar widget).

Tests: 353.
## 0.18.17 — 2026-11-12

The right-click menu: covered background and a grouped order.

- The menu card's height is the row count now (30 px per row plus the 8 px
  margins), not a fixed eight rows. With ten rows the last two — Sleep and
  Hide/Quit — were drawn outside the background; they are covered again.
- Rows are grouped and reordered: agent turns (Chat, Explain selection,
  Summarize selection), voice (Mute voice, Mute listening), status (Sleep,
  Hide), then Settings, About and Quit.
- The three agent rows keep their `agent` tag; the two voice rows now carry a
  `voice` tag on the right, mirroring them.
- The mute rows are only shown for a path that is on: Mute voice needs a TTS
  provider (`tts != off`), Mute listening needs Always listen. While sleeping
  they stay visible but disabled, as before.
- The README menu table lists the new order and the tags.
- Rows without a tag coerce a missing `hint` to `""`, so opening the menu no
  longer logs a QML "assign undefined to QString" warning.

Tests: 353.
## 0.18.16 — 2026-11-12

Cleanups: the Manual module, the corner policy, and the desktop vocabulary.

- `free_placement.py` is now `manual.py`, the name the Movement UI and the
  module docstring already used. The config value stays `free_placement` (the
  published name, still translated from the old `still`), and `manual` is
  accepted as an alias so a hand-edited config cannot fall back to smart follow.
- `Placement.floor_fallback` replaces the implicit "no flags at all" test in
  `follow()`: Manual is the only place with nowhere to fall back to, and it now
  says so.
- `corner.py` stays separate from `common.py`: it needs
  `whitespace.free_area_at`, and `whitespace` imports `common`, so merging would
  close an import cycle — and the corner choice is a policy, not geometry. The
  docstring records the reason.
- "World" is gone from the code and docs as a name for the Hyprland state:
  `_world()` is `_layout()`, `loops.world_loop` is `desktop_loop`, and the
  docstrings, the READMEs, `AGENTS.md` and `tests/test_world.py`
  (`test_desktop.py`) say desktop/snapshot. The old config keys `world` and
  `world_dwell` remain as one-time migrations.
- The wizard summary says "manual" instead of "free placement".

Tests: 353.
## 0.18.15 — 2026-11-12

Whitespace falls back to screen corners.

- When no free gap fits the box, whitespace now returns the screen's four
  corners instead of the floor: a follow lands on **TL**, then the roam walks
  the **TL → TR → BR → BL** ring. The floor is no longer used by whitespace.
- With gaps available nothing changes: the gaps stay ordered by distance to the
  current spot, then size, and a follow re-parks to the nearest one.
- Whitespace now uses the ordered follow and the unfiltered roam step. Both are
  no-ops for real gaps (they are clear by construction) and make the corner
  fallback follow/roam like the screen places.
- Placement README, the README table and the Movement help document the
  fallback.

Tests: 353.
## 0.18.14 — 2026-11-12

Screen perimeter: follow TL, walk all eight.

- A monitor change or first placement now follows to **TL** — previously the
  nearest stop. Window switches still never move a screen place.
- Roaming walks **TL → top-middle → TR → right-middle → BR → bottom-middle →
  BL → left-middle** in order, including a stop a window covers. Before, a
  covered stop was skipped.
- The eight stops come from the monitor alone and never reference the current
  spot, so the ring is stable.
- This was the last place using the clear-of-other-windows filter on the roam;
  it now only governs whitespace. Placement README gains a screen-places
  section, and the README table, Movement help and CHANGELOG follow.

Tests: 353.
## 0.18.13 — 2026-11-12

Screen corners: follow TL, walk all four.

- A monitor change or first placement now follows to **TL** — previously the
  nearest corner. Window switches still never move a screen place.
- Roaming walks **TL → TR → BR → BL** in order, including a corner covered by
  another window. Before, a covered corner was skipped, so a busy desktop could
  leave the character pinned to one or two corners.
- The four corners come from the monitor alone and do not reference the current
  spot, so the ring is stable.
- The screen perimeter is unchanged (still skips covered stops) until its own
  pass.
- Placement README, the README table and the Movement help follow.

Tests: 351.
## 0.18.12 — 2026-11-12

Window perimeter: frame stops, follow TL, roam while following.

- The eight stops now come from `clamped_window_frame`: each is used outside
  the window when it fits on the screen and clamped inside at the screen edge
  otherwise. Before, an off-screen stop was simply dropped, which could break
  the walk at an edge.
- A window switch **follows to TL** — previously the nearest stop.
- Roaming steps **TL → top-middle → TR → right-middle → BR → bottom-middle →
  BL → left-middle** on the current active window, **even while Follow window
  switches is on**. `roaming.py` no longer suppresses any place.
- The roam uses `pick_next_any`: the ring is walked in order, without jumping
  over a stop that a neighbouring window touches.
- The corners stay the plain frame corners here (no weighted corner pair).
- Placement README gains a window-perimeter section; Movement and wizard help,
  the README table and the Roaming notes follow.

Tests: 351.
## 0.18.11 — 2026-11-12

Window corners: outside the window is a hard rule.

- Between a corner's two choices, a spot outside the active window now always
  wins in **window corners**, ahead of the overlap/free weight. The clamped
  inside spot is used only when both members are inside (a full-height window
  at the screen edge, where no outside option exists). This keeps the
  character off the followed window's content even when the inside spot
  overlaps a little less.
- Smart follow keeps the outside preference as a tie-break only: the pointer
  still decides between two equally covered positions.
- `corner.choose` takes `outside_first`; window corners sets it, smart follow
  leaves it off. The window perimeter pass can opt into the same flag.
- Placement README and the Movement help document the rule.

Tests: 349.
## 0.18.10 — 2026-11-12

Window corners: stable choice, outside before inside.

- The corner choice no longer references the character's current spot. On a
  fully tiled window every position is covered, so the weight tied and the
  distance to the current corner decided — TL was the outside position on the
  first visit and the clamped-inside one after a lap. The four chosen spots are
  now a property of the world, so the roam visits the same ones every cycle.
- A tie now prefers the position **outside** the active window; a spot clamped
  inside it (no room at a screen edge) is the fallback. This applies to smart
  follow's corner pair too, before its pointer tie-break.
- `corner.choose` takes the active window; window corners passes only the
  world, smart follow also passes the pointer.

Tests: 349.
## 0.18.9 — 2026-11-12

Window corners: weighted, follow to TL, roam while following.

- Each corner now has two outside choices, side-aligned (`Left-Top`) or
  edge-aligned (`Top-Left`), and so on for the other three. The same scorer as
  smart follow picks one: `overlap% * CORNER_OVERLAP_WEIGHT - free% *
  CORNER_FREE_WEIGHT`, lower wins, with the current spot as the tie-break and
  both members clamped to the screen. The scorer lives in the new
  `placement/corner.py`, shared with smart follow.
- A window switch **follows to TL** — previously the nearest corner.
- Roaming steps **TL → TR → BR → BL** on the current active window even while
  **Follow window switches** is on. `roaming.py` now only suppresses the window
  perimeter's roam; window corners roams regardless.
- The roam step uses `pick_next_any`, so a chosen corner is visited even when a
  neighbouring window touches it; the corner weight already chose it.
- The placement README documents the corner pairs, the follow policy and the
  roam, and the Movement/wizard help follow suit.

Tests: 348.
## 0.18.8 — 2026-11-12

Smart follow: entering the centre from a diagonal.

- When the pointer enters the centre cell from a diagonal corner, the
  character adjusts vertically to that side's middle: BL/TL → ML, BR/TR → MR.
- Entering the centre from a side middle or a top/bottom middle keeps the
  current spot; the centre is still a dead zone otherwise.
- `corner_side` identifies the corner the character is on; `side_middle`
  returns the clamped ML/MR perch. The placement README documents both.

Tests: 343.
## 0.18.7 — 2026-11-12

Smart follow corners, weighted.

- At a corner the 3×3 cell has two outside choices: side-aligned
  (Left-Bottom) or edge-aligned (Bottom-Left), and the same for the other
  three corners. Both are clamped to the screen, then scored.
- The score is `overlap% * CORNER_OVERLAP_WEIGHT - free% *
  CORNER_FREE_WEIGHT`; lower wins, and the pointer distance only breaks a tie.
  `overlap%` is the box's overlap with every mapped window; `free%` is the
  free-screen gap containing the box divided by the monitor area. The weights
  are constants in `common.py`.
- This makes a screen-edge corner go outside above/below when that space is
  free (the horizontal side is clamped inside and overlaps the active window),
  and makes a corner covered by a neighbour choose the free side. With both
  corners free, the larger gap wins before the pointer distance.
- The 3×3 cells, the centre dead zone, the outside/clamped rule and the
  no-autonomous-roam rule are unchanged. The placement README now documents
  the whole smart-follow model and the corner weight.

Tests: 341.
## 0.18.6 — 2026-11-12

Smart follow: outside when possible, inside at the edge.

- Removed the free-gap / free-frame / inside / over-neighbour priority. It
  introduced inconsistent jumps.
- The 3×3 cell picks the frame position. That position is used **outside** the
  window when it fits on the screen; when it does not (typically a window
  against a screen edge), the same position is **clamped inside** at the
  screen edge.
- The centre cell remains a dead zone; window/monitor changes still re-anchor.

Tests: 341.
## 0.18.5 — 2026-11-12

Smart follow, the 3×3 grid and free space.

- The active window is split into **nine cells** (three vertical columns and
  three horizontal rows). The pointer's cell picks the stop; the character's
  centre is compared with the thirds, so clamped edge stops keep their intended
  column and row.
- The **centre cell is a dead zone**: with no frame stop there, the character
  stays put until the pointer enters another cell. A window/monitor change
  still re-anchors, and a first placement borrows the nearest side middle.
- Candidate priority is now: **free frame stop** outside every window → **free
  gap** between windows (whitespace-style parking) → the clamped stop **inside**
  the active frame → a stop **over a neighbouring** window. A left-edge window
  uses free space above/below when it exists; a free gap wins over sitting
  inside the frame; over-a-neighbour is the last resort.
- Smart follow may still cross a neighbouring window when that is the only
  candidate; the other places keep their window avoidance.

Tests: 343.
## 0.18.4 — 2026-11-12

Smart follow's thirds and its outside preference.

- The active window is split into **left/centre/right thirds**. The pointer's
  third picks that column; the centre picks the top/bottom middle; the nearest
  stop in the column follows the pointer vertically. This stops the character
  from choosing a middle stop while the pointer is still in an outer third.
- The character's **centre** is compared with the window's thirds, so a
  clamped stop on a screen-edge window keeps its intended column (the left
  column stays left at x=8).
- Stops **outside** the active window are preferred. A left/right side blocked
  by the screen edge now borrows the top/bottom middle outside the window
  instead of sitting inside the window frame; the clamped inside stops are
  only used when no outside stop exists (e.g. a maximized window, where the
  frame is the screen rim).
- Tests: 337.
## 0.18.3 — 2026-11-12

Smart follow's horizontal steering and edge gap.

- Horizontal steering works again: smart follow's frame is the anchor, so the
  right/left stops are not filtered out by a neighbouring window. The character
  may sit over that window; the other places still avoid non-active windows.
- The edge test uses the **actual gap** between the window and the usable
  screen edge, with the fixed `EDGE` (8 px) as the threshold. It no longer
  looks like a value relative to the window size. The window must genuinely sit
  within the screen margin to have its perches clamped to the edge.
- Tests: 333.
## 0.18.2 — 2026-11-12

Smart follow, on the window's outer frame.

- Its anchor is the active window's **outer frame**. Where the window touches
  a screen edge, the frame stop on that side is clamped to the edge; a window
  that merely has no room above (but is not at the top) drops that perch
  instead of being shoved over the window.
- It **follows window switches**, and the **pointer steers only while it is
  inside the active window** (nearest frame stop, with hysteresis). Outside the
  window the pointer does not move it.
- There is no autonomous roam: the pointer is the clock. The Movement summary
  says `cursor-steered`, and the Roaming row shows an active
  **cursor-steered** chip instead of the four profiles. Click safety still
  waits while the pointer is on the character.

Tests: 331.

## 0.18.1 — 2026-11-12

Window orbits stop wandering while the window anchors them.

- **Window corners** and **window perimeter** stay on the followed stop while
  **Follow window switches** is on. Turn follow off to roam the corners/frame;
  the Roaming row is disabled with that explanation while follow is on.
- With follow off, a smart-follow **window change alone** no longer re-anchors;
  the pointer still steers it when it moves against the new frame.
- The Movement summary now says **follows windows** or **screen-anchored**, so
  the four window places and the two screen places are distinguishable at a
  glance.
- Whitespace candidates are de-duplicated, so two gaps sharing an anchor can
  no longer stall a roam on the same spot.

Tests: 325.
## 0.18.0 — 2026-11-12

Movement, rebuilt around one question per layer.

- **Movement** is its own Settings section: **Where it sits** (seven places),
  **Follow window switches**, **Roaming**, and **How it moves**. Idle mood is
  no longer next to them; motion style is no longer in Look.
- Places now declare their triggers and expose only ordered **candidates**;
  the old per-mode `tick()` is gone. `position/` became `placement/`,
  `motion.py` became `roaming.py`.
- **Window perimeter** is new: the active window's eight frame stops, walked
  clockwise. Window and screen corners are four stops, **TL → TR → BR → BL**;
  the screen perimeter is the eight-stop rim. The floor is the fallback when
  no place candidate is clear.
- **Smart follow is cursor-steered**: it sits on the window-frame stop nearest
  the pointer, with hysteresis, and does not roam. While the pointer is on the
  character it waits, so the mouth and the menu stay reachable.
- **Window corners and window perimeter stay on the followed stop while
  Follow window switches is on**; turn it off to roam the corners/frame. With
  follow off, a smart-follow window change alone no longer re-anchors (the
  pointer still steers it).
- The pointer is no longer a general placement input: the cursor-window
  follow and the step-aside trigger are gone. No candidate-avoidance penalties.
- **Panels pause movement** for Settings, the docked chat, the menu and the
  first-run wizard. The popped-out chat is a normal window and does not pause.
  A change during a panel is followed when it closes, not silently consumed.
- The **speech bubble** now picks a side: top by default, then bottom, right
  or left, clearing the bar. `BUBBLE_ROOM` and the top-perch restriction are
  gone. The daemon clears a bubble after the same reading pause, so movement
  resumes, and the input mask stays on the character wherever the bubble sits
  (the mouth and menu are always clickable).
- `follow_active` is the one new config key. Tests pin the candidate orders,
  the cursor-nearest follow, the click-safe guard, panel pending, and the
  bubble sides (`tools/bubble.js`).

## 0.17.0 — 2026-11-12

soVITS is gone.

- Removed the self-hosted GPT-SoVITS provider. It is not native to Omarchy and
  could not be verified on a stock install (it needs a resident GPU server and
  a reference clip), so piper is now the only voice engine. The Settings and
  wizard rows, the bar schema, the CLI enum, the config defaults and
  `speak.py` all drop the arm.
- A stored `tts: "sovits"` becomes `off` and its `sovits.*` knobs are dropped
  when the config is read; `omikomorebi-ctl tts sovits` fails like any other
  unknown provider.
- README, `docs/voice-out.md`, the agent contract and the skill describe piper
  only. The contract's stale 120–480 size range is corrected to 160–320.

## 0.16.3 — 2026-11-12

The size has one range, and the Settings slider is it.

- Settings → Look → Size is a continuous **160–320** slider with the live value
  in px. The four 160/210/260/320 buttons are gone. The wheel moves in 40 px
  steps (160 · 200 · 240 · 280 · 320), and the slider follows the wheel and the
  right-drag while it is not being dragged, so the two never disagree.
- The range and the step live in `qml/plugins/Size.js` and are used by the
  slider, the wheel, the right-drag and the daemon (`config.SIZE_*`). The old
  120–480 CLI window and the 120–400 wheel/drag window are gone; a stored
  out-of-range size is clamped on load and on save.
- `tools/size.js` (`mise run check-size`) and `tests/test_size.py` pin the
  constants across QML and Python.


The eyes rest when the face is not the point.

- Pointer-following pauses while a card is open (settings, chat — docked or
  popped out — and the first-run wizard), while the menu is open, and while
  the character sleeps. The gaze centers the moment one starts, and re-aims at
  the last known pointer when the last one closes, instead of waiting for the
  next 4 Hz feed.
- The rule lives in `Gaze.js` next to the mapping, with cases in
  `tools/avatars/gaze.js`, so the list of "resting" states is tested.

## 0.16.1 — 2026-11-12

The About card catches up.

- Settings → About shows the running version (it reads the manifest, so the
  stale 0.15.0 was the installed copy lagging behind), MIT, the repository
  link, and the **same credits as the README**: Omarchy, Pawmpt, Mocchi and
  Dragosol, each with a clickable source link.
- README credits now name Omarchy's agent skills and say that Mocchi is an
  optional, files-only install; the About card mirrors that list.
- Search: `credits` lands on the new About section.

UI and docs only; 322 tests, gate and settings index green.

## 0.16.0 — 2026-11-12

Skills, and a dependency-free handshake.

- The plugin ships its own skill (`skills/omikomorebi/SKILL.md`) and links it,
  plus any installed pack, into `~/.agents/skills`: symlinks, never copies;
  dangling links heal, real folders and foreign links are left alone.
- Omarchy has no plugin dependency model, so **Mocchi is optional and
  detected**. Its triage skill is linked when the checkout is present —
  including the "installed but disabled" state, which is exactly
  `omarchy plugin add` without `--enable`. **Settings → Agent → Skills**
  installs it (files only, no bar icon) and can unlink it;
  `omikomorebi-ctl skills` is the same surface.
- The reply contract names the Omarchy skills that exist and the companion's
  own; when Mocchi is missing it offers the Settings tab once and is told not
  to install anything from a conversation. `skills: auto|off` leaves
  `~/.agents/skills` alone.
- Search: "mocchi" lands on Skills. The Mocchi credit joins the README.
- Tests: 322 (19 new: every link state, install without `--enable`, the first
  stderr line, the instruction variants, and a HOME-sandboxed suite).

## 0.15.0 — 2026-11-12

The trust page.

- A **Security and privacy** section in the README: plugins run unsandboxed in
  the shell and as a user service, the exact files the daemon and the first-load
  wiring touch, when the microphone opens, what goes to the agent or brain
  endpoint, and the honest note about headless agents' unattended flags.
  Selection and clipboard handling, the once-per-login failure notification,
  and the absence of telemetry are stated there too.
- `extras/hyprland-binding.lua` and `extras/omarchy-menu.jsonc`: copy-paste
  forms of the optional keybinding and menu entry, both calling the same CLI.
- The README's keybinding snippet was still the old `keybind = …` form, which
  this Omarchy's Lua config does not read; it now shows `o.bind(…)`.

## 0.14.0 — 2026-11-12

Install is the whole install.

- On the first shell load the plugin wires itself: `omikomorebi-ctl` is
  linked into `~/.local/bin`, its systemd user unit is *linked* from the
  plugin folder (never copied, so `omarchy plugin update` keeps it current),
  and the daemon is enabled and started. A unit file already at that path is
  enabled but never overwritten.
- `omikomorebi-wire auto|on|off|status` is the one helper; **Settings →
  Behavior → Daemon service** is the switch. `off` records a state marker and
  disables and stops the unit; every later load respects it, and `on` undoes
  it. A wiring failure notifies once per login with the command that fixes it.
- The README install is now one command, and removal lists the two links it
  made.
- Twelve sandboxed wiring cases (`test_wire.py`): idempotence, the off marker,
  a real file or a foreign link in the way, a dead unit symlink, a manual unit
  copy, and a failing `systemctl link`.

## 0.13.0 — 2026-11-12

Every agent Omarchy ships is now usable, not just the ones with a headless mode.

- **terminal** in the chat header hands the composer's text to
  `omarchy agent prompt`, so Omarchy opens the system default agent in a
  terminal with its own per-agent flags. It appears when the chosen agent is
  TUI-only or its binary is missing, and an empty draft just opens the agent.
  No duplicate launcher table, no shell string: the prompt is one argv element.
- A default agent that is not installed is no longer adopted. Omarchy allows a
  name to be set before its install finishes (or after it was removed);
  adopting it only dead-ended the first turn. Settings now says when the
  default is set but missing, and the chat's error says where to install it.
- **follow Omarchy's default** clears the pin when the machine's default
  changed, so the one-time adoption stops being a mystery.
- `omikomorebi-ctl settings [section]` opens the card on a named tab
  (`look`, `agent`, …), which is how the chat can point at a setting.
- The agent table lost the retired `gemini` name and gained the reasoned
  `INTERACTIVE_ONLY` list for every menu agent this daemon cannot drive.
  `tests/test_agents.py` checks that list against the live Omarchy menu and
  `omarchy-agent`, so a new agent fails the suite instead of becoming a grey
  button nobody notices.

## 0.12.0 — 2026-11-12

The chat can leave the dock.

- **float** in the chat header opens the conversation as a normal window
  (movable, resizable, tileable); **dock** returns it to the card beside the
  character; **close** ends it. Escape closes the window too.
- The window is created only while popped out and destroyed on dock or close,
  so no hidden window lingers. The docked layout yields its space while popped.
- A tiled window keeps a readable 640 px conversation column instead of
  stretching bubbles to the screen edges. A Hyprland title rule floats it at
  460 × 620; the README has the Lua snippet.
- `{"chat": true, "popout": true}` on the summon payload opens it directly.

## 0.11.0 — 2026-11-12

Find a setting: the Settings header has a search box.

- A static index of 24 headings across the seven sections, each with the words
  people actually type ("sleep", "pointer", "mute", "ask acting", "new
  session"). Every word must match; a pick switches to the section and scrolls
  to the heading.
- `tools/settings.js` checks that every anchor still exists in
  SettingsCard.qml, that the section ids are the nav's, and that the expected
  searches land. It runs in `mise run check` as `check-settings`.

## 0.10.0 — 2026-11-12

**Ask before acting**: the permission cards now have a way to appear.

- Settings > Agent > Acting > **ask before acting** (off by default) writes
  the companion workspace's `opencode.json` with OpenCode V2 ask rules for
  commands, edits, web access, outside folders and subagents. Reads, globs and
  greps stay allowed; OpenCode's own `.env` asks remain.
- Off removes exactly the file the plugin wrote; a config you already have in
  the workspace is never touched (the setting then has no effect, and the
  daemon logs why). The policy is applied on startup and on every settings
  change.
- Verified live: enabling the policy made a real `pwd` request appear in the
  panel; **allow once** ran it, **deny** rejects it. Disabling removed the
  policy file.
- The test sandbox now points the default workspace inside itself, so no test
  can read or write the live agent workspace.

## 0.9.0 — 2026-11-12

When OpenCode asks before an action, the chat panel can answer it.

- Pending permission requests are read from OpenCode's own session API with
  every history poll and shown above the transcript: **allow once**,
  **always**, **deny**. They are real requests, not a re-implementation; the
  TUI and the panel answer the same one.
- The action is shaped for the panel (`bash` → "Run a command", resources in
  a three-line preview); long or unreadable requests are capped or dropped
  without breaking the transcript.
- Reply ids and decisions are validated before the API call. Headless agents
  have no permission requests, so their payload stays empty.

## 0.8.0 — 2026-11-12

The chat panel closes the loop with the agent's own tools.

- **new** in the header starts a fresh session. The previous one stays in the
  agent's own history; the panel clears and the next poll creates/reopens.
- **open** (OpenCode only) opens the same session in the OpenCode TUI, in the
  character's workspace folder. Headless agents have no session to reopen, so
  the button is hidden. The session id is validated before launch and the
  workspace path goes in as an argument, not a shell string.

## 0.7.0 — 2026-11-12

Ask about what you highlighted: the menu's **Explain selection** and
**Summarize selection** send the primary selection with the question.

- Read only when you click, never in the background; bounded to 4000
  characters; control characters dropped.
- The selection is wrapped in a random delimiter and marked as data, not
  instructions, so a prompt inside it stays text.
- The turn wakes a sleeping character and opens the chat panel.

## 0.6.0 — 2026-11-12

The character can doze off on its own.

- **Fall asleep after** a chosen quiet spell (off by default; 5, 15, 30 or 60
  minutes) in Settings → Behavior → Rest. A quiet, idle, panel-free character
  tucks into an empty corner, closes its ears and mouth, and stops roaming —
  the same regime as the menu's Sleep.
- Any real turn wakes it and restarts the clock: a chat message, a listen, an
  ask, or the menu's **Wake up**. Opening Settings or the chat does not.
- Panels, music and video hold the timer: a card, a playing track or a video
  is a reason to stay awake.
- A sent chat message now wakes a sleeping character too; previously the
  panel could keep him asleep.

## 0.5.0 — 2026-11-12

The character looks at you. The eyes follow the pointer across the screen,
inside the kit's own gaze box, and the Look section can turn it off.

- The overlay is click-through, so QML never sees the pointer off the
  character. The daemon reads Hyprland's global cursor at 4 Hz and pushes
  `pointer <x> <y>`; `Gaze.js` maps it to the player's -1..1 vector, with full
  tilt at 1.4× the character's size. The point is re-sent every 2 s while
  still, so a reconnected overlay catches up without a new hello line.
- Settings → Look → **Eyes** toggles it (`eyes_follow`, default on). Settings
  open rests the eyes while the cog is the face; sleeping stops the feed.
- The gaze math is pinned by `tools/avatars/gaze.js` (11 cases, including a
  second monitor and the clamp) and runs in `mise run check-avatars`.

## 0.4.0 — 2026-11-12

The chat panel becomes a working conversation: an answer can be copied,
retried, extended or simplified, and a long run can be stopped.

### Chat

- **Stop.** While the agent works the composer shows a stop button. OpenCode
  is interrupted through its own session route; a headless agent's process is
  killed, and the transcript records "Stopped." instead of an empty answer.
- **Copy.** The last answer goes to the clipboard through the daemon on stdin
  (never as a command-line argument), with a "copied" confirmation.
- **Retry, go on, simpler.** Resend the last question, or ask the agent to
  continue or simplify its last answer.

## 0.3.1 — 2026-11-12

The character work gets a regression net: geometry, morphs and the mouth are
checked before a change ships, and preview sheets are one command.

### Tooling

- **The paint mapping is shared.** `qml/plugins/omi/Paint.js` owns the
  whole-cell scale, the pixel snapping and the one-pixel frame clamp. The
  canvas and `tools/avatars/render.js` both use it, so the checks exercise the
  shipped formula rather than a copy.
- **The mouth has a state table.** `qml/plugins/omi/Face.js` is the only place
  that decides whether the diamond shows.

### Tests

- **Render invariants.** Every mode's rest, one full loop and the morph in and
  out are sampled at the sizes the app draws (22 px bar, 64 px preview,
  120–400 px overlay). The check fails on a blank frame, a frame piece below
  one device pixel, a body off the view, a bad anchor, or a non-finite rect.
- **The mouth's reported cases.** `tools/avatars/face.js` covers hover on the
  media face, the Settings cog, gallery playback while the card is open, mute,
  speaking/love/success, and the return to idle.
- **Previews.** `mise run previews` writes a contact sheet and one five-frame
  strip per mode to `/tmp/omikomorebi-previews`.

## 0.3.0 — 2026-11-12

A character system on the official `omi-kit` v1 format. Ghostmi, an original
MIT terminal ghost, becomes the default; Omi, the official Omarchy mascot, is
selectable and stays position-only.

### Characters

- **Ghostmi is the default.** An original terminal ghost drawn from rectangles:
  a thin 10-unit outline, a wide rounded head, a tall body, a shimmering
  particle hem, asymmetric `> |` eyes in the upper half and a diamond mouth
  just below center that appears on hover, stays while speaking or loving,
  and blinks. Twenty adapted modes cover every daemon state and the idle
  tiers; it occasionally turns all the way around. Ghostmi is MIT and may use
  every motion style.
- **Omi is an installed pack.** The official `omi-kit` v1 data and reference
  player are vendored unmodified at a pinned commit, with the upstream license
  and `SOURCE.md`. The Omi design stays under its own reservation; the plugin's
  MIT license does not cover it.
- **Selection is a setting.** `avatar` defaults to `ghostmi`; **Settings → Look
  → Character** and the first-run Look page show live previews. The daemon
  validates the id, normalizes unknown values to the default, and pushes
  `avatar <id>` to the overlay and the bar.
- **Motion is capability-gated.** Ghostmi is `full`; Omi is `position`. For Omi
  the spring still moves the whole item, but goo/squash/stretch, the CRT
  collapse, the matrix glitch/dissolve, and the hover breath are off. The
  Settings buttons for those styles are disabled for Omi, without rewriting the
  stored style.

### Architecture

- **One format, one player.** Every pack is an `omi-kit` v1 `kit.json` plus this
  project's `app.json` (state faces, idle tiers, anchors, capabilities). The
  official `vendor/avatars/lib/omi.js` draws all of them;
  `vendor/avatars/kits.js` is the generated QML bundle.
- **The daemon reads packs through `avatars.py`.** `activity.py` takes its
  pools and holds from the active pack; `commands.py` validates `config set
  avatar`; `state.py` mirrors the avatar for the bar.
- **The old fork is gone.** `vendor/omi-kit/` and `tools/{build-kit,
  kit-runtime,check-kit}.js` were replaced by `vendor/avatars/` and
  `tools/avatars/{build,check}.js` + `tools/avatars/sources/ghostmi.js`.
- **The five display layers are unchanged.** The character selects the
  `animation_library`; position, cadence, activity, and motion style stay
  independent.

### Agent

- **The workspace speaks as the active character.** The runtime instructions
  and the agent session title use the character's name instead of a hard-coded
  "Omi".
- **Actions are one-shot.** The instructions forbid loops, retries, background
  jobs and timers, and ask the agent to open a web app with
  `omarchy launch or focus webapp` so an existing window is focused instead of
  duplicated.

### Settings and first run

- **Look** starts with **Character** (Ghostmi/Omi previews and license notes),
  then ink, size, and the motion styles.
- **The first-run Look page** gains the character choice; the six-page shape is
  unchanged.
- **About** describes the active character and the kit.

### Licensing

- Root `LICENSE` remains MIT for the plugin code.
- `THIRD_PARTY.md` and `vendor/avatars/omi/{LICENSE,SOURCE.md}` separate the
  MIT player/format from the non-MIT Omi design.
- `vendor/avatars/ghostmi/LICENSE` is MIT; the design notes record the
  clean-room origin.

### Tests

- Added `test_avatars.py` (ids, fallbacks, state faces, idle tiers, holds).
- Config tests cover the default and unknown-avatar fallback; commands tests
  cover switching and rejecting an unknown avatar; integration tests cover the
  `avatar` hello line and live push; the state test covers the mirrored avatar.
- `mise run check` now runs `check-avatars`: the generated data, every pack's
  structure, and both the official Omi and the Ghostmi conformance.

## 0.2.0 — 2026-11-06

Omi becomes a full desktop companion: a decoupled display engine, six ways to
sit, a mood system fed by the animation kit, a reworked settings surface, and
an agent that can act on the machine.

### Architecture

- **Five decoupled display layers.** The display logic is split into
  `position_modes` (where Omi sits), `motion_profile` (how often he moves on
  his own), `activity` (which idle face he shows), `motion_styles` (how a move
  looks), and the kit's `animation_library` (which faces exist). A change in
  one layer does not reach into another's state.
- **The `desktop/` package was rebuilt.** `stage.py` became `hyprland.py`
  (Hyprland reads plus `HyprlandState`), `behavior.py` was removed, `motion.py`
  is now a `Motion` class, and `activity.py` is new. The old position modules
  (`auto`, `corners`, `gaps`, `still`, `wander`, `sleep`) were replaced by one
  module per mode, each exposing `spot()` and `tick()`.
- **Config migration and safety.** `position_mode`, `idle_activity`,
  `motion_profile`, `motion_style`, and `motion_on` replace the old
  `position`/`world`/`world_dwell`/nested `motion` keys. Old settings files are
  translated once on read, and the settings file is now written atomically.

### Display and motion

- **Six position modes:** smart follow, window corners, screen corners, screen
  perimeter, whitespace parking, and free placement. Every mode owns its own
  autonomous tick; there is no shared wander default. Follows (window switch,
  cursor move, cursor on Omi) still happen within about 3 seconds.
- **Four roaming profiles:** off, calm 60 s, normal 20 s, energetic 8 s. The
  profile is only the dwell between idle moves; follow triggers work with it
  off.
- **Four idle activity levels:** off, calm, balanced, lively, with cumulative
  rotation pools of 4, 13, and 23 moods. The rotation runs on its own ~1 s
  clock, never repeats the current mood, and never uses a state face. It is
  validated against the kit's `idle_moods` table, and an agent's explicit
  reaction outside the level is skipped.
- **Seven motion styles:** calm, bouncy, jelly, rolling, teleport,
  matrix-stylized, and matrix-particle. Teleport collapses Omi to a CRT line,
  jumps, and reopens; matrix-stylized glides near-critically and glitches the
  face; matrix-particle is underdamped and dissolves him into points.
  `motion_on` switches the transit without changing the cadence.
- **Sleep is a regime, not a mode.** Falling asleep tucks Omi into an empty
  corner once, closes the ears and the voice, stops autonomous movement and
  the rotation, and holds the position until wake. Panels do not wake him; a
  real turn or the menu's **Wake up** row does.

### Animation kit

- **The kit is the animation library.** `vendor/omi-kit/omi.json` carries the
  shared 13-piece frame, 32 faces, 39 named animation tracks, `idle_moods`, and
  `state_faces`. The QML player and the daemon read the same file.
- **The kit schema was aligned with the five layers.** The idle mood table and
  the state→face bindings are now data, not duplicated in the daemon and
  `Animations.js`. The gallery was regrouped; the resting face is `omi`;
  `email` and `message` were added under Notifications; the piece vocabulary is
  `parts`.
- **Generated runtime and conformance.** `tools/kit-runtime.js` expands the
  shared frame, `tools/build-kit.js` writes `omi-kit.js`, and
  `tools/check-kit.js` verifies the player against `conformance.json`. The kit
  remains one copy in the repository.
- **Avatar effects.** The mute mark is red, follows the face's right eye and
  the body bob, and unmutes on click. The Settings cog bobs with the face,
  effect previews survive the repeat gap, and the notification faces are in the
  gallery.
- **Attribution.** Omi and the kit are attributed to Taha Hossein Nejad.

### Agent, chat, and voice

- **The agent registry is the system menu.** Omarchy's roster is read live; Omi
  adopts the system default once, after which the choice is his. The settings
  card lists every agent, greys out ones without a headless mode, and offers
  the Omarchy picker.
- **Omi can act.** The workspace instructions teach him the `omikomorebi-ctl`
  surface and Omarchy's command registry, so "go to sleep", "move to the
  top-left corner", "take a fullscreen screenshot" or "lock the screen" land as
  real state, settings, and commands. Persistent changes go through the
  installed `omarchy` skill. A sleeping reply keeps him asleep.
- **One conversation.** Omi keeps his own agent session (OpenCode gets a
  dedicated "Omi" session; other agents answer headlessly in the same folder).
  Voice, dictation, and the composer share it; **new session** clears it.
- **Panel handshake and pause.** The overlay replays the full state after
  `hello`, including the current spot. Panel state pauses roaming and the idle
  rotation while Settings is open.
- **Voice path (unchanged).** voxtype remains the STT path; piper and
  GPT-SoVITS remain the optional TTS providers; Always listen uses the local
  RMS VAD. Mutes still compose by key from the config baseline plus the sleep
  and media holders.

### Settings and first run

- **Settings is a section menu:** Look, Behavior, Voice, Media, Agent,
  Animations, and About. `AboutCard.qml` was folded into Settings.
- **Behavior** gained the six position modes with per-mode help, the roaming
  profile, the idle mood level, and at-startup visibility.
- **Look** gained the seven motion styles (with a demo) alongside ink and size.
- **Animations** is the kit gallery: pick a face, play it three times on the
  live Omi, and stop to return to the current face.
- **The first-run wizard** was updated for the new settings: language first
  (reply and hearing), voice, look (ink, size, motion style),
  placement/roaming/idle mood, startup/hearing, and the chat agent. Changes
  apply live; Finish opens the chat; skip marks setup done; Esc leaves it
  pending.

### Protocol, CLI, and tests

- **The ctl surface** gained `panel`, key validation for `config set` (unknown
  and read-only keys are rejected), and the reworked agent verbs. `status` now
  reports `position_mode` and `motion_style`; `place` and delivered moves go
  through `Motion.on_move`; size changes reset the dwell.
- **The world loop** is gated only on Hyprland availability, and the new
  `activity_loop` runs unconditionally on its own clock.
- **Tests** grew with `test_activity.py` and expanded `test_world.py`,
  `test_config.py`, `test_commands.py`, `test_agents.py`,
  `test_daemon_state.py`, and `test_integration.py`. The suite remains
  sandboxed away from the live config, state, and desktop.

### Fixes

- The overlay panel handshake no longer loses the state after `hello`.
- The mute face no longer loses to About playback; the mute mark renders over
  the face and follows the eye.
- Effect previews keep playing through the repeat gap.
- The KomorebiUltra references were removed from the docs.

### Removed

- `daemon/omikomorebi/desktop/stage.py` and `behavior.py` (replaced by
  `hyprland.py` and `HyprlandState`).
- The old position modules (`auto`, `corners`, `gaps`, `still`, `wander`,
  `sleep`).
- The separate `AboutCard.qml`; About is a Settings section.
- The `world` setting and ctl verb; `motion_profile: off` is the new "no
  autonomous moves".

### Documentation

- The README was restructured (pitch → install → first run → usage →
  architecture) and documents the five display layers, the kit, and the
  daemon.
- `AGENTS.md` was added as the development guide for coding agents.
- `docs/voice-out.md` was refreshed and the KomorebiUltra references were
  dropped.

## 0.1.0 — 2026-11-04

Initial release: the Omarchy shell plugin and Omi, the QML companion; the
voxtype → default-agent → bubble pipeline; optional piper/SoVITS voice; the
bar widget; the settings surface; and the language-first setup wizard.
