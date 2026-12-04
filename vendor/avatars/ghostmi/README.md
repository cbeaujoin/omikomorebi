# Ghostmi

Ghostmi is the alternate character (Omi is the default): an original terminal ghost for the
`omi-kit` v1 format.

- **Design (0.27.12):** a hollow outline — the body is one 10-unit wall
  around an empty inside (a rounded cowl, a wide body, a three-lobed wavy
  hem), and a second dimmer contour, the `aura`, sits one cell further out,
  on the same ring the thinking snake runs on. The aura pulses on its own
  2.1 s clock (45 % to 16 % opacity). Both are derived from one
  solid silhouette, so the stepped dome, the scalloped hem and the notch
  between the lobes stay the same shape. The face is ink drawn *inside* the
  hollow: the `>_` prompt the Ghostty mascot wears, plus a small set of
  expression shapes. The silhouette and prompt face are inspired by that
  mascot; the geometry is original (see `THIRD_PARTY.md`).
- **License:** MIT (see `LICENSE`). No third-party mascot assets, frame data,
  or code were copied; the Ghostty name and mascot remain their owners'.
- **Source:** `tools/avatars/sources/ghostmi.js` is the declarative source.
  `node tools/avatars/build.js` writes `kit.json`, `app.json`, and
  `conformance.json`.
- **Modes:** 21 modes — `logo`, `idle`, `thinking`, `thinking-dots`,
  `working`, `listening`, `typing`, `speaking`, `sleeping`, `warning`,
  `success`, `laughing`, `love`, `wink`, `shy`, `confused`, `sad`, `excited`,
  `party`, `peek`, `spin`.
- **Mouth:** QML-drawn for idle hover, and permanently in `speaking`, `love`
  and `success`. Its box sits below the face's centreline (0.27.13). `capabilities.knockout` is `false`, so it is an ink diamond
  inside the hollow (not a cutout); it always blinks (a subtle opacity dip).
- **The official motion (0.27.11):** the idle loop is the mascot's slow
  breath, measured from its own animation frames: about 8 % shorter and a
  hair wider at the bottom of the cycle, centred, with a two-unit float. The
  whole sheet scales at once, so the hem follows the body; there is no
  per-cell effect.
- **Spin:** the `spin` mode squashes the whole sheet horizontally to an edge
  and opens it again — one turn around the vertical axis, in kit frames. It
  is in the balanced idle pool, the pack's occasional `turn` plays the same
  mode (about every 24 s, outside sleep and while not grabbed), and a still
  click on the hem (`anchors.spin`) spins it once by hand. The turn is 0.65 s
  (0.27.13: 1.45 s, 0.27.12: 2.2 s) and rests 0.2 s at each end, so a late
  timer lands in stillness.
- **Gaze:** the `eye` face pieces are the gaze roles, so the ink face follows
  the pointer; the wall and the aura stay put.
- **Thinking:** a ring of dots around the body with a gap above the head; one
  bright dot runs around. `thinking-dots` uses the same face.
- **Working:** jumps and throws Omi-style sparks from the bottom corners.
- **Confused:** a large question mark drawn inside the hollow face, centered
  both ways, with no eyes or mouth; only the dot pulses.
- **Typing:** the chevron stays; the underscore becomes a blinking cursor.
- **Wink:** the chevron stays; the right bar squashes into the shut line and
  returns.
- **Peek:** the body ducks/squashes from the top while the wavy hem stays put,
  so the lobes remain visible and the face settles into the lower third.
- **Faces without a mouth:** laughing, excited, wink, shy, sad, typing,
  working, thinking, listening, sleeping, warning, confused, peek, party, spin.
- **Mute and Settings:** QML hides the mouth while the mute mark or the
  settings cog replaces the face; the cog is a cutout too, and it removes the
  left chevron.
- **Motion:** full. Ghostmi may squash, stretch, CRT and glitch; the official
  Omi pack is position-only.

The bob (`m-bob`), the slow sleep bob (`m-slow`), the jump (`m-jump`), the
peek (`peek`), the happy bounce (`m-happy`), the spin (`spin`), the wink loop
(`winkeye`), the blink (`eye`) and the dot snake are keyframe animations in
the kit; there is no frame-by-frame ASCII data.
