# vendor/avatars — the character packs

A character is an `omi-kit` v1 data file (`kit.json`) plus this project's
metadata (`app.json`). The same official reference player
(`vendor/avatars/lib/omi.js`) draws every pack.

```
index.json   installed packs, names, licenses, and the default
kits.js      generated bundle the QML reads (do not edit)
lib/omi.js   the official reference player (MIT, pinned)
omi/         the default, official Omarchy mascot, unmodified + SOURCE.md/LICENSE
ghostmi/     the original MIT character
```

`app.json` is ours, not the kit's:

- `state_faces`: daemon state → mode id.
- `idle_moods`: activity level → mode ids (cumulative).
- `anchors`: `eyeLeft`, `eyeRight`, `mouth` for the drawn effects, plus an
  optional `spin` box for an on-demand turn (Ghostmi's hem).
- `capabilities.motion_styles`: `full` (may deform) or `position` (springs
  only; Omi).

To add a pack:

1. Author an `omi-kit` v1 `kit.json` (rectangles, one colour). A kit may list
   a `hole` role: those rectangles are cut out of the ink instead of filled
   (`Paint.js` maps the role, the canvas erases them, the preview masks them).
   Ghostmi uses this for its face on a solid silhouette.
2. Write its `app.json` and `LICENSE`.
3. Add it to `index.json`.
4. Run `node tools/avatars/build.js` and `node tools/avatars/check.js`.

Do not edit `kits.js` by hand. `mise run vendor:avatars:build` regenerates it; `mise run
check-avatars` validates every pack, the bundle, and the official conformance.
