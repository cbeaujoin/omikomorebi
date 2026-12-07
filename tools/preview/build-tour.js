// Build `docs/assets/tour.gif`: a 30-second feature tour for the README.
//
//   node tools/preview/build-tour.js [--keep-frames]
//
// This is deliberately different from `preview.gif`, the social/marketplace
// card: the tour walks through the features instead of staging a conversation
// between the two characters. It still uses the official avatar player and the
// repo's shared Paint.js mapping, so the character is the one the shell draws.
// Needs `rsvg-convert` for rasterisation and `ffmpeg` for the indexed GIF.
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

const root = path.resolve(__dirname, "../..");
const out = path.join(root, "docs", "assets", "tour.gif");
const frameDir = path.join(
  process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache"),
  "omikomorebi/tour-gif",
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

const INK = "#a6e3a1";
const PAPER = "#11131a";
const CARD = "#191c26";
const EDGE = "#2b3040";
const TEXT = "#e6edf3";
const MUTED = "#9aa4b8";
const SIZE = 280;
const BASELINE = 606;
const BASE_X = 260;
const WIDTH = 1280;
const HEIGHT = 720;
const FPS = 12;
const DURATION = 30;
const FADE = 0.45;
const BUBBLE_FADE = 0.25;

const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, p) => a + (b - a) * p;
const easeInOut = (p) =>
  p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;

const read = (rel) => JSON.parse(fs.readFileSync(path.join(root, rel), "utf8"));

function makeCharacter(id, centerX) {
  const kit = read(`vendor/avatars/${id}/kit.json`);
  const player = new Omi(null, kit, { animate: true, bodyMotion: true });
  player.set("idle", { instant: true });
  player.frame(0);
  const layout = Paint.layout(SIZE, SIZE, kit.view, kit.grid);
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
    player,
    layout,
    localCenterX: (x0 + x1) / 2,
    localBottomY: y1,
    originalCenter: centerX,
  };
}

const ghost = makeCharacter("ghostmi", BASE_X);

function translate(centerX, dy = 0) {
  return [
    centerX - ghost.localCenterX,
    BASELINE + dy - ghost.localBottomY,
  ];
}

function avatarSvg(centerX, dy, sx = 1, sy = 1) {
  const rects = [];
  const holes = [];
  for (const r of ghost.player.rects()) {
    if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
    const d = Paint.rect(r, ghost.layout, {});
    if (!d) continue;
    const cell =
      `<rect x="${d[0]}" y="${d[1]}" width="${d[2] - d[0]}" height="${d[3] - d[1]}" ` +
      `fill="${INK}" opacity="${Math.min(1, r.o).toFixed(3)}"/>`;
    if (Paint.isHole(r.role)) holes.push(cell.replace(`fill="${INK}"`, 'fill="black"'));
    else rects.push(cell);
  }
  const uid = "tour-mask";
  const mask = holes.length
    ? `<defs><mask id="${uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="${SIZE}" height="${SIZE}">` +
      `<rect width="${SIZE}" height="${SIZE}" fill="white"/>${holes.join("")}</mask></defs>` +
      `<g mask="url(#${uid})">${rects.join("")}</g>`
    : rects.join("");
  const [tx, ty] = translate(centerX, dy);
  const px = tx + ghost.localCenterX;
  const py = ty + ghost.localBottomY;
  return `<g transform="translate(${px.toFixed(2)},${py.toFixed(2)}) scale(${sx.toFixed(3)},${sy.toFixed(3)}) translate(${(-ghost.localCenterX).toFixed(2)},${(-ghost.localBottomY).toFixed(2)})">${mask}</g>`;
}

function bubbleSvg(text, center, opacity, top) {
  if (opacity <= 0.001) return "";
  const w = Math.max(280, text.length * 10 + 52);
  const x = center - w / 2;
  return `<g opacity="${opacity.toFixed(3)}">
    <rect x="${x.toFixed(2)}" y="${top}" width="${w}" height="54" rx="18" fill="${CARD}" stroke="${EDGE}"/>
    <path d="M ${(center - 9).toFixed(2)} ${top + 53} L ${center.toFixed(2)} ${top + 70} L ${(center + 9).toFixed(2)} ${top + 53} Z" fill="${CARD}"/>
    <text x="${center.toFixed(2)}" y="${top + 35}" text-anchor="middle" fill="${TEXT}"
      font-family="DejaVu Sans, sans-serif" font-size="18">${text}</text>
  </g>`;
}

