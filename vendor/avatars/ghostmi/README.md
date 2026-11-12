# Ghostmi

Ghostmi is the default character: an original terminal ghost for the
`omi-kit` v1 format.

- **Design:** a thin 10-unit outline with a wide rounded head, a tall
  rectangular body, and a dense 10-unit hem that shimmers permanently. The eyes
  are `> |`, centered in the upper half; the diamond mouth sits just below the
  body centre. Everything is an axis-aligned rectangle on the kit's 20-unit grid.
- **License:** MIT (see `LICENSE`). No third-party mascot assets, names, frame
  data, or trademarks were copied.
- **Source:** `tools/avatars/sources/ghostmi.js` is the declarative source.
  `node tools/avatars/build.js` writes `kit.json`, `app.json`, and
  `conformance.json`.
- **Modes:** 20 adapted modes — `logo`, `idle`, `thinking`, `thinking-dots`,
  `working`, `listening`, `typing`, `speaking`, `sleeping`, `warning`,
  `success`, `laughing`, `love`, `wink`, `shy`, `confused`, `sad`, `excited`,
  `party`, `peek`.
- **Mouth:** QML-drawn for idle hover, and permanently in `speaking`, `love`
  and `success`. It always blinks (a subtle opacity dip).
- **Tentacles:** every hem cell carries the `tentacle` animation on its own
  delay, a permanent particle shimmer modelled on the matrix-particle transit.
- **Turn:** the pack sets `capabilities.turn`; the avatar does one full spin
  about every 15 seconds, outside sleep and while not grabbed.
- **Thinking:** a ring of dots around the body with a gap above the head; one
  bright dot runs around. `thinking-dots` uses the same face.
- **Working:** jumps and throws Omi-style sparks from the bottom corners.
- **Confused:** a large question mark filling the inner face, centered both
  ways, with no eyes or mouth.
- **Typing:** the right eye blinks in place; no body movement.
- **Wink:** the right eye starts as the idle bar, squashes into the shut bar,
  and returns; the left eye stays.
- **Peek:** the body ducks/squashes from the top while the bottom hem stays
  put, so the tentacles remain visible and the eyes settle into the lower
  third.
- **Faces without a mouth:** laughing, excited, wink, shy, sad, typing,
  working, thinking, listening, sleeping, warning, confused, peek, party.
- **Mute and Settings:** QML hides the mouth while the mute mark or the
  settings cog replaces the face; the cog also removes the left eye.
- **Motion:** full. Ghostmi may squash, stretch, CRT and glitch; the official
  Omi pack is position-only.

The ghost bob (`m-bob`), the jump (`m-jump`), the peek (`peek`), the happy
bounce (`m-happy`), the wink loop (`winkeye`), the blink (`eye`), the tentacle
shimmer and the dot snake are keyframe animations in the kit; there is no
frame-by-frame ASCII data.
