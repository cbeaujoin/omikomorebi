// Build the root `preview.gif`: one animated card for GitHub social preview.
// Frame 0 is also written to `preview.png` for the Omarchy marketplace listing.
//
//   node tools/preview/build-gif.js [--keep-frames]
//
// The frames are driven by the official avatar player and the repo's shared
// Paint.js/Gaze.js maps, so the bounce, reactions, gaze and movement are the
// plugin's own behaviour rather than a drawing of it. Needs `rsvg-convert`
// for rasterisation and `ffmpeg` for the final indexed GIF.
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

const root = path.resolve(__dirname, "../..");
const out = path.join(root, "preview.gif");
const frameDir = path.join(
  process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache"),
  "omikomorebi/preview-gif",
);
const keepFrames = process.argv.includes("--keep-frames");
const Omi = require(path.join(root, "vendor/avatars/lib/omi.js"));

const loadJs = (rel, names) => {
  const src = fs
    .readFileSync(path.join(root, rel), "utf8")
    .replace(/^\s*\.pragma library\s*$/m, "");
  return new Function(src + `\n;return { ${names.join(", ")} };`)();
};
const Paint = loadJs("qml/plugins/avatar/Paint.js", ["layout", "rect", "isHole"]);
const Gaze = loadJs("qml/plugins/avatar/Gaze.js", ["aim"]);

const INK = "#a6e3a1";
const PAPER = "#11131a";
const CARD = "#191c26";
const EDGE = "#2b3040";
const TEXT = "#e6edf3";
const MUTED = "#9aa4b8";
const SIZE = 300;
const FPS = 12;
// The bubbles stay at their old y; the avatars sit 30 px higher so the visual
// gap under a bubble (including its tail) is about half what it was.
const BASELINE = 490;
const WIDTH = 1280;
const HEIGHT = 640;

// The bubble fade in Overlay.qml: 350 ms, Easing.InOutQuad.
const FADE = 0.35;
const GREETING_FADE_START = 3.5;
const FIRST_ANIMATION = GREETING_FADE_START + FADE;
const PEEK_SECONDS = 2.0;
const LISTENING = FIRST_ANIMATION + PEEK_SECONDS;
const LISTEN_SECONDS = 2.0;
const IDLE_AGAIN = LISTENING + LISTEN_SECONDS;
const GAZE_START = IDLE_AGAIN + 0.8;

// The bouncy profile's landing squash (Overlay.qml's motionProfiles).
const SQUASH_X = 0.84;
const SQUASH_Y = 1.2;
const MOVE_DURATION = 1.2;
const WINDUP = 0.16;
const TRAVEL = 0.84;
const SETTLE = MOVE_DURATION - WINDUP - TRAVEL;
const FIRST_MOVE = IDLE_AGAIN + 1.0;
const INWARD_AT = FIRST_MOVE + MOVE_DURATION;
const INSTALL =
  "omarchy plugin add https://github.com/cbeaujoin/omikomorebi.git --enable --yes";

const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, p) => a + (b - a) * p;
const easeInOut = (p) =>
  p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
const easeOut = (p) => 1 - (1 - p) * (1 - p);
const easeOutBack = (p) => {
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2);
};

// One speaker at a time: Omi starts each exchange, Ghostmi follows 1.8 s
// later. The 350 ms bubble fade is the plugin's; the hold is shortened for the
// card so the turns stay sequential instead of overlapping like a real reply.
const TURN_GAP = 1.8;
const TURN_DURATION = 2.1;
const turns = [
  // The territorial line reads best with a scowl.
  { speaker: "omi", text: "Hey, this is my workspace !", mode: "angry" },
  { speaker: "ghostmi", text: "I'm haunting it.", mode: "thinking" },
  { speaker: "omi", text: "I was here first.", mode: "mind-blown" },
  { speaker: "ghostmi", text: "Technically, I'm not even here.", mode: "laughing" },
];
let cursor = INWARD_AT + 0.15;
for (const turn of turns) {
  turn.start = cursor;
  turn.end = cursor + TURN_DURATION;
  cursor += TURN_GAP;
}
const lastTurn = turns[turns.length - 1];
const BACK_MOVE = lastTurn.end + 0.2;
// Gaze stops when the walk home starts; the card keeps running long enough to
// show the landing and the reset.
const GAZE_END = BACK_MOVE;
const SETTLE_END = BACK_MOVE + MOVE_DURATION + 0.1;
// Omi joins the laugh a beat late, and stops as soon as the walk home starts.
const OMI_LAUGH_START = lastTurn.start + 1.0;
const OMI_LAUGH_END = BACK_MOVE;
const DURATION = Math.ceil((SETTLE_END + 0.7) * 10) / 10;

