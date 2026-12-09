# Credits

- **Ghostmi**, this project's original character, is released under the MIT
  license. Its solid silhouette and `>_` prompt face are original rectangle
  geometry inspired by the Ghostty mascot (Ghostty is MIT; the mascot is a
  Ghostty trademark). No third-party asset, frame data, or code is included.
- **Omi**, the default character and the Omarchy mascot, is designed by
  [Taha Hossein Nejad](https://github.com/tahayvr) — see the
  [Omi project page](https://taha.gg/projects/design/omi/). The official
  `omi-kit` code is MIT; the Omi design is a derivative of the Omarchy logo and
  keeps its own reservation (see `vendor/avatars/omi/LICENSE`).
- **[Omarchy](https://omarchy.org)** ([omacom/omarchy](https://github.com/omacom/omarchy)):
  the shell, the plugin system, voxtype, the agent registry and the agent
  skills (`omarchy`, `omarchy-contribute`, `omarchy-diagnose-crash` and the
  `omarchy-make-*` builders) the companion builds on.
- **[Pawmpt](https://github.com/qempexe/omarchy-pawmpt)** by
  [qempexe](https://github.com/qempexe): another desktop pal for Omarchy. Its
  feature set — chat actions and stop, approval cards, selection prompts,
  settings search, a popout window, quiet sleep, and eyes that follow the
  pointer — shaped this project's roadmap. No Pawmpt code is vendored here;
  Pawmpt is MIT.
- **[agent-voice](https://github.com/duaneoca/agent-voice)** by
  [duaneoca](https://github.com/duaneoca): another Omarchy voice extension.
  Its mic consent, per-agent permission and measured wake-word work was
  improvement inspiration for this project's voice path. No code is vendored;
  agent-voice is MIT.
- **[Mocchi](https://github.com/signaldirective/mocchi)** by
  [Signal Directive](https://github.com/signaldirective): the **optional**
  desktop triage skill this plugin can link into `~/.agents/skills`, and the
  model for the first-load wiring (symlink, never copy). It is installed from
  your own checkout, never vendored here; MIT. Its triage workflow builds on
  [omarchy-triage](https://github.com/Deoxizn/omarchy-triage) by Deoxizn and
  Omarchy's own `omarchy` skill.
- **[Dragosol](https://github.com/dragosol)** (Dragos Robu) for the ideas and
  the support that shaped the project.

Settings → **About** shows the same list in short form.

The plugin's own code and Ghostmi are MIT — see [LICENSE](../LICENSE) and
[THIRD_PARTY.md](../THIRD_PARTY.md). Omi and its design are Taha Hossein Nejad's
work, vendored with attribution and **not** covered by the MIT license.
