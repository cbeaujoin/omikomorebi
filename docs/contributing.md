# Contributing

Pull requests are welcome. Start with [AGENTS.md](../AGENTS.md): it is the working
contract for the repository, especially the "no runtime dependency in the
daemon", "tests never touch the live machine", and "generated data is rebuilt,
never hand-edited" rules.


## Tests and the gate

`daemon/tests/` covers the daemon: unit tests for the mute composition (both
sleep/media orders), the sleep/wake state machine, the ctl verb table, config
merging and the old-key migration, the contract gate, the installed character
packs, the ear's RMS and VAD, the placement pins, the roaming dwells, the
activity levels, plus socket-level integration tests against a real in-process
daemon. Every test is sandboxed away from the live config, state, and desktop.

The development environment is [mise](https://mise.jdx.dev/): `mise trust`
once on a fresh checkout, then `mise run setup` builds the dev venv from
`daemon/requirements.in` — it lives outside the plugin root, because the
gate rejects symlinks in a plugin folder and a venv is nothing but symlinks —
and `mise run test` runs the suite in it. The daemon itself is stdlib-only,
so the venv holds just the dev toolchain.

`mise run check` runs everything: the test suite, the marketplace gate
(`omarchy plugin validate` plus Qt 6's `qmllint` over every QML file and the
JS libraries), the avatar checks (the generated data, every pack's structure,
the official Omi conformance, and the Ghostmi conformance), the settings
index, and the size and speech-bubble checks. `mise run voice:wake:train` is separate on purpose: it creates a 3.12
torch venv, downloads ~1 GB of training data and takes about half an hour on
CPU. See [AGENTS.md](../AGENTS.md) for the full development loop.


## Add a feature with a PR

1. Open an issue first if the change affects a config key, a ctl verb, a
   voice provider, a character pack, or the settings/wizard UI.
2. Keep one change per PR.
3. Add a sandboxed test for the new behaviour.
4. Run:

   ```sh
   mise run check
   ```

5. For QML, manifest or pack changes, say what you verified with
   `mise run install` and a shell restart.

## Review with your own agent

You can use your agent to review a diff before opening or merging a PR. Useful
review prompts:

- **Security:** "Review this as an Omarchy plugin that runs unsandboxed as the
  user. Look for sudo/pkexec, unpinned downloads, remote code execution,
  unsafe config writes, and anything that touches files outside the plugin's
  documented paths."
- **Architecture:** "Check that this change respects the daemon/QML/data split,
  keeps heavy engines in workers, and does not add a second copy of a shared
  mapping, player, or settings table."
- **Resources:** "Find new wakeups, timers, polling, RSS, CPU, or worker
  lifetime costs. Which bench counter would show the regression?"
- **Docs:** "List every README, docs/, AGENTS.md, THIRD_PARTY.md, settings index,
  and About-card line that this change makes stale."

Please turn agent findings into a concrete issue or PR comment with file paths
and evidence, not a wall of generated prose.

## Feedback from real usage

The most useful feedback is boring and specific:

- Omarchy version, shell version, and plugin version.
- What you expected, what happened, and the exact command or click path.
- `journalctl --user -u omikomorebi -n 100` when the daemon is involved.
- `mise run log` when the shell/UI is involved.
- Whether the behaviour survives a daemon restart and a full shell restart.

Security findings should not be posted publicly with exploit details. Use
GitHub's private vulnerability reporting for the repository, or contact the
maintainer privately first.

