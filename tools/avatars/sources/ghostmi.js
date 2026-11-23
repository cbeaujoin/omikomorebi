// Ghostmi: an original terminal ghost for the omi-kit v1 format.
//
// The silhouette is drawn from Ghostmi's own 10-unit grid: a wide, solid
// body with a rounded cowl, a three-lobed wavy sheet hem, and a face cut out
// of the ink with the `hole` role (the renderer erases those rects with
// destination-out). That is what makes it read as the Ghostty mascot at
// 160-320 px: one solid ghost, not a line drawing, with the `>_` prompt face
// the official mascot wears.
//
// This is clean-room geometry, not a copied asset: no Ghostty image, SVG,
// ASCII frame, or animation data is included. The silhouette and the prompt
// face are inspired by the official mascot (Ghostty is MIT; its mascot is a
// trademark); the spin below is an original orthographic squash around the
// vertical axis, timed for this companion.
//
// This file is a source, not the shipped kit. `tools/avatars/build.js` writes
// vendor/avatars/ghostmi/kit.json, app.json, and conformance.json from it.

const R = (x, y, w, h, role = "frame", extra = {}) =>
  Object.assign({ x, y, w, h, role }, extra);

// A hole is a cutout in the solid body, not ink. The kit names the role, and
// `Paint.js` is the one place that says what a hole means; the QML canvas
// erases it and the preview sheet masks it out.
const H = (x, y, w, h, extra = {}) => R(x, y, w, h, "hole", extra);

// ---------------------------------------------------------------- geometry

// The body is one solid silhouette, one row per 10-unit strip, so the spin can
// squash the whole sheet horizontally: a body animation scales every row about
// the mode's centre, and the rows never open vertical gaps (they stay on their
// own y). The dome is four steps; the hem is three lobes around two cusps.
const BODY = [];
// A hem row can split into 10-unit cells so each cell can carry its own
// `tentacle` phase: the row shimmers cell by cell like the old Ghostmi hem.
function bodyRow(y, runs, anim = "") {
  if (!anim) {
    for (const [x, w] of runs) BODY.push(R(x, y, w, 10));
    return;
  }
  for (const [x, w] of runs) {
    let cell = 0;
    for (let cx = x; cx < x + w; cx += 10) {
      const cw = Math.min(10, x + w - cx);
      const i = Math.round((cx - 20) / 10) + cell;
      BODY.push(R(cx, y, cw, 10, "frame", {
        anim,
        delay: (i % 6) * 0.1,
        mx: i % 2 ? 4 : -4,
        my: i % 3 ? 3 : -3,
      }));
      cell++;
    }
  }
}

bodyRow(30, [[90, 120]]);
bodyRow(40, [[60, 180]]);
bodyRow(50, [[40, 220]]);
bodyRow(60, [[20, 260]]);
for (let y = 70; y <= 250; y += 10) bodyRow(y, [[20, 260]]);
// Hem: full at y=260, then three lobes that narrow toward the bottom. The
// cusps between them are 20 units wide at the top and widen to 60 at the
// bottom, so the edge reads as a scalloped sheet rather than three legs.
bodyRow(260, [[20, 260]]);
bodyRow(270, [[20, 260]]);
// The hem is three rounded blobs; only the bottom cells carry the `tentacle`
// animation, with a small amplitude and no fading, so the tips shimmer like
// the old Ghostmi hem while the silhouette stays a solid rounded scallop.
bodyRow(280, [[20, 88], [118, 52], [180, 82]]);
bodyRow(290, [[22, 82], [120, 46], [184, 76]]);
bodyRow(300, [[27, 70], [126, 38], [190, 64]]);
bodyRow(310, [[36, 52], [134, 26], [200, 48]], "tentacle");
bodyRow(320, [[48, 32], [142, 14], [212, 30]], "tentacle");
bodyRow(330, [[62, 14], [150, 6], [226, 14]], "tentacle");

const FRAME = BODY;

