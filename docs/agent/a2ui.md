# A2UI in the chat

The chat can draw an answer's optional controls: a choice of a few options, a
small form, a checklist, a card. The text is still the answer; the controls are
a shortcut that closes a loop without another typing turn.

This note is the design record: what runs, what was measured on this machine,
and what the renderer deliberately does not do.

## The flow

```
agent answer (one JSON object)
  { "detail": …, "bubble": …, "say": …, "ui": [ …A2UI messages… ] }
        │
        │  OpenCode session text  /  headless agent stdout
        ▼
agent/agentchat.py   contract.envelope() → the `ui` array (shape-checked, capped)
        │                             dropped entirely when chat.a2ui is off
        ▼
chat transcript row { role, text, raw, ui: [...] }
        │  the existing `chat` reply, no new socket verb
        ▼
ChatCard.qml  delegate → A2uiSurface.qml
        │
        ▼
A2uiEngine.js → A2uiNode.qml → the panel's own widgets
```

There is no new transport. The chat reply already carries arbitrary keys; the
surface rides in it. The agent's `detail` stays the message text, so the
transcript, the speech bubble, the voice read-out and every other consumer keep
working untouched — including with the feature off.

## What is vendored, and why not a renderer

`vendor/a2ui/a2ui.js` is `@a2ui/web_core` 0.15.0 (protocol + state + binding +
validation) plus its v1.0 basic catalog, bundled for Qt's JavaScript engine. See
[`vendor/a2ui/README.md`](../../vendor/a2ui/README.md) for the build.

The library's *renderers* are React, Lit, Angular, Flutter, SwiftUI and Jetpack
Compose. None of them has a Qt host, and the one family that could be bridged —
the web renderers, through QtWebEngine — is not usable here: **instantiating
`WebEngineView` inside quickshell aborts the shell process** with

```
FATAL: Argument list is empty, the program name is not passed to
QCoreApplication. base::CommandLine cannot be properly initialized.
```

Measured on Qt 6.12 / quickshell 0.3.2: `import QtWebEngine` alone is fine;
the first `WebEngineView` is fatal. So the adapter in `qml/plugins/cards/` is
this project's own native renderer, and the vendored core is what makes it
small — the renderer only maps resolved nodes to widgets.

## What Qt's engine does not have (measured)

Two facts shaped the build, both verified by the conformance test:

- **No `globalThis`.** Not "defined but empty" — absent. The library and its
  dependencies use it, so the prelude aliases `this`.
- **No `\p{…}` regex property escapes.** UAX-31 identifier checks and emoji
  splitting build `RegExp` objects at module load, which throw
  `SyntaxError: Invalid regular expression` and abort the module. They are
  patched to ASCII ranges.
- Also missing: `Object.hasOwn`, `Object.fromEntries`, `Object.entries`,
  `Object.values`, `Array.prototype.flat`/`flatMap`, `String.prototype.matchAll`.
  A missing built-in inside a module initializer fails silently — the module
  "loads" with classes left `undefined` — which is why the prelude is
  load-bearing and why the conformance test runs in QML rather than Node.

## The surface contract

- One `ui` array per answer: `createSurface` first, then `updateComponents`
  (and optionally `updateDataModel`), `version: "1.0"`.
- `catalogId` is the published v1.0 basic catalog, embedded in the bundle.
- Components drawn natively: `Column`, `Row`, `List`, `Card`, `Text`, `Button`,
  `TextField`, `CheckBox`, `Slider`, `ChoicePicker`, `Divider`, `Image`,
  `Icon`. Anything else resolves and keeps its slot as a quiet placeholder, so a
  newer agent cannot break an older panel.
- Bindings are `{"@path": "/name"}`, seeded by `createSurface.dataModel`;
  `ChildList` templates expand per array item.
- A control's `action` is an `event`; pressing it sends
  `[ui] <name> <context json>` back as a normal chat turn. The context is what
  the action's own `context` map names — `{"choice": {"@path": "/choice"}}` —
  so the agent decides which fields travel and nothing else leaves the
  surface.

## Bounds and failure

- `chat.a2ui` (Settings → Agent → *draw controls*, default **off**). Off, the
  daemon neither forwards nor stores the block.
- `MAX_UI` = 20 kB of serialized envelopes per message; a bigger block is
  dropped with a log line and the text stands alone.
- Validation happens twice: the daemon checks the shape, the renderer validates
  against the catalog. A malformed component throws a typed error, the surface
  reports "this answer's controls could not be drawn", and the markdown body is
  still shown. One bad surface can never take the panel with it.
- Nothing executable crosses the boundary: the agent sends layout data, the
  catalog decides what exists, and only components with a QML mapping are
  drawn.

## Renderer notes (the traps)

Two QML behaviours shaped `A2uiNode.qml`, and both cost a debugging round:

- **A node kept in a `var` property is copied by value** when a delegate or an
  inline `Component` reads it. Its `props` signal does not survive the copy, so
  `Engine.read(node, …)` silently returns `""` and a Button loses its child.
  Everything is addressed by `instanceId` (a string) and the node objects stay
  in one map inside `A2uiEngine.js`.
- **A Loader with an explicit `height` resizes its item to that height**, which
  overrides the node's own `height: implicitHeight` and freezes it at whatever
  the placeholder measured. The child Loaders therefore set no height and adopt
  the item's implicit size.
- Containers cannot use `Column`/`Row`: children arrive through Loaders, so
  their height is 0 at creation and real a turn later, and a positioner keeps
  its first-pass positions. One `relayout()` function positions them by hand and
  re-runs on every child height change; the conformance test asserts the order.

## Deliberate limits

- **No live updates.** The chat has no streaming into a surface; a surface is
  resolved once and redrawn on the user's own edits (`revision`). Agents that
  wanted to stream would need a new path from the daemon to the panel.
- **No client functions, no markdown directives, no theme payload.** The
  adapter ignores `align`/`justify`/`weight`, draws `Icon` as its name, and does
  not implement `Modal`, `Tabs`, `Video`, `AudioPlayer` or `DateTimeInput` —
  placeholders instead.
- The bundle is ~617 kB and parses once per engine; each `A2uiSurface` is built
  from the same cached `Catalog`, so the per-message cost is only the surface.

## Where it is

- `vendor/a2ui/a2ui.js` — the vendored core (generated).
- `agent/tools/a2ui/` — build, patches, prelude, conformance.
- `qml/plugins/cards/A2uiSurface.qml`, `A2uiNode.qml`, `A2uiEngine.js` — the
  renderer.
- `daemon/omikomorebi/agent/agentchat.py` — `ui_enabled`, `_ui_payload`, and the
  transcript plumbing.
- `daemon/omikomorebi/agent/instructions.md` — the contract the agent reads.