const read = (rel) => JSON.parse(fs.readFileSync(path.join(root, rel), "utf8"));

function makeCharacter(id, label, centerX) {
  const kit = read(`vendor/avatars/${id}/kit.json`);
  const app = read(`vendor/avatars/${id}/app.json`);
  const player = new Omi(null, kit, { animate: true, bodyMotion: true });
  player.set("idle", { instant: true });
  player.frame(0);
  const layout = Paint.layout(SIZE, SIZE, kit.view, kit.grid);

  // Align by the visible frame's centre and bottom, not by the canvas origin:
  // the two kits leave different margins inside the same 300 px view.
  let x0 = Infinity;
  let x1 = -Infinity;
  let y1 = -Infinity;
  for (const r of player.modeRects(player.modes.idle, 0)) {
    if (r.role !== "frame" || r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
    const d = Paint.rect(r, layout, {});
    if (!d) continue;
    x0 = Math.min(x0, d[0]);
    x1 = Math.max(x1, d[2]);
    y1 = Math.max(y1, d[3]);
  }

  return {
    id,
    label,
    kit,
    app,
    player,
    layout,
    localCenterX: (x0 + x1) / 2,
    localBottomY: y1,
    originalCenter: centerX,
    nearCenter: id === "omi" ? 430 : 850,
  };
}

const omi = makeCharacter("omi", "Hi, I'm Omi.", 320);
const ghostmi = makeCharacter("ghostmi", "Hi, I'm Ghostmi.", 960);
const characters = [omi, ghostmi];

// Both kits leave `listening` without a body animation. Two upward hops with
// a zero envelope keep the pair alive during the shared listening beat and
// land exactly back at rest before the gaze starts.
function listenBob(t) {
  if (t < LISTENING || t >= IDLE_AGAIN) return 0;
  const p = (t - LISTENING) / LISTEN_SECONDS;
  return -7 * Math.sin(Math.PI * p) * Math.abs(Math.sin(2 * Math.PI * p));
}

function translate(char, centerX, dy = 0) {
  return [centerX - char.localCenterX, BASELINE + dy - char.localBottomY];
}

// A short wind-up, an OutBack travel with a little overshoot, then the landing
// squash springing back to 1. That is the plugin's bouncy transit in miniature.
function moveShape(t, start, from, to) {
  const elapsed = t - start;
  if (elapsed < 0) return { x: from, sx: 1, sy: 1 };
  const dir = Math.sign(to - from);
  if (elapsed < WINDUP) {
    const p = elapsed / WINDUP;
    return {
      x: from - dir * 8 * easeOut(p),
      sx: 1 + 0.1 * easeOut(p),
      sy: 1 - 0.05 * easeOut(p),
    };
  }
  if (elapsed < WINDUP + TRAVEL) {
    const p = (elapsed - WINDUP) / TRAVEL;
    return {
      x: lerp(from, to, easeOutBack(p)),
      sx: 1 + 0.08 * (1 - p),
      sy: 0.96 + 0.04 * p,
    };
  }
  const p = clamp((elapsed - WINDUP - TRAVEL) / SETTLE);
  return {
    x: to,
    sx: lerp(SQUASH_X, 1, easeOut(p)),
    sy: lerp(SQUASH_Y, 1, easeOut(p)),
  };
}

function motionAt(char, t) {
  const dy = listenBob(t);
  if (t < FIRST_MOVE) return { x: char.originalCenter, sx: 1, sy: 1, dy };
  if (t < INWARD_AT)
    return moveShape(t, FIRST_MOVE, char.originalCenter, char.nearCenter);
  if (t < BACK_MOVE) return { x: char.nearCenter, sx: 1, sy: 1, dy };
  if (t < BACK_MOVE + MOVE_DURATION)
    return moveShape(t, BACK_MOVE, char.nearCenter, char.originalCenter);
  return { x: char.originalCenter, sx: 1, sy: 1, dy };
}

function eyePoint(char, centerX) {
  const [lx, ly] = char.app.anchors.eyeLeft;
  const [rx, ry] = char.app.anchors.eyeRight;
  const [tx, ty] = translate(char, centerX);
  return [
    tx + char.layout.ox + ((lx + rx) / 2) * char.layout.s,
    ty + char.layout.oy + ((ly + ry) / 2) * char.layout.s,
  ];
}

function lookAtEachOther(t) {
  const omiMotion = motionAt(omi, t);
  const ghostMotion = motionAt(ghostmi, t);
  const omiEye = eyePoint(omi, omiMotion.x);
  const ghostEye = eyePoint(ghostmi, ghostMotion.x);
  const [ox, oy] = translate(omi, omiMotion.x);
  const [gx, gy] = translate(ghostmi, ghostMotion.x);
  const reach = Math.max(240, SIZE * 1.4);
  // Laughing at the ghost while staring at it reads as taunting; let Omi's
  // eyes return to centre for that beat only.
  if (t >= OMI_LAUGH_START && t < OMI_LAUGH_END) omi.player.look(0, 0);
  else
    omi.player.look(
      ...Gaze.aim(ghostEye[0], ghostEye[1], 0, 0, ox, oy, SIZE, SIZE, reach),
    );
  ghostmi.player.look(
    ...Gaze.aim(omiEye[0], omiEye[1], 0, 0, gx, gy, SIZE, SIZE, reach),
  );
}

function bubbleState(t) {
  const greeting =
    t <= GREETING_FADE_START
      ? 1
      : t < FIRST_ANIMATION
        ? 1 - easeInOut((t - GREETING_FADE_START) / FADE)
        : 0;
  const state = {
    omi: { text: omi.label, opacity: greeting },
    ghostmi: { text: ghostmi.label, opacity: greeting },
  };
  if (greeting > 0) return state;

  state.omi.opacity = 0;
  state.ghostmi.opacity = 0;
  // Turns overlap briefly: let the older speaker fade out while the next one
  // fades in, instead of cutting the first bubble at the hand-off.
  for (const turn of turns) {
    if (t < turn.start || t >= turn.end) continue;
    let opacity = 1;
    if (t < turn.start + FADE)
      opacity = easeInOut((t - turn.start) / FADE);
    else if (t > turn.end - FADE)
      opacity = 1 - easeInOut((t - (turn.end - FADE)) / FADE);
    if (opacity > state[turn.speaker].opacity)
      state[turn.speaker] = { text: turn.text, opacity };
  }
  return state;
}

function avatarSvg(char, motion) {
  const ink = [];
  const holes = [];
  for (const r of char.player.rects()) {
    if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
    const d = Paint.rect(r, char.layout, { sx: motion.sx, sy: motion.sy });
    if (!d) continue;
    const cell =
      `<rect x="${d[0]}" y="${d[1]}" width="${d[2] - d[0]}" height="${d[3] - d[1]}" ` +
      `fill="${INK}" opacity="${Math.min(1, r.o).toFixed(3)}"/>`;
    if (Paint.isHole(r.role)) holes.push(cell.replace(`fill="${INK}"`, 'fill="black"'));
    else ink.push(cell);
  }
  const uid = `${char.id}-mask`;
  const mask = holes.length
    ? `<defs><mask id="${uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="${SIZE}" height="${SIZE}">` +
      `<rect width="${SIZE}" height="${SIZE}" fill="white"/>${holes.join("")}</mask></defs>` +
      `<g mask="url(#${uid})">${ink.join("")}</g>`
    : ink.join("");
  const [tx, ty] = translate(char, motion.x, motion.dy);
  return `<g transform="translate(${tx.toFixed(2)},${ty.toFixed(2)})">${mask}</g>`;
}

function bubbleSvg(text, center, opacity) {
  if (opacity <= 0.001) return "";
  const w = Math.max(260, text.length * 10 + 48);
  const x = center - w / 2;
  const top = 196;
  return `<g opacity="${opacity.toFixed(3)}">
    <rect x="${x.toFixed(2)}" y="${top}" width="${w}" height="54" rx="18" fill="${CARD}" stroke="${EDGE}"/>
    <path d="M ${(center - 9).toFixed(2)} ${top + 53} L ${center.toFixed(2)} ${top + 70} L ${(center + 9).toFixed(2)} ${top + 53} Z" fill="${CARD}"/>
    <text x="${center.toFixed(2)}" y="${top + 35}" text-anchor="middle" fill="${TEXT}"
      font-family="DejaVu Sans, sans-serif" font-size="18">${text}</text>
  </g>`;
}

function frameSvg(t, final) {
  const omiMotion = motionAt(omi, t);
  const ghostMotion = motionAt(ghostmi, t);
  const bubbles = final
    ? {
        omi: { text: omi.label, opacity: 1 },
        ghostmi: { text: ghostmi.label, opacity: 1 },
      }
    : bubbleState(t);
  const body = [
    `<text x="640" y="74" text-anchor="middle" fill="${TEXT}" font-family="DejaVu Sans, sans-serif" font-size="56" font-weight="bold">Omikomorebi</text>`,
    `<text x="640" y="112" text-anchor="middle" fill="${INK}" font-family="DejaVu Sans, sans-serif" font-size="22">A companion inside Omarchy</text>`,
    `<rect x="456" y="132" width="368" height="30" rx="15" fill="${CARD}" stroke="${EDGE}"/>`,
    `<text x="640" y="153" text-anchor="middle" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="14">QML · Hyprland · your default agent · local voice</text>`,
    bubbleSvg(bubbles.omi.text, omiMotion.x, bubbles.omi.opacity),
    bubbleSvg(bubbles.ghostmi.text, ghostMotion.x, bubbles.ghostmi.opacity),
    avatarSvg(omi, omiMotion),
    avatarSvg(ghostmi, ghostMotion),
    `<rect x="96" y="566" width="1088" height="50" rx="16" fill="${CARD}" stroke="${EDGE}"/>`,
    `<text x="640" y="598" text-anchor="middle" fill="${TEXT}" font-family="DejaVu Sans Mono, monospace" font-size="18">${INSTALL}</text>`,
  ];
  const bg = `<rect width="100%" height="100%" fill="${PAPER}"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH}" height="${HEIGHT}" viewBox="0 0 ${WIDTH} ${HEIGHT}">\n${bg}\n${body.join("\n")}\n</svg>\n`;
}

const events = [
  {
    t: FIRST_ANIMATION,
    run: () => {
      omi.player.set("peek");
      ghostmi.player.set("spin");
    },
  },
  {
    t: LISTENING,
    run: () => {
      omi.player.set("listening");
      ghostmi.player.set("listening");
    },
  },
  {
    t: IDLE_AGAIN,
    run: () => {
      omi.player.set("idle");
      ghostmi.player.set("idle");
    },
  },
  { t: GAZE_END, run: () => {
    omi.player.look(0, 0);
    ghostmi.player.look(0, 0);
  } },
];
for (const [index, turn] of turns.entries()) {
  const char = turn.speaker === "omi" ? omi : ghostmi;
  if (index === 0) {
    // Land the scowl with the bounce. Morphing from idle here cross-fades two
    // eye sets; an instant swap at the landing keeps the face clean.
    events.push({
      t: INWARD_AT,
      run: () => omi.player.set(turn.mode, { instant: true }),
    });
    // Omi keeps the scowl while Ghostmi answers; the next Omi turn replaces it.
    continue;
  }
  events.push({ t: turn.start, run: () => char.player.set(turn.mode) });
  // Omi's mind-blown turn overlaps the ghost's last line: let the shared laugh
  // take over instead of snapping to idle for a frame.
  if (turn.speaker === "omi" && turn.end > lastTurn.start) continue;
  events.push({ t: turn.end, run: () => char.player.set("idle") });
}
// Omi joins the laugh one beat after Ghostmi and drops it the moment the
// walk home starts; no new bubble, the script stays exactly as written.
events.push({ t: OMI_LAUGH_START, run: () => omi.player.set("laughing") });
events.push({ t: OMI_LAUGH_END, run: () => omi.player.set("idle") });
events.sort((a, b) => a.t - b.t);

function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit" });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} exited ${result.status}`);
}