// The official mascot's face: a chevron prompt and a flat underscore, cut out
// of the body. The chevron is a 20-unit staircase, so it stays legible when
// the bar squashes it during the spin; the underscore is 80 units wide.
const PROMPT = [
  H(90, 90, 20, 20, { anim: "eye" }),
  H(105, 100, 20, 20, { anim: "eye" }),
  H(120, 110, 20, 20, { anim: "eye" }),
  H(105, 120, 20, 20, { anim: "eye" }),
  H(90, 130, 20, 20, { anim: "eye" }),
  H(160, 120, 80, 20, { anim: "eye" }),
];

// A symmetric 40x60 oval hole, 10 units per row. Used for the big wide-eyed
// reactions and the spin, where a symmetric face makes the turn read cleanly.
function ovalEye(cx, cy) {
  return [
    H(cx - 10, cy - 30, 20, 10, { anim: "eye" }),
    H(cx - 15, cy - 20, 30, 10, { anim: "eye" }),
    H(cx - 20, cy - 10, 40, 20, { anim: "eye" }),
    H(cx - 15, cy + 10, 30, 10, { anim: "eye" }),
    H(cx - 10, cy + 20, 20, 10, { anim: "eye" }),
  ];
}

const OVAL_EYES = [...ovalEye(105, 120), ...ovalEye(195, 120)];

// The spin face: the same ovals, but their own animation folds them to a line
// and slides them toward the leading edge as the sheet turns edge-on, so the
// face reads as going around with the body instead of being squeezed flat.
const SPIN_EYES = [...ovalEye(105, 120), ...ovalEye(195, 120)].map((piece) =>
  Object.assign({}, piece, { anim: "spinface" })
);

// Happy eyes: two flat-topped arcs (^ ^), four 10-unit cells each.
const HAPPY_EYES = [
  H(85, 120, 10, 10), H(95, 110, 10, 10),
  H(105, 110, 10, 10), H(115, 120, 10, 10),
  H(175, 120, 10, 10), H(185, 110, 10, 10),
  H(195, 110, 10, 10), H(205, 120, 10, 10),
];

// Wide eyes: a 50-unit oval, taller than the neutral face.
const WIDE_EYES = [
  H(90, 70, 30, 10), H(85, 80, 40, 10), H(80, 90, 50, 30),
  H(85, 120, 40, 10), H(90, 130, 30, 10),
  H(180, 70, 30, 10), H(175, 80, 40, 10), H(170, 90, 50, 30),
  H(175, 120, 40, 10), H(180, 130, 30, 10),
];

// Shut eyes: two horizontal slots where the prompt face sits.
const SHUT_EYES = [
  H(85, 115, 40, 10),
  H(175, 115, 40, 10),
];

// Outside the body, so the waves are never hidden by the sides.
const WAVES = [
  R(-20, 90, 10, 60, "extra", { anim: "wave", mx: -20 }),
  R(-40, 70, 10, 100, "extra", { anim: "wave2", mx: -20 }),
  R(310, 90, 10, 60, "extra", { anim: "wave", mx: 20 }),
  R(330, 70, 10, 100, "extra", { anim: "wave2", mx: 20 }),
];

// Z's live outside the head, to the right, where the cowl cannot hide them.
function Z(x, y, s, delay = 0) {
  const t = s / 4;
  const extra = delay ? { delay } : {};
  return [
    R(x, y, s, t, "extra", Object.assign({ anim: "z" }, extra)),
    R(x + s - 2 * t, y + t, t, t, "extra", Object.assign({ anim: "z" }, extra)),
    R(x + t, y + s - 2 * t, t, t, "extra", Object.assign({ anim: "z" }, extra)),
    R(x, y + s - t, s, t, "extra", Object.assign({ anim: "z" }, extra)),
  ];
}

const ZS = [...Z(300, 40, 20), ...Z(320, 10, 20, 0.45)];

