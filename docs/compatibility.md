# Omarchy compatibility

Omikomorebi is a shell plugin, not a standalone app: almost everything it does
goes through an Omarchy surface — the plugin API, the shell's `qs.*` QML, the
agent registry, the native skills, a handful of `omarchy-*` helpers, and
Hyprland's geometry. This page is the register of those surfaces and the record
of what each Omarchy release changed under us.

It exists because a version bump is a migration, not a rebuild: 4.6 moved the
default-agent roster out of the menu, renamed the native skills, retired two
agents and stopped `omarchy shell --config` printing the shell tree. Every one
of those was found by testing, in the middle of a release. The next bump should
find them here instead.

## What "supported" means

- **Feature detection, never a version gate.** `omarchy version` does print the
  installed release (`4.6.0-1` — note the subcommand, not a `--version` flag),
  but the plugin does not branch on it: a partial upgrade can leave a 4.6 shell
  beside a 4.5 helper, and the differences that bite us are features (a menu
  section, a script, a skill id), not numbers. Every surface below is probed:
  the menu's agent rows when they are there, the `omarchy-default-agent`
  catalogue when they are not, the installed skills tree when it exists, a
  curated roster when it does not. The version is recorded in each history
  section, so a report can be placed.
- **The current Omarchy and the two before it.** Today that is 4.6 and 4.5
  (4.4 predates the plugin). When 4.7 is adopted, 4.5 keeps its detection path
  for one more release and 4.4 is not a target; when 4.8 is adopted, 4.5 goes
  and the history section says so.
- **Degrade visibly.** A surface we cannot find switches one feature off with a
  note the user can see — an agent with no headless mode is greyed in Settings,
  a missing MCP install is explained on the card, a missing notification helper
  leaves the bubble. Never a crash, and never a silent lie about what works.
- **The gate runs on the version in the table below.** The `qmllint` baseline in
  `tools/qml/qmllint-baseline.json` is measured on that shell tree: a new
  warning is a regression, and a baseline regenerated on an older tree is not
  comparable.

| Built against | `omarchy version` | Shell tree / QML | Hyprland | Notes |
| --- | --- | --- | --- | --- |
| **Omarchy 4.6** (current) | `4.6.0-1` | `qs.Commons`, `qs.Ui` and Quickshell as shipped in 4.6 | 0.57, Lua config | the gate and the baseline are measured here |
| Omarchy 4.5 | `4.5.x` (untested here) | same namespaces | pre-Lua config | supported by detection; not a gate target |

## The register

Every row is something the plugin reads or calls. `Where` is the owner; `If it
changes` is what the code does today, which is the contract a bump has to keep.

### Plugin packaging and the plugin CLI

- **What:** `manifest.json` (`schemaVersion` 1, `kinds` overlay and bar-widget,
  `keepLoaded`, `entryPoints`, `barWidget.defaults`/`schema`), the plugin folder
  `~/.config/omarchy/plugins/<id>`, `omarchy plugin add|update|remove|remove
  list --json|validate|enable|disable`.
- **Where:** `manifest.json`, `daemon/omikomorebi/setup/wire.py`,
  `daemon/omikomorebi/agent/skills.py` (`omarchy plugin list --json` decides
  whether Mocchi is enabled), `bin/omikomorebi-wire`.
- **If it changes:** `omarchy plugin validate` is part of the gate, so a manifest
  the shell rejects fails the suite before a release. An unparseable
  `plugin list --json` only makes a note less precise.
- **Covered by:** the gate, and the live pass (install, update, remove).

### The shell's QML and the shell process

- **What:** `import qs.Commons` (`Commons.Color`, `Commons.Style.fontPx`),
  `import qs.Ui`, `Quickshell`, `Quickshell.Io`, `Quickshell.Wayland` (the
  overlay is a `WlrLayershell`) and `Quickshell.Hyprland`.
