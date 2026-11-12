// Ghostmi: an original terminal ghost for the omi-kit v1 format.
//
// Clean-room design: no Ghostty assets, names, or frame data. The silhouette
// (rounded cowl, tall body, wavy hem) is a generic ghost; the face is
// Ghostmi's own asymmetric `> |`, a `+` mouth, and a question mark when it is
// confused. Everything is made of axis-aligned rectangles on the kit's
// 20-unit grid.
//
// This file is a source, not the shipped kit. `tools/avatars/build.js` writes
// vendor/avatars/ghostmi/kit.json, app.json, and conformance.json from it.

const R = (x, y, w, h, role = "frame", extra = {}) =>
  Object.assign({ x, y, w, h, role }, extra);

// ---------------------------------------------------------------- geometry

// A four-step dome, tall sides, and a dense 10-unit hem. The hem is the
// "tentacles": every cell carries the tentacle animation and jitters on its
// own delay, so the bottom always shimmers like the matrix-particle transit.
const DOME = [
  // A hollow 10-unit outline with a wide, rounded-rectangle head: a flat top
  // and four 10-unit corner steps, not a pointed bevel.
  R(80, 10, 140, 10),
  R(70, 20, 10, 10), R(220, 20, 10, 10),
  R(60, 30, 10, 10), R(230, 30, 10, 10),
  R(50, 40, 10, 10), R(240, 40, 10, 10),
  R(40, 50, 10, 10), R(250, 50, 10, 10),
];

const SIDES = [
  R(40, 60, 10, 220),
  R(250, 60, 10, 220),
];

const HEM = [];
for (let i = 0; i < 22; i++) {
  const x = 40 + i * 10;
  HEM.push(R(x, 280, 10, 10, "frame", {
    anim: "tentacle",
    delay: (i % 8) * 0.12,
    mx: i % 2 ? 6 : -6,
    my: i % 3 ? 4 : -4,
  }));
  const h = [20, 30, 20, 40][i % 4];
  HEM.push(R(x, 290, 10, h, "frame", {
    anim: "tentacle",
    delay: ((i + 3) % 8) * 0.12,
    mx: i % 2 ? -6 : 6,
    my: i % 3 ? 5 : -5,
  }));
}

const FRAME = [...DOME, ...SIDES, ...HEM];

// The default face: an asymmetric terminal prompt. `>` is three cells,
// `|` is one bar. The eyes sit well below the cowl, so they never touch it.
const EYES = [
  R(100, 70, 20, 20, "eye", { anim: "eye" }),
  R(120, 90, 20, 20, "eye", { anim: "eye" }),
  R(100, 110, 20, 20, "eye", { anim: "eye" }),
  R(170, 70, 20, 60, "eye", { anim: "eye" }),
];

const HAPPY_EYES = [
  R(80, 100, 20, 20, "eye", { anim: "eye" }),
  R(100, 80, 20, 20, "eye", { anim: "eye" }),
  R(120, 100, 20, 20, "eye", { anim: "eye" }),
  R(160, 100, 20, 20, "eye", { anim: "eye" }),
  R(180, 80, 20, 20, "eye", { anim: "eye" }),
  R(200, 100, 20, 20, "eye", { anim: "eye" }),
];

const WIDE_EYES = [
  R(90, 80, 40, 40, "eye", { anim: "twinkle" }),
  R(170, 80, 40, 40, "eye", { anim: "twinkle" }),
];

