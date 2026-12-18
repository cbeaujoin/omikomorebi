# Settings

`omikomorebi-ctl settings`, the menu's **Settings…**, or the bar widget's
right-click. A section menu on the left, the active section on the right. The
header's search box filters an index of every setting heading and jumps to it.

| Section | What is there |
| --- | --- |
| **Look** | Character (Ghostmi or Omi, with a live preview), ink (theme, Omarchy accent, or custom), size (a 160–320 slider; the wheel moves in 40 px steps), and eyes follow the pointer (on/off; rested while a card or the menu is open or the character sleeps). |
| **Movement** | Where it sits (seven placements, with an explanation), follow window switches (on/off), roaming (off/calm 60 s/normal 20 s/energetic 8 s), and how it moves (instant or animated: calm/bouncy/jelly/rolling/teleport/matrix/particles, plus **demo**). |
| **Behavior** | Idle mood (off/calm/balanced/lively), fall asleep after (off/5/15/30/60 min of quiet), at-startup visibility, and the daemon service. |
| **Voice** | Standing listening and voice mutes; hearing with voxtype (2/4/8 s, a record button for the hearing check (capture, transcribe, send as a turn), the voxtype settings cog, **hearing language** — written to voxtype's active engine key for our capture only; the choices come from voxtype's own schema, and an English-only whisper model still needs a multilingual sibling for other languages); **Hands-free listening** (off / wake word / always listen / push to talk, one at a time — they share the microphone; the wake mode adds model, threshold, trailing silence, a play/stop button for the 30 s score log, armed/unavailable status; push to talk holds the chosen key — captured by pressing it, or a mouse button, just below the mode — and sends the phrase on release without touching voxtype's own keys or config); TTS provider (off/piper/kokoro/pocket, a play/stop button that speaks a localized welcome line — reply language, then hearing language, else English — and a picker of the voices found on the machine, hidden while Voice is off and greyed when the engine is not installed); **Kokoro** voice and speed; **Pocket** voice, full/int8 weights and install note (all 27 pinned voices shown as `name (language)`; three carry non-commercial terms); whether agent replies are spoken or bubble-only (speech can be enabled before a provider is chosen). |
| **Media** | Auto-mute voice and/or listening while music plays; hide for real fullscreen and video (a maximized or tiled window keeps him on top). |
| **Agent** | The chat agent (Omarchy's default until you pick one; agents without a headless mode are greyed out and reachable through the chat's **terminal** button), **reply language** (part of the agent contract: changing it re-instructs the running session on the next turn; it does not switch TTS engines), the workspace folder, **new session**, and **Skills** (off by default; the `~/.agents/skills` links and the optional Mocchi triage pack). Turns run unattended: the allow-all flags are always inserted, so nothing stops on a permission prompt, and the legacy workspace `opencode.json` is removed once, on an exact byte match only. |
| **Animations** | The active character's modes plus the two drawn effects (the Settings wheel and the mute face). Picking one plays it three times on the live character, and a play/stop control replays or stops it (stop returns the current face). |
| **About** | The plugin version, the installed Omarchy release (`omarchy version`), the author credit, an **open an issue** link prefilled with both versions, and the character/kit note. |

Always listen keeps a 16 kHz capture with a local RMS VAD (about 0.6 % of a
core for the daemon, plus the recorder, ~9 MB) and runs the normal voxtype
transcription only for complete phrases. Push to talk opens the microphone only
for the duration of the key hold: Hyprland gets a runtime press/release binding
on the chosen key or mouse button (F8 by default; F9 and Right Alt stay voxtype's), voxtype
still transcribes, and the key is unbound as soon as the mode is off. Nothing is written into
`~/.config/hypr`; a compositor reload drops the binding and the daemon
reinstalls it on its next check.

## Sleep

**Sleep** closes his ears and his voice for as long as it lasts; the two mute
rows go grey in the menu. He tucks into the emptiest corner once, whatever the
placement. Opening a panel does **not** wake him: Settings draws its
turning cog over the sleeping face, and closing it returns to the sleep. A
real turn (a sent chat message, a successful listen) or the menu's **Wake up**
row wakes him.

