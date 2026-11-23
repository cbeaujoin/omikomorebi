// Ghostmi: an original terminal ghost for the omi-kit v1 format.
//
// The silhouette is drawn from Ghostmi's own 10-unit grid as a hollow
// outline: the body is one 10-unit wall around an empty inside, a second
// contour (the aura) sits one cell further out, and the face is ink drawn
// inside the hollow. That is what makes it read as the Ghostty mascot at
// 160-320 px: a ghost inside its own contour, with the `>_` prompt face the
// official mascot wears.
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

// The face is ink, not a cutout: the body is hollow, so the prompt and the
// eye reactions are drawn solid inside the outline. `hole` stays a reserved
// role for a kit that wants a knockout face; this one does not.
const INK = (x, y, w, h, extra = {}) => R(x, y, w, h, "eye", extra);

// ---------------------------------------------------------------- geometry

// The body is one solid silhouette, one row per 10-unit strip, so the spin can
// squash the whole sheet horizontally: a body animation scales every row about
// the mode's centre, and the rows never open vertical gaps (they stay on their
// own y). The dome is four steps; the hem is three lobes around two cusps.
const SOLID = [];
function bodyRow(y, runs) {
  for (const [x, w] of runs) SOLID.push([x, y, w]);
}

bodyRow(30, [[90, 120]]);
bodyRow(40, [[60, 180]]);
bodyRow(50, [[40, 220]]);
bodyRow(60, [[20, 260]]);
for (let y = 70; y <= 250; y += 10) bodyRow(y, [[20, 260]]);
bodyRow(260, [[20, 260]]);
bodyRow(270, [[20, 260]]);
bodyRow(280, [[20, 80], [120, 60], [200, 80]]);
bodyRow(290, [[20, 80], [120, 60], [200, 80]]);
bodyRow(300, [[30, 70], [120, 60], [200, 70]]);
bodyRow(310, [[40, 50], [130, 40], [210, 50]]);
bodyRow(320, [[50, 30], [140, 20], [220, 30]]);

// Nothing above is drawn directly: it is the solid set both contours are
// computed from. Flatten it to 10-unit cells keyed "x,y".
const CELL = 10;
const solid = new Set();
for (const [x, y, w] of SOLID)
  for (let cx = x; cx < x + w; cx += CELL) solid.add(cx + "," + y);

// Chebyshev dilation by one cell: every cell of a 3x3 block around each cell.
function dilate(cells) {
  const out = new Set();
  for (const key of cells) {
    const [x, y] = key.split(",").map(Number);
    for (let dx = -CELL; dx <= CELL; dx += CELL)
      for (let dy = -CELL; dy <= CELL; dy += CELL) out.add(x + dx + "," + (y + dy));
  }
  return out;
}

// A cell set as 10-unit rows, horizontally merged, top to bottom.
function rowsOf(cells) {
  const byRow = new Map();
  for (const key of cells) {
    const [x, y] = key.split(",").map(Number);
    if (!byRow.has(y)) byRow.set(y, []);
    byRow.get(y).push(x);
  }
  const out = [];
  for (const y of [...byRow.keys()].sort((a, b) => a - b)) {
    const xs = byRow.get(y).sort((a, b) => a - b);
    let start = xs[0];
    for (let i = 1; i <= xs.length; i++) {
      if (i < xs.length && xs[i] === xs[i - 1] + CELL) continue;
      out.push([start, y, xs[i - 1] + CELL - start]);
      start = xs[i];
    }
  }
  return out;
}

// The wall: every solid cell with an empty 4-neighbour. One 10-unit cell thick,
// so it traces the stepped dome, the sides, the scalloped hem and the notch
// between the lobes as a single outline, and the inside stays empty.
const wall = new Set();
for (const key of solid) {
  const [x, y] = key.split(",").map(Number);
  const open = [[0, -CELL], [0, CELL], [-CELL, 0], [CELL, 0]].some(
    ([dx, dy]) => !solid.has(x + dx + "," + (y + dy)),
  );
  if (open) wall.add(key);
}