// The warning placard sits outside the right side, like a pinned note.
const WARNING = [
  R(300, 100, 20, 60, "extra", { anim: "placard" }),
  R(300, 180, 20, 20, "extra", { anim: "dot" }),
];

// Blush is a pair of cutouts under the eyes, so it stays inside the ink.
const BLUSH = [
  H(70, 150, 20, 10, { anim: "breathe" }),
  H(210, 150, 20, 10, { anim: "breathe" }),
];

// A small heart, made of 10-unit cutouts. Two of these sit where the eyes are.
function heart(x, y) {
  return [
    H(x + 10, y, 10, 10),
    H(x + 30, y, 10, 10),
    H(x, y + 10, 50, 10),
    H(x + 10, y + 20, 30, 10),
    H(x + 20, y + 30, 10, 10),
  ];
}

const HEART_EYES = [...heart(85, 85), ...heart(165, 85)];

// A question mark cut out of the whole face, like Omi's confused mode. The
// hook is a crisp hole (the body bobs under it); only the dot pulses.
const QUESTION = [
  H(75, 95, 30, 30),
  H(105, 65, 30, 30),
  H(135, 65, 30, 30),
  H(165, 65, 30, 30),
  H(195, 95, 30, 30),
  H(195, 125, 30, 30),
  H(165, 155, 30, 30),
  H(135, 155, 30, 30),
  H(135, 185, 30, 30),
  H(135, 245, 30, 30, { anim: "pulseop" }),
];

const SAD_BROWS = [
  H(85, 90, 10, 10), H(95, 85, 10, 10), H(105, 80, 10, 10),
  H(185, 80, 10, 10), H(195, 85, 10, 10), H(205, 90, 10, 10),
];

const SAD_EYES = [
  H(95, 100, 20, 40, { anim: "eye" }),
  H(185, 100, 20, 40, { anim: "eye" }),
];

const SHY_EYES = [
  H(90, 110, 30, 20, { anim: "shy" }),
  H(180, 110, 30, 20, { anim: "shy" }),
];

const WINK_EYES = [
  ...PROMPT.slice(0, 5),
  H(175, 125, 40, 10, { anim: "winkeye" }),
];

// The typing face keeps the chevron and turns the underscore into a cursor.
const CURSOR = H(170, 110, 10, 30, { anim: "cur" });

const SPARKS = [
  R(-20, 260, 20, 20, "extra", { anim: "spark-l" }),
  R(-10, 290, 10, 10, "extra", { anim: "spark-l", delay: 0.15 }),
  R(300, 260, 20, 20, "extra", { anim: "spark-r" }),
  R(310, 290, 10, 10, "extra", { anim: "spark-r", delay: 0.15 }),
];

const CONFETTI = [
  R(40, 20, 10, 10, "extra", { anim: "dot", delay: 0.1 }),
  R(250, 10, 10, 10, "extra", { anim: "dot", delay: 0.3 }),
  R(0, 250, 10, 10, "extra", { anim: "dot", delay: 0.5 }),
  R(300, 260, 10, 10, "extra", { anim: "dot", delay: 0.7 }),
  R(60, 0, 10, 10, "extra", { anim: "dot", delay: 0.9 }),
  R(230, 0, 10, 10, "extra", { anim: "dot", delay: 1.1 }),
];

// A ring of 10-unit cells around the body: the thinking snake. Each cell
// lights up in turn, so one bright head runs around the ghost.
const SNAKE = [];
let snakeIndex = 0;
function snakeCell(x, y) {
  SNAKE.push(R(x, y, 10, 10, "extra", {
    anim: "snake",
    delay: snakeIndex * 0.09,
  }));
  snakeIndex++;
}
for (let x = 60; x <= 220; x += 40) snakeCell(x, -10);
for (let y = 30; y <= 310; y += 40) snakeCell(300, y);
for (let x = 220; x >= 60; x -= 40) snakeCell(x, 340);
for (let y = 310; y >= 30; y -= 40) snakeCell(0, y);

// ------------------------------------------------------------------- modes

