# Ghostmi

Ghostmi is the default character: an original terminal ghost for the
`omi-kit` v1 format.

- **Design:** one solid 10-unit sheet — a rounded cowl, a wide body, and a
  three-lobed wavy hem. The face is cut out of the ink with the kit's `hole`
  role: the `>_` prompt the Ghostty mascot wears, plus a small set of
  expression cutouts. The silhouette and prompt face are inspired by that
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
  and `success`. On this knockout body it is a cutout, not an ink shape; it
  always blinks (a subtle opacity dip).
- **The hem shimmers:** the three rounded lobes keep their shape — rows
  280-310 are solid and still — and only the two tip rows carry the
  `tentacle` animation: small horizontal and vertical jitter with a fade,
  each cell on its own delay, so the very tips ripple like the old Ghostmi
  hem without breaking the scallop.
- **Spin and twirl:** two turns, on different triggers. The `spin` mode
  squashes the whole sheet horizontally to an edge and opens it again — the
  squash turn, in kit frames, with the face folding away as the body goes
  edge-on; a still click on the hem (`anchors.spin`) plays it by hand, and it
  stays selectable in the animation list. The pack's occasional `turn` is the
  **2-D twirl**: the whole item rotates once in 1.2 s (about every 24 s,
  outside sleep and while not grabbed). It is deliberately not in the idle
  mood pool, so the squash only plays when asked for.
- **Gaze:** the `hole` face pieces are the gaze roles, so the cutouts follow
  the pointer; the solid body stays put.
- **Thinking:** a ring of dots around the body with a gap above the head; one
  bright dot runs around. `thinking-dots` uses the same face.
- **Working:** jumps and throws Omi-style sparks from the bottom corners.
- **Confused:** a large question mark cut out of the inner face, centered both
  ways, with no eyes or mouth; only the dot pulses.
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