function stepBubble(t, start, end, text, center, top) {
  if (t < start || t >= end) return "";
  const fadeIn = start <= 0 ? 1 : clamp((t - start) / BUBBLE_FADE);
  const fadeOut = end >= DURATION ? 1 : clamp((end - t) / BUBBLE_FADE);
  return bubbleSvg(text, center, Math.min(fadeIn, fadeOut), top);
}

function captionSvg(text) {
  return `<text x="640" y="682" text-anchor="middle" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="20">${text}</text>`;
}

function windowsSvg() {
  return `<g opacity="0.9">
    <rect x="72" y="172" width="404" height="252" rx="14" fill="${CARD}" stroke="${EDGE}"/>
    <text x="92" y="202" fill="${MUTED}" font-family="DejaVu Sans Mono, monospace" font-size="14">terminal</text>
    <rect x="802" y="172" width="406" height="252" rx="14" fill="${CARD}" stroke="${EDGE}"/>
    <text x="822" y="202" fill="${MUTED}" font-family="DejaVu Sans Mono, monospace" font-size="14">browser</text>
  </g>`;
}

function barSvg(state) {
  const dot = state === "speaking" ? "#f0b37e" : state === "sleeping" ? MUTED : INK;
  return `<g>
    <rect x="968" y="34" width="240" height="48" rx="16" fill="${CARD}" stroke="${EDGE}"/>
    <circle cx="994" cy="58" r="7" fill="${dot}"/>
    <text x="1012" y="64" fill="${TEXT}" font-family="DejaVu Sans Mono, monospace" font-size="17">${state}</text>
    <text x="1192" y="64" text-anchor="end" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="13">bar widget</text>
  </g>`;
}

function pill(x, y, w, label, active = false) {
  return `<rect x="${x}" y="${y}" width="${w}" height="38" rx="19" fill="${active ? "#233027" : CARD}" stroke="${active ? INK : EDGE}"/>` +
    `<text x="${x + w / 2}" y="${y + 25}" text-anchor="middle" fill="${active ? INK : TEXT}" font-family="DejaVu Sans Mono, monospace" font-size="15">${label}</text>`;
}

function voiceBack(t) {
  const active = Math.floor(t * 3) % 3;
  const chips = [
    pill(430, 176, 130, "piper", active === 0),
    pill(575, 176, 130, "kokoro", active === 1),
    pill(720, 176, 130, "pocket", active === 2),
  ].join("");
  const bars = Array.from({ length: 17 }, (_, i) => {
    const h = 12 + 48 * Math.abs(Math.sin(t * 4 + i * 0.7));
    return `<rect x="${(440 + i * 24).toFixed(2)}" y="${(300 - h).toFixed(2)}" width="10" height="${h.toFixed(2)}" rx="5" fill="${INK}" opacity="0.8"/>`;
  }).join("");
  return chips + bars;
}

function settingsBack() {
  const rows = ["Look", "Movement", "Voice", "Agent"];
  const body = rows
    .map(
      (label, i) =>
        `<text x="430" y="${218 + i * 52}" fill="${TEXT}" font-family="DejaVu Sans, sans-serif" font-size="18">${label}</text>` +
        `<rect x="742" y="${196 + i * 52}" width="116" height="30" rx="15" fill="#233027" stroke="${INK}"/>` +
        `<text x="800" y="${217 + i * 52}" text-anchor="middle" fill="${INK}" font-family="DejaVu Sans Mono, monospace" font-size="13">on</text>`,
    )
    .join("");
  const steps = ["Look", "Move", "Behavior", "Voice", "Agent"]
    .map(
      (label, i) =>
        `<circle cx="${468 + i * 86}" cy="446" r="15" fill="${CARD}" stroke="${INK}"/>` +
        `<text x="${468 + i * 86}" y="451" text-anchor="middle" fill="${INK}" font-family="DejaVu Sans Mono, monospace" font-size="13">${i + 1}</text>` +
        `<text x="${468 + i * 86}" y="482" text-anchor="middle" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="12">${label}</text>`,
    )
    .join("");
  return `<g>
    <rect x="392" y="160" width="496" height="336" rx="20" fill="${CARD}" stroke="${EDGE}"/>
    <text x="430" y="190" fill="${MUTED}" font-family="DejaVu Sans Mono, monospace" font-size="14">Settings · 5-page wizard</text>
    ${body}
    ${steps}
  </g>`;
}

