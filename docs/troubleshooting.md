# Troubleshooting

- **"daemon unreachable"** — start it with
  `systemctl --user start omikomorebi` and read
  `journalctl --user -u omikomorebi -n 100`. If the journal says there is no
  runtime folder, the daemon was started outside a login session (a bare cron
  or ssh command): it needs `XDG_RUNTIME_DIR`, or logind's `/run/user/<uid>`.
- **No face on the desktop** — check that the plugin is enabled
  (`omarchy plugin list`), then read the shell log with
  `qs log -p "$(omarchy shell --config 2>/dev/null || echo /usr/share/omarchy/shell)" --tail 100`.
- **QML edits do not show up** — a QML change needs a full shell restart, not
  a rescan. From a checkout, `mise run install` does it.
- **No voice** — check `omikomorebi-ctl status` for the provider and mutes;
  `omikomorebi-ctl voice doctor` reports each engine's assets. piper needs a
  working install and a voice file, Kokoro and Pocket need
  `omikomorebi-wire voice setup` / `voice pocket setup`. **Settings → Voice**
  lists the `.onnx` voices in `~/.local/share/piper/voices` and the pinned
  Pocket catalog, says so when an engine is not installed, and hides those
  voice rows while Voice is off. “Speak replies” can be turned on first; then
  the off/piper/kokoro/pocket buttons all become available.
- **No agent** — pick one in **Settings → Agent**. With no agent and no
  OpenAI-compatible endpoint, Omi stays a silent pet.
- **Claude answers slowly** — each turn is a fresh `claude -p`, and it runs
  your own Claude Code `SessionStart`/`SessionEnd` hooks (`~/.claude/settings.json`
  and plugins) like any session, waiting for them before it answers. A hook
  that syncs or reaches the network adds its time to every Omi reply; with no
  hooks a short turn takes a second or two.
- **A resize cursor (and a drag that resizes a window) over Omi's cards** —
  Hyprland's `general:resize_on_border` grabs the pointer within
  `general:extend_border_grab_area` of a window's edge, and the grab takes
  the press before any layer surface: a card drawn across a window border
  cannot receive those pixels, so it shows the resize arrow and is not
  clickable there. It is the compositor, not the plugin. Move Omi away from
  the border, or set `general:resize_on_border = false` (you lose border
  dragging) or `general:extend_border_grab_area = 0`.
- **Listening does nothing** — voxtype must be installed and working; the
  settings card's microphone button opens voxtype's own config. If the daemon
  holds the microphone but hears nothing, it logs `the microphone is silent`:
  that is the device (a hardware mute switch, a raised boom, or the wrong
  default source), not the plugin. `pactl list short sources` shows the active
  one, and `listen.source` pins it when the default is wrong.
- **Push to talk does nothing** — check `omikomorebi-ctl ptt status` (mode and
  key) and `hyprctl binds | grep 'Omi: talk'` (the runtime press/release bind).
  A foreign bind on the same key *and* modifier mask wins, and a press while
  Omi is thinking or speaking is refused by design.
- **A stale character after an update** — restart the daemon and the shell
  (`mise run install` from a checkout). If you edited a pack, regenerate the
  bundle with `mise run vendor:avatars:build` first.

