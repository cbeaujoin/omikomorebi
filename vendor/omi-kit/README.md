# vendor/omi-kit/ — the Omi kit

Omi, the Omarchy mascot, is by Taha Hossein Nejad.

| File | What |
| --- | --- |
| `omi.json` | The kit's authoring data: one shared frame silhouette, the 32 face designs, the animation library, the idle mood table, and the state→face bindings. |
| `omi.js` | The kit's reference player. It runs under Qt's QML JS engine — `qml/plugins/omi/OmiAvatar.qml` is the wrapper. The player no longer version-checks the kit, since the kit is un-versioned. |
| `omi-kit.js` | The generated QML-importable runtime: `omi.json` with the shared frame expanded into each face (`node tools/build-kit.js`). Do not edit by hand. |
| `conformance.json` | The kit's own expected rects, used by `tools/check-kit.js`. |

## The top structure of `omi.json`

`omi.json` is the single source of truth for the kit. It has eleven top-level
keys, in this order:

| Key | What it holds |
| --- | --- |
| `doc` | The kit's metadata: name, author credit, player, units. |
| `grid` | The authoring cell / render-time snap (20 px). |
| `view` | The box a host shows by default (`[x, y, w, h]`). |
| `parts` | The vocabulary of Omi's parts. |
| `morph` | How any face becomes any other. |
| `gaze` | How the eyes follow `look()`. |
| `base` | The shared 13-piece frame silhouette. |
| `animations` | The named keyframe tracks. |
| `faces` | The 32 face designs, in gallery order. |
| `idle_moods` | The idle_activity layer's level → moods table. |
| `state_faces` | The daemon state → face bindings. |

### Which layer owns what

The kit is the `animation_library` layer. Two of the display layers need data
from it; the other three never touch the kit.

| Layer | Where it lives | Who reads it |
| --- | --- | --- |
| `position_modes` | daemon + config | the daemon |
| `animation_library` | `faces` + `animations` (and the rendering data) | the player, the QML, the daemon (`hold`) |
| `idle_activity` | `idle_moods` | the daemon (`activity.py`) |
| `motion_profile` | daemon + config | the daemon |
| `motion_style` | daemon + config + QML | the daemon, the QML |

### `doc`

Metadata only: the kit's name, the author credit, the player line, and the
units. No player reads it; `tools/kit-runtime.js` drops it from the runtime.

### `grid`

One integer, `20`. It is the authoring cell and the player's render-time snap,
not a unit the pieces have to share: the face pieces use 5 and 10 px offsets
freely. At draw time the player keeps each grid cell a whole number of device
pixels when it can (the `even` option), so every bar keeps the same thickness;
the morph planner also cuts pieces on grid lines when they touch the logo.
`draw()` reads `kit.grid`; the cell cutter is written for 20.

### `view`

`[x, y, w, h]` in the kit's coordinates: the box a host shows by default. The
kit's is `[-70, -70, 440, 440]` — the 300×300 body plus room for the pieces
that overhang it. The player fits that box into the canvas, centered; a host
can pass its own `view` to show another box.

### `parts`

The ordered vocabulary of Omi's parts: `frame`, `eye`, `brow`, `mouth`,
`tear`, `extra`. Every piece names one. The player keys on it: the morph
planner never pairs a `frame` with a face piece and makes any other
cross-part pairing pay `morph.partPenalty`; `gaze.parts` names the parts that
follow `look()`. The face pieces `eye`, `brow`, `mouth` and `tear` are the
"face set" the planner knows; `extra` is everything else (dots, debris,
bursts…). This is a different sense of "face" from `faces`: those are whole
designs, these are the pieces that make the expression.

### `morph`