- **Where:** `Overlay.qml`, `BarWidget.qml`, `qml/plugins/`.
- **The approval boundary:** polkit, not the socket. The plugin ships an
  action file (`polkit/io.github.cbeaujoin.omikomorebi.approve.policy`) that the
  user installs root-owned, and the daemon asks
  `org.freedesktop.PolicyKit1.Authority.CheckAuthorization` through `gdbus`
  (`gdbus` is glib2, present on Omarchy). It needs an authentication agent in
  the session: Omarchy 4.6 ships none (`hyprpolkitagent` and `polkit-gnome` are
  in `extra`). A release that changes the polkit D-Bus API, the action format,
  or Omarchy's choice of agent would refuse every allow with the reason on the
  card — a loud, safe failure, and the first thing to check on a new Omarchy.
- **If it changes:** a namespace that no longer resolves fails the whole QML
  document at load, which the gate treats as a hard failure (it never baselines
  "Could not find property"); at runtime the overlay would not create its layer
  surface at all.
- **Covered by:** `mise run qml:lint` against the 4.6 baseline, and
  `tests/test_peer.py` for the process check.

### The agent registry

- **What:** `omarchy-default-agent` (its `which`, its script, the default it
  prints), the menu's `setup.default.agent.*` rows in
  `/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc` merged with
  `~/.config/omarchy/extensions/omarchy-menu.jsonc`, and the retired ids.
- **Where:** `daemon/omikomorebi/agent/agents.py`.
- **If it changes:** 4.6 is the worked example — the menu section went away and
  `omarchy-default-agent`'s own catalogue became the roster, with
  `commandcode` and `kiro-cli` retired. An agent Omarchy adds later appears
  without a plugin release; one it retires stays listed with a note. An agent
  the daemon cannot drive is greyed rather than offered.
- **Covered by:** `tests/test_agents.py` (the menu roster and our table must
  agree), `tests/test_commands.py`, the live pass.

### The native skills and the terminal helpers

- **What:** `/usr/share/omarchy/default/agents/skills/*/SKILL.md`,
  `omarchy-launch-floating-terminal-with-presentation`, and the
  `omarchy-agent` launcher (`/usr/bin/omarchy-agent`): the chat's hand-offs
  run it directly, and its `resume_supported` labels are the authority on
  which agents may take `--session`.