// The aura sits on the ring the thinking snake runs on: one cell of air
// outside the wall, then one cell of dimmer ink. Faint on purpose, so the
// ghost reads as drawn inside its own hollow.
const near = dilate(solid);
const aura = new Set([...dilate(near)].filter((key) => !near.has(key)));

const FRAME = [
  ...rowsOf(aura).map(([x, y, w]) =>
    R(x, y, w, CELL, "aura", { anim: "aura", opacity: 0.45 })),
  ...rowsOf(wall).map(([x, y, w]) => R(x, y, w, CELL)),
];

// The official mascot's face: a chevron prompt and a flat underscore, cut out
// of the body. The chevron is a 20-unit staircase, so it stays legible when
// the bar squashes it during the spin; the underscore is 80 units wide.
const PROMPT = [
  INK(90, 90, 20, 20, { anim: "eye" }),
  INK(105, 100, 20, 20, { anim: "eye" }),
  INK(120, 110, 20, 20, { anim: "eye" }),
  INK(105, 120, 20, 20, { anim: "eye" }),
  INK(90, 130, 20, 20, { anim: "eye" }),
  INK(160, 120, 80, 20, { anim: "eye" }),
];

// A symmetric 40x60 oval hole, 10 units per row. Used for the big wide-eyed
// reactions and the spin, where a symmetric face makes the turn read cleanly.
function ovalEye(cx, cy) {
  return [
    INK(cx - 10, cy - 30, 20, 10, { anim: "eye" }),
    INK(cx - 15, cy - 20, 30, 10, { anim: "eye" }),
    INK(cx - 20, cy - 10, 40, 20, { anim: "eye" }),
    INK(cx - 15, cy + 10, 30, 10, { anim: "eye" }),
    INK(cx - 10, cy + 20, 20, 10, { anim: "eye" }),
  ];
}

const OVAL_EYES = [...ovalEye(105, 120), ...ovalEye(195, 120)];

// Happy eyes: two flat-topped arcs (^ ^), four 10-unit cells each.
const HAPPY_EYES = [
  INK(85, 120, 10, 10), INK(95, 110, 10, 10),
  INK(105, 110, 10, 10), INK(115, 120, 10, 10),
  INK(175, 120, 10, 10), INK(185, 110, 10, 10),
  INK(195, 110, 10, 10), INK(205, 120, 10, 10),
];

// Wide eyes: a 50-unit oval, taller than the neutral face.
const WIDE_EYES = [
  INK(90, 70, 30, 10), INK(85, 80, 40, 10), INK(80, 90, 50, 30),
  INK(85, 120, 40, 10), INK(90, 130, 30, 10),
  INK(180, 70, 30, 10), INK(175, 80, 40, 10), INK(170, 90, 50, 30),
  INK(175, 120, 40, 10), INK(180, 130, 30, 10),
];

// Shut eyes: two horizontal slots where the prompt face sits.
const SHUT_EYES = [
  INK(85, 115, 40, 10),
  INK(175, 115, 40, 10),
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
  INK(70, 150, 20, 10, { anim: "breathe" }),
  INK(210, 150, 20, 10, { anim: "breathe" }),
];

// A small heart, made of 10-unit cutouts. Two of these sit where the eyes are.
function heart(x, y) {
  return [
    INK(x + 10, y, 10, 10),
    INK(x + 30, y, 10, 10),
    INK(x, y + 10, 50, 10),
    INK(x + 10, y + 20, 30, 10),
    INK(x + 20, y + 30, 10, 10),
  ];
}

const HEART_EYES = [...heart(85, 85), ...heart(165, 85)];

// A question mark cut out of the whole face, like Omi's confused mode. The
// hook is a crisp hole (the body bobs under it); only the dot pulses.
const QUESTION = [
  INK(75, 95, 30, 30),
  INK(105, 65, 30, 30),
  INK(135, 65, 30, 30),
  INK(165, 65, 30, 30),
  INK(195, 95, 30, 30),
  INK(195, 125, 30, 30),
  INK(165, 155, 30, 30),
  INK(135, 155, 30, 30),
  INK(135, 185, 30, 30),
  INK(135, 245, 30, 30, { anim: "pulseop" }),
];