How any face becomes any other. `duration` (0.62 s) is one piece's travel;
`stagger` (0.22 s) spreads the starts by distance from `center` (`[150, 140]`,
the face's middle, in kit pixels); `ease` is the cubic-bezier the travel
follows. `splitReach` (140 px) decides what happens to a piece with no
partner: within it, a new piece splits off the nearest existing one and a
vanishing piece slides into its nearest neighbour; beyond it, a new piece
pops from its own center and an old one shrinks away. `partPenalty` (100) is
how many pixels of distance a cross-part pairing costs the planner.

### `gaze`

The eyes' look, independent of the face. `reach` (`[30, 30]` px) is how far
an eye moves at full tilt, `duration` (0.35 s) and `ease` are the turn, and
`parts` (`["eye"]`) names the pieces that follow `look(dx, dy)`. `inside`
(`[60, 60, 180, 180]`) is the box the moved eyes stay in, so a look never
pushes an eye off the face. `gaze` itself is optional: a kit without it makes
`look()` a no-op.

### `base`

`base.pieces` — the shared 13-piece frame silhouette, written once in a
300×300 box at the origin. Every face inherits it unless it declares its own
`frame` (13 of the 32 do: the sweeping `thinking` frame, the
`download`/`upload` perimeters, the breathing `sleeping`, the bursting
`success`, …). `tools/build-kit.js` prefixes `(face.frame ?? base.pieces)` to
each face's own pieces in the runtime, so the authoring file keeps the shared
frame only here.

### `animations`

The named keyframe tracks, 39 of them. Each track has a `duration` in
seconds; an optional `rest` — the still time between passes (the wait between
blinks or waves); an `ease` (cubic-bezier control points, or `"steps"`); an
optional `body: true` for whole-body tracks, which move and scale every piece
around the face's `bounds` center and can be dropped with the player's
`bodyMotion` option; an optional `vars` list naming the per-piece values a key
may use; and `keys`, a list of `[fraction, {tx, ty, sx, sy, op}]` — translate
x/y, scale x/y, and opacity. A channel a key does not mention keeps its rest
value, and a key value may be `["mx", 1]`: the piece's own `mx` times 1.

These tracks are the player's building blocks, not the things the daemon can
select. The daemon selects a face from `faces`; the face's pieces name the
tracks that animate them.

### `faces`

The 32 face designs, in gallery order. Every entry carries:

- `id` — the name the daemon and the protocol use; `name` — the display name;
  `label` — what a screen reader says ("Omi is thinking").
- `group` — the gallery tab: `Core`, `State faces`, `System states`,
  `Notifications`, `Emotions`, `Actions`, `Requests`. Every face has one.
  `Core` holds the originals (`logo`, `omi`); `State faces` the daemon
  statuses (and `thinking`'s variant); `System states` the system activity
  no status binds; `Notifications` the mail and message reactions; `Emotions`
  the expressive set; `Actions` the physical ones (`peek`, `tiling`);
  `Requests` the ones waiting on you (`sudo`). The About picker also lists
  Omi's two avatar-drawn effects — the settings wheel and the mute face —
  under `State faces`; they are not kit faces.
- `kind` — `state` or `reaction`. A `state` face stays until the next change;
  a `reaction` is shown briefly after its morph lands and carries a `hold`.
  This is the player's display semantics, not the daemon state machine: a
  face with `kind: "state"` (for example `download`) is not necessarily a
  state face — see `state_faces`.
- `family` — optional; ties the variants that share a pose (`thinking` with
  `thinking-dots`, `sad` with `crying`, `download`/`upload` with their
  falling/rising frames). Descriptive: the player ignores it.
- `bounds` — `[x, y, w, h]`, the box the body animation scales and moves
  around. Faces whose body overflows the 300×300 frame grow it — `sleeping`
  uses `[0, -50, 370, 350]`, `upload` `[0, -80, 300, 380]`.
- `anim` — optional; the body animation's name.
- `hold` — optional; a reaction's time on screen in seconds
  (`success` 1.2, `love` 2.0, …).
- `clip` — optional; a moving window (`x`, `y`, `w`, `h`, `anim`). Only
  `peek` uses one.
- `pieces` — the non-frame pieces in draw order, each `{x, y, w, h, part}`
  with optional `anim`, `delay` and `duration` overrides, `opacity`, `clip`
  (drawn through the window), and the per-piece animation values `dx`/`dy`
  and `mx`/`my`.
- `frame` — optional; the face's own silhouette, only where it differs from
  `base` (same shape as `base.pieces`).

Coordinates are pixels throughout. A face says nothing about *when* it plays;
that is `idle_moods` and the daemon's state machine.

### `idle_moods`

The `idle_activity` layer's table: which moods each level adds, calmest
first.

```json
"idle_moods": {
  "calm":     ["thinking-dots", "wink", "shy", "peek"],
  "balanced": ["download", "upload", "working", "success",
               "confused", "skeptical", "sad", "laughing", "love"],
  "lively":   ["download-falling", "upload-rising", "low-battery", "excited",
               "crying", "angry", "sudo", "party", "tiling", "mind-blown"]
}
```

The lists are additive: each mood appears once, at the level where it first
appears, and the daemon reads the level's list plus every lower level's
(calm 4, balanced 13, lively 23). Adding a mood is one line in one list;
removing it is deleting the id. A face in `faces` but in no list never
rotates — it stays available to the About picker and to explicit reactions.
State faces are never listed here.

### `state_faces`

The daemon state → face bindings. The QML reads it to answer `status` with a
face; the daemon ignores it (its own state vocabulary is `schema.STATES`).

```json
"state_faces": {
  "offline": "logo",
  "idle": "omi",
  "listening": "listening",
  "transcribing": "typing",
  "thinking": "thinking",
  "speaking": "omi",
  "sleeping": "sleeping",
  "error": "warning"
}
```

The keys are the daemon's eight states. A face may answer more than one
state (`omi` answers both `idle` and `speaking`), and the values are face
ids. The daemon state vocabulary and the kit's bound faces now come from one
table, so adding a state face is one line here rather than an edit in
`activity.py` and `Animations.js`.

## The runtime and the tools

`tools/build-kit.js` expands the shared frame into each face and writes
`omi-kit.js`. The runtime keeps `faces` (with the pieces expanded) and
`state_faces`; it drops `doc` (authoring metadata) and `idle_moods` (the
idle_activity layer's table, which only the daemon reads). `omi.js` reads the
expanded faces; `tools/check-kit.js` checks the player against
`conformance.json` and validates the kit's cross-references (every mood and
state face names a face, no state face is an idle mood, no mood is listed
twice).

Nothing here is drawn by hand and nothing is baked into a texture: the QML
player reads the kit, and every frame is a list of rects filled in one Canvas
in the host accent color. Regenerate the QML-importable data with
`tools/build-kit.js`.

This is the only copy of the kit in the repository: the QML code imports it
from here (`../../../vendor/omi-kit/…`), and no second `omi.js` lives under
`qml/`.
