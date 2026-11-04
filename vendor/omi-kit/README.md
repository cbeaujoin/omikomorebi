# vendor/omi-kit/ — the Omi kit

`omi-kit/` holds Omi itself, exactly as the installer ships it:

| File | What |
| --- | --- |
| `omi.json` | The omi-kit v1 data: every mode, every animation, the morph and gaze settings (the copy from omarchy-iso's install dashboard, omacom/omarchy-iso#292). |
| `omi.js` | The kit's reference player (MIT, see `LICENSE`). It runs unmodified under Qt's QML JS engine — `qml/plugins/omi/OmiAvatar.qml` is the wrapper. |
| `omi-kit.js` | The generated QML-importable copy of `omi.json` (`node tools/build-kit.js`). Do not edit by hand. |
| `conformance.json` | The kit's own expected rects, used by `tools/check-kit.js`. |
| `LICENSE` | The player's MIT license. |

Nothing here is drawn by hand and nothing is baked into a texture: the QML
player reads the kit, and every frame is a list of rects filled in one Canvas
in the host accent color. Regenerate the QML-importable data with
`tools/build-kit.js`; check the player against the kit's data with
`tools/check-kit.js`.

This is the only copy of the kit in the repository: the QML code imports it
from here (`../../../vendor/omi-kit/…`), and no second `omi.js` lives under
`qml/`.