function moveBack() {
  const marks = [
    [268, 302, "smart follow"],
    [640, 302, "window corners"],
    [1012, 302, "whitespace"],
  ];
  return windowsSvg() + marks
    .map(
      ([x, y, label]) =>
        `<circle cx="${x}" cy="${y}" r="7" fill="${INK}" opacity="0.7"/>` +
        `<text x="${x}" y="${y + 26}" text-anchor="middle" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="13">${label}</text>`,
    )
    .join("");
}

const hops = [
  { start: 15.3, dur: 1.1, from: BASE_X, to: 640 },
  { start: 16.9, dur: 1.1, from: 640, to: 1010 },
  { start: 18.5, dur: 1.1, from: 1010, to: BASE_X },
];

function motionAt(t) {
  if (t < 15.3 || t >= 19.6) return { x: BASE_X, dy: 0, sx: 1, sy: 1 };
  for (const hop of hops) {
    if (t < hop.start) break;
    if (t < hop.start + hop.dur) {
      const p = (t - hop.start) / hop.dur;
      const land = p > 0.82 ? (p - 0.82) / 0.18 : 0;
      return {
        x: lerp(hop.from, hop.to, easeInOut(p)),
        dy: -10 * Math.sin(Math.PI * p),
        sx: 1 - 0.1 * (1 - land),
        sy: 1 + 0.16 * (1 - land),
      };
    }
  }
  return { x: BASE_X, dy: 0, sx: 1, sy: 1 };
}

function stateAt(t) {
  if (t < 4.8) return "idle";
  if (t < 6.7) return "listening";
  if (t < 8) return "thinking";
  if (t < 15) return "speaking";
  if (t < 28.2) return t >= 25 ? "sleeping" : "idle";
  return "idle";
}

function modeAt(t) {
  if (t < 3.6) return "idle";
  if (t < 4.8) return "peek";
  if (t < 5.4) return "idle";
  if (t < 6.7) return "listening";
  if (t < 8) return "thinking";
  if (t < 15) return "speaking";
  if (t < 28.2) return t >= 25 ? "sleeping" : "idle";
  return "idle";
}

// Each window is [start, end]; the first scene reappears at the end so the
// loop's last frame is exactly its first frame.
const scenes = [
  {
    windows: [[0, 4.8], [29.55, DURATION]],
    back: () => windowsSvg() + barSvg("idle"),
    front: (t) =>
      stepBubble(t, 0, 3.5, "Hi, I'm Ghostmi.", BASE_X, 216) +
      captionSvg("Lives in your shell — QML overlay + bar widget"),
  },
  {
    windows: [[4.8, 10.2]],
    back: (t) => windowsSvg() + barSvg(stateAt(t)),
    front: (t) =>
      stepBubble(t, 4.8, 6.6, "What's on my desktop?", BASE_X, 216) +
      stepBubble(t, 6.8, 8, "Thinking…", BASE_X, 216) +
      stepBubble(t, 8.2, 10.2, "Three terminals, a browser, and me.", BASE_X, 216) +
      captionSvg("One dedicated conversation with your default agent"),
  },
  {
    windows: [[10.2, 15]],
    back: (t) => voiceBack(t) + barSvg("speaking"),
    front: (t) =>
      stepBubble(t, 10.7, 14.7, "Hello, I am Ghostmi.", BASE_X, 350) +
      captionSvg("piper · Kokoro · Pocket — local voices, only when you ask"),
  },
  {
    windows: [[15, 20]],
    back: () => moveBack() + barSvg("idle"),
    front: () => captionSvg("Seven places, seven motion styles — you pick the rules"),
  },
  {
    windows: [[20, 25]],
    back: () => settingsBack() + barSvg("idle"),
    front: () => captionSvg("A first-run wizard, then Settings whenever you want"),
  },
  {
    windows: [[25, 29.55]],
    back: (t) => windowsSvg() + barSvg(t < 28.2 ? "sleeping" : "idle"),
    front: (t) =>
      (t < 28.2
        ? `<text x="${(BASE_X + 150).toFixed(2)}" y="350" fill="${MUTED}" font-family="DejaVu Sans, sans-serif" font-size="26">z z z</text>`
        : stepBubble(t, 28.2, 29.4, "Back when you need me.", BASE_X, 216)) +
      captionSvg("Sleep, standing mutes and media get out of the way"),
  },
];