- **Where:** `daemon/omikomorebi/agent/skills.py`, `commands.py`, and
  `daemon/omikomorebi/agent/agents.py` (`RESUME_SUPPORTED` mirrors the
  launcher's labels exactly).
- **If it changes:** 4.6 took the roster from three (`omarchy`,
  `diagnose-crash`, `omarchy-app`) to seven `omarchy-*` ids. The roster is
  discovered from the tree, and a missing tree falls back to the 4.6 names, so a
  new skill shows up on its own and a plugin release is only needed for labels.
  A launcher that marks a different set of agents resumable needs the table in
  `agents.py` updated in the same release.
- **Covered by:** `tests/test_skills.py` (discovery and the fallback),
  `tests/test_agents.py` (the resume table matches the live launcher's
  `resume_supported=true` labels).

### The installers and the notification helper

- **What:** `omarchy install dictation voxtype`, `omarchy install app …`,
  `omarchy-voxtype-config`, `omarchy-notification-send`, and — for the dev
  gate only — `omarchy shell --config`.
- **Where:** `Overlay.qml` (the Settings rows), `daemon/omikomorebi/notify.py`,
  `daemon/omikomorebi/setup/wire.py`, `mise.toml`.
- **If it changes:** each call is guarded by `shutil.which` or a try: the row
  says the helper is missing instead of pretending to install, and the
  notification path falls back to the bubble. 4.6's `omarchy shell --config`
  stopped printing the tree, and the gate now derives it from the installed
  location instead.
- **Covered by:** the gate (the shell tree), the live pass (each installer).

### Hyprland

- **What:** the request socket and the `hyprctl -j` fallback (`monitors`,
  `clients`, `cursorpos`), logical monitor sizes, reserved zones, and — for the
  optional push-to-talk binding — the Lua config (`hl.monitor`,
  `hl.dsp.focus`, run through `hyprctl eval`).
- **Where:** `daemon/omikomorebi/desktop/hyprland.py`,
  `integrations/hyprland/bindings.lua`.
- **If it changes:** geometry is read live at most four times a second and never
  cached across a reload; an output that disappears re-places the character.
  The bindings snippet is host-owned and never installed by the plugin, so a
  config syntax change never breaks the daemon.
- **Covered by:** `tests/test_desktop.py` (with the geometry monkeypatched),
  and the live pass.

### The environment

- **What:** `OMARCHY_PATH`, defaulting to `/usr/share/omarchy`, for the skills
  tree and the menu file.
- **Where:** `daemon/omikomorebi/agent/agents.py`, `skills.py`.
- **If it changes:** an unset or moved tree only disables discovery; the
  curated fallbacks take over.
- **Covered by:** the daemon tests (the sandbox sets its own tree).

## Version history

### Omarchy 4.6 — adopted with 1.1.0

**Version.** `omarchy version` → `4.6.0-1`.

**Changed upstream.** The menu lost `setup.default.agent.*`;
`omarchy-default-agent` became the only place pairing an agent id with the label
Omarchy shows; `commandcode` and `kiro-cli` were retired; the native skills went
from three to seven with new names; `omarchy shell --config` stopped printing
the shell tree; Hyprland moved to a Lua configuration where `hyprctl keyword` no
longer applies settings.

**What we changed.** The agent roster falls back to `omarchy-default-agent` when
the menu carries no rows, `INTERACTIVE_ONLY` learned the retired ids, the skills
roster and its fallback were refreshed, the `qmllint` baseline was measured on
4.6, the dev gate derives the shell tree instead of parsing
`omarchy shell --config`, and the push-to-talk snippet was written for Lua.

**Covered now by.** `tests/test_agents.py`, `tests/test_skills.py`, the
`qmllint` baseline, and the live pass over agents, skills, the bar widget and
the menu.

### Omarchy 4.5 — the release 1.0.x shipped against

**Version.** `4.5.x` (reconstructed from the 4.5-era code paths below; not
available to test on this machine).

**What it looked like.** The agent roster came from the menu's
`setup.default.agent.*` rows; the native skills were the trio `omarchy`,
`diagnose-crash`, `omarchy-app`.

**What we changed when 4.6 landed.** Nothing about 4.5 was removed: the menu
rows are still read first when they exist, the curated skills fallback covers a
3-skill tree, and a 4.5 machine runs this plugin with the same code paths.
4.5 is the older half of the support window.

### Adopting the next Omarchy

1. Record `omarchy version` (and the Hyprland version) for the new release,
   and read its notes for what touched the surfaces above.
2. Run `mise run check` on the new shell tree. Regenerate
   `tools/qml/qmllint-baseline.json` **on that tree** if the known warnings
   moved, and treat a new warning as a regression, not a baseline entry.
3. Diff the surfaces against the register: `omarchy commands --all`, the menu
   file, `omarchy-default-agent`, `/usr/share/omarchy/default/agents/skills`,
   `hyprctl -j monitors`.
4. Update the register rows and add a dated **Version history** section: what
   changed upstream, what we changed, what covers it now.
5. Decide the window: the new release and the two before it stay supported;
   delete the oldest detection path and say so in the section.
6. Live pass: bar widget, overlay menu, agents (default adopted, retired agents
   greyed, an unknown one listed), skills rows, voice installers,
   notifications, the terminal launcher, and the permission card.
7. Note it in `CHANGELOG.md` under the release that carries the bump.

## Why not a version gate

`omarchy version` does report the installed release (`4.6.0-1` on this machine),
so the plugin could read it. It still would not answer the question: the
differences that break us move between releases that keep the same version
number, a partial upgrade can pair a 4.6 shell with a 4.5 helper, and a bumped
patch release says nothing about whether a menu section, a script or a skill id
is still there. Probing is what lets 4.5 and 4.6 run the same code, and it is
what makes the fallbacks in the register honest. The version is print-only: the
history section of each release records it, the About card prints it beside the
plugin version, the **open an issue** link pre-fills both, and the agent's own
instructions name the release — so a report says which machine it came from
without asking.