function mode(id, name, label, group, kind, pieces, extra = {}) {
  const out = {
    id,
    name,
    label,
    group,
    kind,
    bounds: extra.bounds || [0, 0, 300, 340],
    pieces: FRAME.concat(pieces),
  };
  if (extra.anim) out.anim = extra.anim;
  if (extra.hold) out.hold = extra.hold;
  return out;
}

const MODES = [
  mode("logo", "Logo", "Ghostmi", "Core", "state", [...PROMPT]),
  mode("idle", "Idle", "Ghostmi", "Core", "state",
    [...PROMPT], { anim: "m-bob" }),
  mode("thinking", "Thinking", "Ghostmi is thinking", "Thinking", "state",
    [...PROMPT, ...SNAKE], { bounds: [-20, -20, 340, 380] }),
  mode("thinking-dots", "Thinking, dots", "Ghostmi is thinking", "Thinking",
    "state", [...PROMPT, ...SNAKE], { bounds: [-20, -20, 340, 380] }),
  mode("working", "Working", "Ghostmi is working", "Thinking", "state",
    [...PROMPT, ...SPARKS], { bounds: [-40, -40, 380, 380], anim: "m-jump" }),
  mode("listening", "Listening", "Ghostmi is listening", "System states",
    "state", [...PROMPT, ...WAVES], { bounds: [-40, 0, 380, 340] }),
  mode("typing", "Typing", "Ghostmi is typing", "System states", "state",
    [...PROMPT.slice(0, 5), CURSOR]),
  mode("speaking", "Speaking", "Ghostmi is speaking", "System states", "state",
    [...PROMPT], { anim: "m-bob" }),
  mode("sleeping", "Sleeping", "Ghostmi is asleep", "System states", "state",
    [...SHUT_EYES, ...ZS], { bounds: [0, -20, 340, 380], anim: "m-slow" }),
  mode("warning", "Warning", "Ghostmi has a warning", "System states", "state",
    [...PROMPT, ...WARNING], { bounds: [0, 0, 340, 340], anim: "m-bob" }),
  mode("success", "Success", "Ghostmi succeeded", "Actions", "reaction",
    [...HAPPY_EYES], {
      bounds: [0, -40, 300, 380], anim: "m-happy", hold: 1.2,
    }),
  mode("laughing", "Laughing", "Ghostmi is laughing", "Emotions", "reaction",
    [...HAPPY_EYES], { bounds: [0, -40, 300, 380], anim: "m-happy", hold: 1.6 }),
  mode("love", "Love", "Ghostmi loves it", "Emotions", "reaction",
    [...HEART_EYES], { anim: "m-bob", hold: 2.0 }),
  mode("wink", "Wink", "Ghostmi winks", "Emotions", "reaction",
    [...WINK_EYES], { anim: "m-bob", hold: 1.2 }),
  mode("shy", "Shy", "Ghostmi is shy", "Emotions", "reaction",
    [...SHY_EYES, ...BLUSH], { anim: "m-bob", hold: 2.0 }),
  mode("confused", "Confused", "Ghostmi is confused", "Emotions", "state",
    [...QUESTION], { anim: "m-bob" }),
  mode("sad", "Sad", "Ghostmi is sad", "Emotions", "state",
    [...SAD_BROWS, ...SAD_EYES]),
  mode("excited", "Excited", "Ghostmi is excited", "Emotions", "reaction",
    [...WIDE_EYES], { bounds: [0, -40, 300, 380], anim: "m-happy", hold: 1.8 }),
  mode("party", "Party", "Ghostmi is celebrating", "Actions", "reaction",
    [...WIDE_EYES, ...CONFETTI], {
      bounds: [-40, -40, 380, 380], anim: "m-happy", hold: 2.4,
    }),
  mode("peek", "Peek", "Ghostmi is peeking in", "Actions", "reaction",
    [...PROMPT], { anim: "peek", hold: 2.0 }),
  // One turn around the vertical axis: the whole sheet squashes to an edge
  // and opens again. The animation rests for 0.35 s first, so a late timer
  // lands in stillness rather than the start of a second turn; the hold is
  // the pause plus the turn (0.35 + 2.2), and the QML player morphs for
  // 0.84 s before the loops start, so the mood reverts exactly on the landing
  // pose. See OmiAvatar.spinOnce() and the idle rotation.
  // A symmetric face here: the second half of the coin turn is the front
  // coming back, and an asymmetric prompt would read as a rewind.
  mode("spin", "Spin", "Ghostmi spins", "Actions", "reaction",
    [...SPIN_EYES], { anim: "spin", hold: 1.58 }),
];