function sceneOpacity(t, [start, end]) {
  // Fades straddle each boundary so there is no empty frame between scenes.
  const fadeInStart = start <= 0 ? -Infinity : start - FADE;
  const fadeOutEnd = end >= DURATION ? Infinity : end + FADE;
  if (t < fadeInStart || t >= fadeOutEnd) return 0;
  const fadeIn = start <= 0 || t >= start ? 1 : clamp((t - fadeInStart) / FADE);
  const fadeOut = end >= DURATION || t <= end ? 1 : clamp((fadeOutEnd - t) / FADE);
  return Math.min(fadeIn, fadeOut);
}

function layers(t, select) {
  return scenes
    .map((scene) => {
      const opacity = Math.max(...scene.windows.map((w) => sceneOpacity(t, w)));
      if (opacity <= 0.001) return "";
      const body = scene[select](t);
      return body ? `<g opacity="${opacity.toFixed(3)}">${body}</g>` : "";
    })
    .join("\n");
}

function frameSvg(t) {
  const motion = motionAt(t);
  const body = [
    `<rect width="100%" height="100%" fill="${PAPER}"/>`,
    `<text x="640" y="78" text-anchor="middle" fill="${TEXT}" font-family="DejaVu Sans, sans-serif" font-size="52" font-weight="bold">Omikomorebi</text>`,
    `<text x="640" y="118" text-anchor="middle" fill="${INK}" font-family="DejaVu Sans, sans-serif" font-size="20">A 30-second tour</text>`,
    layers(t, "back"),
    avatarSvg(motion.x, motion.dy, motion.sx, motion.sy),
    layers(t, "front"),
  ];
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH}" height="${HEIGHT}" viewBox="0 0 ${WIDTH} ${HEIGHT}">\n${body.join("\n")}\n</svg>\n`;
}

function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit" });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} exited ${result.status}`);
}

fs.rmSync(frameDir, { recursive: true, force: true });
fs.mkdirSync(frameDir, { recursive: true });
let lastMode = ghost.player.mode;
const total = Math.round(DURATION * FPS);
for (let i = 0; i <= total; i++) {
  const t = i / FPS;
  const final = i === total;
  const mode = final ? "idle" : modeAt(t);
  if (mode !== lastMode) {
    ghost.player.set(mode, { instant: true });
    lastMode = mode;
  }
  if (final) {
    // Match the first frame exactly, including the player's loop phase.
    ghost.player.morph = null;
    ghost.player.t = 0;
    ghost.player._sync = null;
    ghost.player._gaze = { from: [0, 0], to: [0, 0], p: 1 };
  }
  ghost.player.frame(final ? 0 : t * 1000);
  const base = path.join(frameDir, `frame-${String(i).padStart(4, "0")}`);
  fs.writeFileSync(`${base}.svg`, final ? frameSvg(0) : frameSvg(t));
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
if (!keepFrames) fs.rmSync(frameDir, { recursive: true, force: true });
console.log(
  `wrote ${out}: ${WIDTH}x${HEIGHT}, ${total + 1} frames, ${fs.statSync(out).size} bytes`,
);
