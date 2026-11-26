# The vendored A2UI core

`a2ui.js` is the one file in this folder, and it is **generated**. It is the
protocol/state half of [A2UI](https://a2ui.org) — message validation, the data
model, `@path` binding, `ChildList` templates, actions — plus the v1.0 basic
catalog document the agent composes from.

Nothing here draws. The renderer is `qml/plugins/cards/A2uiSurface.qml` and
`A2uiNode.qml`, written for this plugin: A2UI ships renderers for React, Lit,
Angular, Flutter, SwiftUI and Compose, and none of them can run inside QML.

## Why a build step

QML cannot load an npm package (its imports are paths, not package specifiers),
and `@a2ui/web_core` as published uses syntax and built-ins Qt's JavaScript
engine does not have. So the transform happens once, here, on a pinned version,
and the result is committed. Nothing is fetched at install or at run time.

`agent/tools/a2ui/build.js` does, in order:

1. **esbuild** — bundle `entry.mjs` (the subpath exports this plugin uses, not
   the package root: no v0.8/v0.9 adapters, no RPC) as one IIFE whose global is
   `A2UI`, with the pinned catalog document embedded as a generated module.
2. **Babel** (`preset-env`, targets IE11) — Qt's V4 engine rejects object
   spread, class fields and async/await.
3. **Asserted patches** — three Unicode-property regexes are replaced with
   ASCII ranges (V4 has no `\p{…}` escapes). Each patch records how many matches
   it must find; a release that renames one fails the build instead of quietly
   breaking a surface.
4. **Prelude** — `agent/tools/a2ui/prelude.js` supplies what that engine lacks:
   `globalThis`, `Object.hasOwn/entries/values/fromEntries`,
   `Array.prototype.flat/flatMap`, `String.prototype.matchAll`.
5. **Minify** (whitespace and syntax only — identifiers are kept, because the
   top-level `A2UI` is what QML imports) and a header with the `web_core`
   version and a checksum of the body.

## Updating

```
mise run agent:a2ui:build            # npm ci, rebuild, write vendor/a2ui/a2ui.js
mise run agent:a2ui:verify   # rebuild and diff against what is committed
mise run agent:a2ui:check      # offline: version + body hash, then the QML surface test
```

A typical bump is: change the pin in `agent/tools/a2ui/package.json`, run
`mise run agent:a2ui:build`, then `mise run agent:a2ui:check`, then commit the bundle with the
pin. If the patch list fails, read the new source and update the `PATCHES`
table — that is the alarm working, not a broken build.

`agent/tools/a2ui/conformance.js` is the other half of the alarm: it copies this
bundle into a temp quickshell config and drives createSurface →
updateComponents → `@path` binding → template expansion → field write →
action → malformed payload, all in Qt's own engine. A Node test would prove the
wrong thing, because Node has every built-in Qt lacks.

## Licence

Apache-2.0, copyright © Google LLC and the A2UI contributors. The provenance and
what it means for this repository's own licence is in
[THIRD_PARTY.md](../../THIRD_PARTY.md). Do not edit `a2ui.js` by hand.