// --------------------------------------------------------------- animations

const EASE = [0.42, 0, 0.58, 1];

const ANIMATIONS = {
  "m-bob": {
    duration: 2.8, ease: EASE, body: true,
    keys: [[0, { ty: 0 }], [0.5, { ty: -10 }], [1, { ty: 0 }]],
  },
  // The old Ghostmi hem: each cell jitters out and back on its own phase,
  // fading a little at the extremes. `mx`/`my` are the per-cell amplitudes.
  tentacle: {
    duration: 2.2, rest: 0.25, ease: EASE, vars: ["mx", "my"],
    keys: [
      [0, { tx: 0, ty: 0, op: 1 }],
      [0.25, { tx: ["mx", 1], ty: ["my", 1], op: 0.5 }],
      [0.5, { tx: 0, ty: 0, op: 1 }],
      [0.75, { tx: ["mx", -1], ty: ["my", -1], op: 0.5 }],
      [1, { tx: 0, ty: 0, op: 1 }],
    ],
  },
  "m-slow": {
    duration: 5, ease: EASE, body: true,
    keys: [[0, { ty: 0 }], [0.5, { ty: -10 }], [1, { ty: 0 }]],
  },
  "m-happy": {
    duration: 1.6, ease: EASE, body: true,
    keys: [
      [0, { ty: 0 }], [0.2, { ty: -30 }], [0.4, { ty: 0 }],
      [0.5, { ty: -12 }], [0.6, { ty: 0 }], [1, { ty: 0 }],
    ],
  },
  "m-jump": {
    duration: 1.8, ease: EASE, body: true,
    keys: [
      [0, { ty: 0 }], [0.2, { ty: -40 }], [0.4, { ty: 0 }],
      [0.5, { ty: -15 }], [0.6, { ty: 0 }], [1, { ty: 0 }],
    ],
  },
  // The Ghostty spin, in kit frames: a horizontal squash about the vertical
  // axis, with a tiny lift at the edge-on moment. `sx` scales every body row
  // about the mode's centre, so the silhouette never opens a seam; the face
  // holes squash with it and vanish at the edge.
  spin: {
    duration: 1.4, rest: 0.18, ease: [0.45, 0, 0.25, 1], body: true,
    keys: [
      [0, { sx: 1, sy: 1, ty: 0 }],
      [0.14, { sx: 0.8, sy: 1.02, ty: -2 }],
      [0.3, { sx: 0.35, sy: 1.05, ty: -6 }],
      [0.44, { sx: 0.06, sy: 1.02, ty: -8 }],
      [0.5, { sx: 0, sy: 0.98, ty: -8 }],
      [0.56, { sx: 0.06, sy: 1.02, ty: -8 }],
      [0.7, { sx: 0.35, sy: 1.05, ty: -6 }],
      [0.86, { sx: 0.8, sy: 1.02, ty: -2 }],
      [1, { sx: 1, sy: 1, ty: 0 }],
    ],
  },
  // The spin face folds away before the body is edge-on and comes back with
  // it; `tx: -6` follows the leading edge for the first half and the
  // trailing edge on the way back (the sheet is symmetric, so a mirrored
  // fold still reads correctly).
  spinface: {
    duration: 1.4, rest: 0.18, ease: [0.45, 0, 0.25, 1],
    keys: [
      [0, { sx: 1, sy: 1, tx: 0 }],
      [0.2, { sx: 0.9, sy: 0.9, tx: -3 }],
      [0.44, { sx: 0.4, sy: 0.2, tx: -6 }],
      [0.5, { sx: 0, sy: 0, tx: -6 }],
      [0.56, { sx: 0.4, sy: 0.2, tx: -6 }],
      [0.8, { sx: 0.9, sy: 0.9, tx: -3 }],
      [1, { sx: 1, sy: 1, tx: 0 }],
    ],
  },
  "peek-look": {
    duration: 4.5, ease: EASE,
    keys: [
      [0, { tx: 0 }], [0.05, { tx: 0 }], [0.11, { tx: 10 }],
      [0.18, { tx: 10 }], [0.26, { tx: -20 }], [0.36, { tx: -20 }],
      [0.44, { tx: 0 }], [1, { tx: 0 }],
    ],
  },
  eye: {
    duration: 0.4, rest: 3.6, ease: [0.25, 0.1, 0.25, 1],
    keys: [[0, { sy: 1 }], [0.4, { sy: 0.1 }], [1, { sy: 1 }]],
  },
  dot: {
    duration: 1.6, ease: [0.25, 0.1, 0.25, 1],
    keys: [[0, { op: 1 }], [0.7, { op: 0.25 }], [1, { op: 1 }]],
  },
  breathe: {
    duration: 4, ease: EASE,
    keys: [[0, { op: 1 }], [0.5, { op: 0.35 }], [1, { op: 1 }]],
  },
  z: {
    duration: 2.6, ease: [0, 0, 0.58, 1],
    keys: [
      [0, { op: 0, tx: 0, ty: 0 }], [0.3, { op: 1 }],
      [1, { op: 0, tx: 10, ty: -24 }],
    ],
  },
  wave: {
    duration: 1.2, rest: 0.8, ease: EASE, vars: ["mx"],
    keys: [
      [0, { tx: 0, op: 1 }], [0.45, { tx: ["mx", 1], op: 0 }],
      [0.5, { tx: 0, op: 0 }], [0.85, { tx: 0, op: 1 }],
      [1, { tx: 0, op: 1 }],
    ],
  },
  wave2: {
    duration: 1.6, rest: 0.6, ease: EASE, vars: ["mx"],
    keys: [
      [0, { tx: 0, op: 0.8 }], [0.5, { tx: ["mx", 1], op: 0 }],
      [0.55, { tx: 0, op: 0 }], [0.9, { tx: 0, op: 0.8 }],
      [1, { tx: 0, op: 0.8 }],
    ],
  },
  mouth: {
    duration: 0.6, ease: EASE,
    keys: [[0, { sy: 1 }], [0.5, { sy: 1.5 }], [1, { sy: 1 }]],
  },
  snake: {
    duration: 2.4, ease: EASE,
    keys: [[0, { op: 0.15 }], [0.5, { op: 1 }], [1, { op: 0.15 }]],
  },
  pulseop: {
    duration: 1.2, ease: EASE,
    keys: [[0, { op: 1 }], [0.5, { op: 0.35 }], [1, { op: 1 }]],
  },
  cur: {
    duration: 1.05, ease: "steps",
    keys: [[0, { op: 1 }], [0.5, { op: 0 }], [1, { op: 0 }]],
  },
  twinkle: {
    duration: 0.9, ease: EASE,
    keys: [
      [0, { sx: 1, sy: 1 }], [0.5, { sx: 1.3, sy: 1.3 }],
      [1, { sx: 1, sy: 1 }],
    ],
  },
  shy: {
    duration: 3.0, ease: EASE,
    keys: [
      [0, { ty: 0, sy: 1 }], [0.2, { ty: 30, sy: 0.8 }],
      [0.5, { ty: 10, sy: 0.9 }], [1, { ty: 0, sy: 1 }],
    ],
  },
  winkeye: {
    // Starts immediately: the reaction only holds for 1.2 s.
    duration: 1.0, ease: EASE,
    keys: [
      [0, { sx: 1, sy: 1 }], [0.22, { sx: 2, sy: 0.1667 }],
      [0.5, { sx: 2, sy: 0.1667 }], [0.72, { sx: 1, sy: 1 }],
      [1, { sx: 1, sy: 1 }],
    ],
  },
  peek: {
    // Duck from the top while the hem stays put: the bottom lobes remain
    // visible and the eyes/head settle into the lower third. Hold the duck
    // longer before returning.
    duration: 2.6, ease: EASE, body: true,
    keys: [
      [0, { ty: 0, sy: 1 }], [0.2, { ty: 0, sy: 1 }],
      [0.45, { ty: 72, sy: 0.55 }], [0.8, { ty: 72, sy: 0.55 }],
      [1, { ty: 0, sy: 1 }],
    ],
  },
  "spark-l": {
    duration: 1, rest: 0.5, ease: [0, 0, 0.58, 1],
    keys: [
      [0, { tx: 0, ty: 0, op: 0 }], [0.67, { tx: 0, ty: 0, op: 0 }],
      [0.69, { op: 1 }], [0.92, { tx: -30, ty: -30, op: 0 }],
      [1, { tx: 0, ty: 0, op: 0 }],
    ],
  },
  "spark-r": {
    duration: 1, rest: 0.5, ease: [0, 0, 0.58, 1],
    keys: [
      [0, { tx: 0, ty: 0, op: 0 }], [0.67, { tx: 0, ty: 0, op: 0 }],
      [0.69, { op: 1 }], [0.92, { tx: 30, ty: -30, op: 0 }],
      [1, { tx: 0, ty: 0, op: 0 }],
    ],
  },
  placard: {
    duration: 3, ease: [0, 0, 1, 1],
    keys: [
      [0, { tx: 0 }], [0.25, { tx: 8 }], [0.5, { tx: 0 }],
      [0.75, { tx: -8 }], [1, { tx: 0 }],
    ],
  },
};