fs.rmSync(frameDir, { recursive: true, force: true });
fs.mkdirSync(frameDir, { recursive: true });
let next = 0;
const total = Math.round(DURATION * FPS);
for (let i = 0; i <= total; i++) {
  const t = i / FPS;
  while (next < events.length && t >= events[next].t - 1e-9) events[next++].run();
  for (const char of characters) char.player.frame(t * 1000);
  if (t >= GAZE_START && t < GAZE_END) lookAtEachOther(t);
  const final = i === total;
  if (final) {
    for (const char of characters) {
      char.player.morph = null;
      char.player.t = 0;
      char.player._gaze = { from: [0, 0], to: [0, 0], p: 1 };
    }
  }
  const base = path.join(frameDir, `frame-${String(i).padStart(4, "0")}`);
  fs.writeFileSync(`${base}.svg`, frameSvg(t, final));
  run("rsvg-convert", ["-w", String(WIDTH), "-h", String(HEIGHT), "-o", `${base}.png`, `${base}.svg`]);
}

const first = fs.readFileSync(path.join(frameDir, "frame-0000.svg"), "utf8");
const last = fs.readFileSync(
  path.join(frameDir, `frame-${String(total).padStart(4, "0")}.svg`),
  "utf8",
);
if (first !== last) throw new Error("first and last frames differ");

run("ffmpeg", [
  "-y",
  "-framerate",
  String(FPS),
  "-i",
  path.join(frameDir, "frame-%04d.png"),
  "-filter_complex",
  "[0:v]split[a][b];[a]palettegen=max_colors=256:stats_mode=diff[p];[b][p]paletteuse=dither=none",
  "-loop",
  "0",
  out,
]);
const still = path.join(root, "preview.png");
fs.copyFileSync(path.join(frameDir, "frame-0000.png"), still);
if (!keepFrames) fs.rmSync(frameDir, { recursive: true, force: true });
console.log(
  `wrote ${out}: ${WIDTH}x${HEIGHT}, ${total + 1} frames, ${fs.statSync(out).size} bytes`,
);
console.log(`wrote ${still} from frame 0`);