const SAD_BROWS = [
  INK(85, 90, 10, 10), INK(95, 85, 10, 10), INK(105, 80, 10, 10),
  INK(185, 80, 10, 10), INK(195, 85, 10, 10), INK(205, 90, 10, 10),
];

const SAD_EYES = [
  INK(95, 100, 20, 40, { anim: "eye" }),
  INK(185, 100, 20, 40, { anim: "eye" }),
];

const SHY_EYES = [
  INK(90, 110, 30, 20, { anim: "shy" }),
  INK(180, 110, 30, 20, { anim: "shy" }),
];

const WINK_EYES = [
  ...PROMPT.slice(0, 5),
  INK(175, 125, 40, 10, { anim: "winkeye" }),
];

// The typing face keeps the chevron and turns the underscore into a cursor.
const CURSOR = INK(170, 110, 10, 30, { anim: "cur" });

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
    // Wide enough for the aura; the centre stays (150, 170) so the breath
    // and the spin keep their origin.
    bounds: extra.bounds || [0, -10, 300, 360],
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
  // and opens again. The animation rests for 0.3 s first, so a late timer
  // lands in stillness rather than the start of a second turn; the hold is
  // the pause plus the turn (0.3 + 1.45), and the QML player morphs for
  // 0.84 s before the loops start, so the mood reverts exactly on the landing
  // pose. See OmiAvatar.spinOnce() and the idle rotation.
  // A symmetric face here: the second half of the coin turn is the front
  // coming back, and an asymmetric prompt would read as a rewind.
  mode("spin", "Spin", "Ghostmi spins", "Actions", "reaction",
    [...OVAL_EYES], { anim: "spin", hold: 1.75 }),
];

// --------------------------------------------------------------- animations

const EASE = [0.42, 0, 0.58, 1];

const ANIMATIONS = {
  // The official mascot's loop: a slow, centred breath (about 8 % shorter and
  // a hair wider at the bottom of the cycle), with a small float. The whole
  // sheet scales, so the hem follows without any per-cell effect.
  "m-bob": {
    duration: 4.2, ease: EASE, body: true,
    keys: [
      [0, { ty: 0, sx: 1, sy: 1 }],
      [0.35, { ty: -3, sx: 1.02, sy: 0.93 }],
      [0.5, { ty: -4, sx: 1.03, sy: 0.91 }],
      [0.72, { ty: -2, sx: 0.995, sy: 1.02 }],
      [1, { ty: 0, sx: 1, sy: 1 }],
    ],
  },
  // The aura's pulse: the faint contour breathes between 45 % and 16 % on
  // its own clock, so the ghost looks drawn inside a living hollow.
  aura: {
    duration: 2.1, ease: EASE,
    keys: [[0, { op: 1 }], [0.5, { op: 0.35 }], [1, { op: 1 }]],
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
  // about the mode's centre, so the silhouette never opens a seam; the ink
  // face squashes with it and vanishes at the edge.
  spin: {
    duration: 1.45, rest: 0.3, ease: [0.45, 0, 0.25, 1], body: true,
    keys: [
      [0, { sx: 1, ty: 0 }],
      [0.18, { sx: 0.62, ty: -4 }],
      [0.36, { sx: 0.16, ty: -8 }],
      [0.5, { sx: 0, ty: -10 }],
      [0.64, { sx: 0.16, ty: -8 }],
      [0.82, { sx: 0.62, ty: -4 }],
      [1, { sx: 1, ty: 0 }],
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
  roles: ["frame", "aura", "eye", "brow", "mouth", "tear", "extra", "hole"],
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
    roles: ["eye"],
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
    balanced: ["working", "success", "confused", "sad", "laughing", "love", "spin"],
    lively: ["excited", "party"],
  },
  anchors: {
    eyeLeft: [115, 120],
    eyeRight: [200, 130],
    mouth: [120, 180, 180, 240],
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
    // A hollow silhouette: the face is ink inside the outline, not a cutout.
    knockout: false,
  },
};

module.exports = { kit: KIT, app: APP };