// -------------------------------------------------------------------- kit

const KIT = {
  format: "omi-kit",
  version: 1,
  grid: 20,
  view: [-70, -70, 440, 440],
  roles: ["frame", "eye", "brow", "mouth", "tear", "extra", "hole"],
  morph: {
    duration: 0.62,
    stagger: 0.22,
    ease: [0.65, 0, 0.35, 1],
    center: [150, 150],
    splitReach: 140,
    rolePenalty: 100,
  },
  gaze: {
    reach: [15, 10],
    duration: 0.35,
    ease: [0.3, 0, 0.2, 1],
    roles: ["hole"],
    inside: [40, 60, 240, 120],
  },
  animations: ANIMATIONS,
  modes: MODES,
};

const APP = {
  schema: 1,
  id: "ghostmi",
  name: "Ghostmi",
  author: "cbeaujoin",
  license: "MIT",
  kit: "kit.json",
  state_faces: {
    offline: "logo",
    idle: "idle",
    listening: "listening",
    transcribing: "typing",
    thinking: "thinking",
    speaking: "speaking",
    sleeping: "sleeping",
    error: "warning",
  },
  idle_moods: {
    calm: ["thinking-dots", "wink", "peek", "shy"],
    balanced: ["working", "success", "confused", "sad", "laughing", "love"],
    lively: ["excited", "party"],
  },
  anchors: {
    eyeLeft: [115, 120],
    eyeRight: [200, 130],
    mouth: [120, 150, 180, 210],
    muteOffset: [10, 0],
    // The clickable hem: a still click there spins the ghost once. It sits
    // below the mouth and above the bottom lobes, on the solid body.
    spin: [60, 230, 240, 310],
  },
  capabilities: {
    motion_styles: "full",
    face_effects: true,
    talking_mouth: false,
    turn: true,
    // A solid silhouette: `hole` pieces are erased from the ink, not filled.
    knockout: true,
  },
};

module.exports = { kit: KIT, app: APP };