const SHUT_EYES = [
  R(90, 110, 40, 10, "eye", { anim: "breathe" }),
  R(170, 110, 40, 10, "eye", { anim: "breathe" }),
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

const ZS = [...Z(280, 40, 20), ...Z(300, 10, 20, 0.45)];

// The warning placard sits outside the right side, like a pinned note.
const WARNING = [
  R(290, 100, 20, 60, "extra", { anim: "placard" }),
  R(290, 180, 20, 20, "extra", { anim: "dot" }),
];

const BLUSH = [
  R(80, 140, 20, 20, "extra", { anim: "breathe" }),
  R(200, 140, 20, 20, "extra", { anim: "breathe" }),
];

// A small heart, made of 10-unit cells. Two of these sit where the eyes are.
function heart(x, y) {
  return [
    R(x + 10, y, 10, 10, "eye"),
    R(x + 30, y, 10, 10, "eye"),
    R(x, y + 10, 50, 10, "eye"),
    R(x + 10, y + 20, 30, 10, "eye"),
    R(x + 20, y + 30, 10, 10, "eye"),
  ];
}

const HEART_EYES = [...heart(85, 85), ...heart(165, 85)];

// A question mark in place of the whole face, like Omi's confused mode.
const QUESTION = [
  // Omi's confused question mark, scaled 1.5x around (150,150) and moved to
  // Ghostmi's face centre (150,170). 30-unit cells.
  R(75, 95, 30, 30, "extra", { anim: "trace", delay: 0 }),
  R(105, 65, 30, 30, "extra", { anim: "trace", delay: 0.15 }),
  R(135, 65, 30, 30, "extra", { anim: "trace", delay: 0.3 }),
  R(165, 65, 30, 30, "extra", { anim: "trace", delay: 0.45 }),
  R(195, 95, 30, 30, "extra", { anim: "trace", delay: 0.6 }),
  R(195, 125, 30, 30, "extra", { anim: "trace", delay: 0.75 }),
  R(165, 155, 30, 30, "extra", { anim: "trace", delay: 0.9 }),
  R(135, 155, 30, 30, "extra", { anim: "trace", delay: 1.05 }),
  R(135, 185, 30, 30, "extra", { anim: "trace", delay: 1.2 }),
  R(135, 245, 30, 30, "extra", { anim: "pulseop" }),
];

const SAD_BROWS = [
  R(80, 70, 40, 10, "brow"),
  R(180, 70, 40, 10, "brow"),
];

const SAD_EYES = [
  R(100, 90, 20, 40, "eye", { anim: "eye" }),
  R(180, 90, 20, 40, "eye", { anim: "eye" }),
];

const SHY_EYES = [
  R(100, 80, 20, 40, "eye", { anim: "shy" }),
  R(180, 80, 20, 40, "eye", { anim: "shy" }),
];

const WINK_EYES = [
  EYES[0], EYES[1], EYES[2],
  Object.assign({}, EYES[3], { anim: "winkeye" }),
];

const SPARKS = [
  R(-20, 260, 20, 20, "extra", { anim: "spark-l" }),
  R(-10, 290, 10, 10, "extra", { anim: "spark-l", delay: 0.15 }),
  R(300, 260, 20, 20, "extra", { anim: "spark-r" }),
  R(310, 290, 10, 10, "extra", { anim: "spark-r", delay: 0.15 }),
];

const CONFETTI = [
  R(40, 20, 10, 10, "extra", { anim: "dot", delay: 0.1 }),
  R(250, 10, 10, 10, "extra", { anim: "dot", delay: 0.3 }),
  R(20, 250, 10, 10, "extra", { anim: "dot", delay: 0.5 }),
  R(270, 260, 10, 10, "extra", { anim: "dot", delay: 0.7 }),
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
// Dots, not a dashed line: 10-unit cells every 40 units. The top row sits
// 10 units above the cowl so there is a visible gap.
for (let x = 60; x <= 220; x += 40) snakeCell(x, -10);
for (let y = 30; y <= 310; y += 40) snakeCell(280, y);
for (let x = 220; x >= 60; x -= 40) snakeCell(x, 340);
for (let y = 310; y >= 30; y -= 40) snakeCell(10, y);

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
  mode("logo", "Logo", "Ghostmi", "Core", "state", []),
  mode("idle", "Idle", "Ghostmi", "Core", "state",
    [...EYES], { anim: "m-bob" }),
  mode("thinking", "Thinking", "Ghostmi is thinking", "Thinking", "state",
    [...EYES, ...SNAKE], { bounds: [-20, -20, 340, 380] }),
  mode("thinking-dots", "Thinking, dots", "Ghostmi is thinking", "Thinking",
    "state", [...EYES, ...SNAKE], { bounds: [-20, -20, 340, 380] }),
  mode("working", "Working", "Ghostmi is working", "Thinking", "state",
    [...EYES, ...SPARKS], { bounds: [-40, -40, 380, 380], anim: "m-jump" }),
  mode("listening", "Listening", "Ghostmi is listening", "System states",
    "state", [...EYES, ...WAVES], { bounds: [-40, 0, 380, 340] }),
  mode("typing", "Typing", "Ghostmi is typing", "System states", "state",
    [
      EYES[0], EYES[1], EYES[2],
      R(170, 70, 20, 60, "eye", { anim: "cur" }),
    ]),
  mode("speaking", "Speaking", "Ghostmi is speaking", "System states", "state",
    [...EYES], { anim: "m-bob" }),
  mode("sleeping", "Sleeping", "Ghostmi is asleep", "System states", "state",
    [...SHUT_EYES, ...ZS], { bounds: [0, -20, 340, 380], anim: "m-bob" }),
  mode("warning", "Warning", "Ghostmi has a warning", "System states", "state",
    [...EYES, ...WARNING], { bounds: [0, 0, 340, 340], anim: "m-bob" }),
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
    [...EYES], { anim: "peek", hold: 2.0 }),
];

// --------------------------------------------------------------- animations

const EASE = [0.42, 0, 0.58, 1];

const ANIMATIONS = {
  "m-bob": {
    duration: 2.8, ease: EASE, body: true,
    keys: [[0, { ty: 0 }], [0.5, { ty: -10 }], [1, { ty: 0 }]],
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
  tentacle: {
    duration: 2.2, rest: 0.25, ease: EASE, vars: ["mx", "my"],
    keys: [
      [0, { tx: 0, ty: 0, op: 1 }],
      [0.25, { tx: ["mx", 1], ty: ["my", 1], op: 0.45 }],
      [0.5, { tx: 0, ty: 0, op: 1 }],
      [0.75, { tx: ["mx", -1], ty: ["my", -1], op: 0.45 }],
      [1, { tx: 0, ty: 0, op: 1 }],
    ],
  },
  snake: {
    duration: 2.4, ease: EASE,
    keys: [[0, { op: 0.15 }], [0.5, { op: 1 }], [1, { op: 0.15 }]],
  },
  trace: {
    duration: 1.8, ease: [0, 0, 1, 1],
    keys: [[0, { op: 0.2 }], [0.5, { op: 1 }], [1, { op: 0.2 }]],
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
    // Duck from the top while the hem stays put: the bottom tentacles remain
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
  roles: ["frame", "eye", "brow", "mouth", "tear", "extra"],
  morph: {
    duration: 0.62,
    stagger: 0.22,
    ease: [0.65, 0, 0.35, 1],
    center: [150, 140],
    splitReach: 140,
    rolePenalty: 100,
  },
  gaze: {
    reach: [30, 30],
    duration: 0.35,
    ease: [0.3, 0, 0.2, 1],
    roles: ["eye"],
    inside: [60, 20, 180, 220],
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
    eyeLeft: [120, 100],
    eyeRight: [180, 100],
    mouth: [120, 150, 180, 210],
    muteOffset: [10, 0],
  },
  capabilities: {
    motion_styles: "full",
    face_effects: true,
    talking_mouth: false,
    turn: true,
  },
};

module.exports = { kit: KIT, app: APP };
