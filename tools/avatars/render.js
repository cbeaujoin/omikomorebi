// Render checks for the avatar packs.
//
//   node tools/avatars/render.js            the checks (also run by check.js)
//   node tools/avatars/render.js --probe    the peek top-line measurement
//
// The kit data can be structurally valid and still draw nothing: a piece can
// fall outside the view, a mode can go blank at a loop boundary, or a thin
// frame can collapse below one device pixel at a small size. These checks run
// the official player over every mode, one full loop of its own animations,
// and the morph in and out of it, then map every rect exactly the way
// `qml/plugins/avatar/Paint.js` maps it on screen.
//
// The sizes are the ones the app really uses: the bar face (22, with the
// thicker frame), the Settings preview (64), and the overlay's presets and
// resize range (120–400).
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const Omi = require(path.join(root, "vendor/avatars/lib/omi.js"));

// The shared paint code is a QML library: strip the pragma to load it here.
const paintSource = fs
  .readFileSync(path.join(root, "qml/plugins/avatar/Paint.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Paint = new Function(paintSource + "\n;return { cellSize, layout, rect, isHole };")();

const SIZES = [
  { px: 22, thickFrame: true }, // the bar face, where 10 units are half a pixel
  { px: 64 }, // the Settings preview
  { px: 120 }, // the overlay's smallest resize
  { px: 160 },
  { px: 210 },
  { px: 240 },
  { px: 260 },
  { px: 320 },
  { px: 400 }, // the overlay's largest resize
];

const EPS = 0.001;
const VIEW_TOLERANCE = 0.5;

function read(rel) {
  return JSON.parse(fs.readFileSync(path.join(root, rel), "utf8"));
}

function visible(rects) {
  return rects.filter((r) => r.o > EPS && r.w > 0 && r.h > 0);
}

function roles(rects) {
  const set = new Set();
  for (const r of rects) set.add(r.role);
  return set;
}

// Every frame worth checking for one mode: rest, one full loop, then the morph
// from idle (and back, when this is not idle itself).
function framesFor(kit, modeId, idleId) {
  const frames = [];
  const player = new Omi(null, kit, { animate: true, bodyMotion: true });
  player.set(modeId, { instant: true });
  player.frame(0);
  frames.push({ kind: "rest", t: 0, rects: player.rects() });
  const loop = player.loopSeconds(modeId) || 0;
  for (let ms = 50; ms <= loop * 1000 + 50; ms += 50) {
    player.frame(ms);
    frames.push({ kind: "loop", t: ms / 1000, rects: player.rects() });
  }
  if (modeId === idleId) return frames;

  const morph = new Omi(null, kit, { animate: true, bodyMotion: true });
  morph.set(idleId, { instant: true });
  morph.frame(0);
  const span = (kit.morph.duration + kit.morph.stagger) * 1000;
  morph.set(modeId);
  let ms = 0;
  for (; ms <= span + 200; ms += 16) {
    morph.frame(ms);
    frames.push({ kind: "morph-in", t: ms / 1000, rects: morph.rects() });
  }
  morph.set(idleId);
  for (; ms <= span * 2 + 400; ms += 16) {
    morph.frame(ms);
    frames.push({ kind: "morph-out", t: ms / 1000, rects: morph.rects() });
  }
  return frames;
}

// A frame as the canvas would fill it: every rect mapped at every real size.
function mapped(frame, kit, size) {
  const l = Paint.layout(size.px, size.px, kit.view, kit.grid);
  const out = [];
  for (const r of visible(frame.rects)) {
    const grow = size.thickFrame && r.role === "frame" ? 5 : 0;
    const d = Paint.rect(r, l, { sx: 1, sy: 1, grow: grow });
    if (!d) continue;
    out.push({ r: r, d: d, w: d[2] - d[0], h: d[3] - d[1] });
  }
  return out;
}

// A `spin` mode is a turn around the vertical axis, not a melt: the horizontal
// extent must collapse at the animation's midpoint while the height stays
// (almost) the same. Checked on the kit frames, before Paint's one-pixel
// clamp, so a vanished edge is a pass, not a missing frame.
function checkSpin(kit, mode, id, problem) {
  const anim = kit.animations[mode.anim];
  if (!anim) return;
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  const extent = (t) => {
    const rects = player.modeRects(player.modes[mode.id], t);
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const r of rects) {
      x0 = Math.min(x0, r.x); x1 = Math.max(x1, r.x + r.w);
      y0 = Math.min(y0, r.y); y1 = Math.max(y1, r.y + r.h);
    }
    return x0 === Infinity ? null : { w: x1 - x0, h: y1 - y0 };
  };
  const rest = extent(0);
  const mid = (Number(anim.rest) || 0) + (Number(anim.duration) || 0) / 2;
  const edge = extent(mid);
  if (!rest || !edge) return;
  if (edge.w > rest.w * 0.2)
    problem(`${id}/${mode.id}: the turn only narrows to ${Math.round(edge.w)} of ${Math.round(rest.w)} units`);
  if (edge.h < rest.h * 0.9)
    problem(`${id}/${mode.id}: the turn melts vertically (${Math.round(edge.h)} of ${Math.round(rest.h)} units)`);
}

function checkPaint(fail) {
  const view = [-70, -70, 440, 440];
  const grid = 20;
  const l = Paint.layout(22, 22, view, grid);
  if (l.cell !== 1) fail(`Paint: a 22 px face should use one-unit cells, got ${l.cell}`);
  if (l.px !== 11 || l.py !== 22) fail("Paint: the squash origin should be the bottom centre");

  // The contract the peek bug broke: a frame never falls below one pixel.
  const frame = { x: 40, y: 10, w: 210, h: 10, role: "frame" };
  const line = Paint.rect(frame, l, { sx: 1, sy: 0.01 });
  if (!line || line[3] - line[1] < 1) fail("Paint: a frame piece collapsed below one pixel");
  // Every other role is allowed to disappear rather than grow a fake pixel.
  const eye = { x: 110, y: 70, w: 20, h: 60, role: "eye" };
  if (Paint.rect(eye, l, { sx: 1, sy: 0.01 }) !== null)
    fail("Paint: a non-frame piece should vanish when it collapses");

  const half = Paint.layout(240, 240, view, grid);
  if (half.cell !== 10) fail(`Paint: a 240 px face should use 10-unit cells, got ${half.cell}`);
  const body = { x: 40, y: 10, w: 200, h: 200, role: "frame" };
  const plain = Paint.rect(body, half, {});
  const thick = Paint.rect(body, half, { grow: 5 });
  if ((thick[2] - thick[0]) - (plain[2] - plain[0]) !== 5)
    fail("Paint: the bar's frame growth is not 5 kit units a side");
  for (const value of plain.concat(thick)) {
    if (!Number.isInteger(value)) fail("Paint: mapped edges must be whole pixels");
  }

  // At a fractional scale every edge is a whole *device* pixel, so every
  // bar of the same kit width is the same device width (logical snapping
  // gave 14 and 15 px bars at 1.6).
  const bar = { x: 40, y: 10, w: grid, h: grid, role: "frame" };
  for (const dpr of [1.25, 1.5, 1.6, 2]) {
    for (const px of [160, 200, 240, 280, 320]) {
      const l = Paint.layout(px, px, view, grid, dpr);
      const widths = new Set();
      for (let step = 0; step < 12; step++) {
        const d = Paint.rect({ ...bar, x: bar.x + step * grid, y: bar.y + step * grid }, l, {});
        for (const v of d) {
          if (Math.abs(v * dpr - Math.round(v * dpr)) > 1e-9)
            fail(`Paint: an edge at dpr ${dpr}, ${px} px is not a whole device pixel`);
        }
        widths.add(Math.round((d[2] - d[0]) * dpr));
        widths.add(Math.round((d[3] - d[1]) * dpr));
      }
      if (widths.size !== 1)
        fail(`Paint: bars at dpr ${dpr}, ${px} px come out ${[...widths].join("/")} device px`);
    }
  }
  const tiny = Paint.layout(22, 22, view, grid, 1.6);
  const hair = Paint.rect(frame, tiny, { sx: 1, sy: 0.01 });
  if (!hair || Math.round((hair[3] - hair[1]) * 1.6) < 1)
    fail("Paint: at dpr 1.6 a frame piece collapsed below one device pixel");
}

function check(fail, warn) {
  const problems = [];
  const warnings = [];
  const problem = (message) => problems.push(message);
  const warning = (message) => warnings.push(message);

  let packs = 0;
  let modes = 0;
  let frames = 0;

  checkPaint(problem);

  const index = read("vendor/avatars/index.json");
  const ids = (index.avatars || []).map((entry) => entry.id);
  for (const id of ids) {
    const kit = read(`vendor/avatars/${id}/kit.json`);
    const app = read(`vendor/avatars/${id}/app.json`);
    const idleId = (app.state_faces || {}).idle || "idle";
    packs++;

    const faces = new Set();
    for (const [state, mode] of Object.entries(app.state_faces || {})) {
      if (state !== "offline") faces.add(mode);
    }
    for (const pool of Object.values(app.idle_moods || {})) {
      for (const mode of pool) faces.add(mode);
    }

    // The anchors the QML effects use must be inside the view, and a box has
    // to have two ordered corners.
    const view = kit.view;
    for (const [name, q] of Object.entries(app.anchors || {})) {
      if (!Array.isArray(q)) continue;
      if (![2, 4].includes(q.length)) {
        problem(`${id}: anchor ${name} is not a point or a box`);
        continue;
      }
      for (const [i, value] of q.entries()) {
        if (!Number.isFinite(value)) problem(`${id}: anchor ${name}[${i}] is not a number`);
      }
      if (q.length === 4 && !(q[0] < q[2] && q[1] < q[3]))
        problem(`${id}: anchor ${name} has unordered corners`);
      const x1 = q.length === 4 ? q[2] : q[0];
      const y1 = q.length === 4 ? q[3] : q[1];
      if (q[0] < view[0] || q[1] < view[1] || x1 > view[0] + view[2] || y1 > view[1] + view[3])
        problem(`${id}: anchor ${name} is outside the view`);
    }

    // A mouth box must sit on the idle body, or the QML diamond floats off it.
    const mouth = (app.anchors || {}).mouth;
    if (Array.isArray(mouth) && mouth.length === 4) {
      const restPlayer = new Omi(null, kit, { animate: false, bodyMotion: false });
      const rest = visible(restPlayer.modeRects(restPlayer.modes[idleId], 0));
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const r of rest) {
        if (r.role !== "frame") continue;
        x0 = Math.min(x0, r.x); y0 = Math.min(y0, r.y);
        x1 = Math.max(x1, r.x + r.w); y1 = Math.max(y1, r.y + r.h);
      }
      if (x0 !== Infinity &&
          (mouth[0] < x0 || mouth[1] < y0 || mouth[2] > x1 || mouth[3] > y1))
        warning(`${id}: the mouth anchor leaves the idle body`);
    }

    for (const mode of kit.modes) {
      modes++;
      let sawEye = false;
      let sawExtra = false;
      const overflow = new Set();
      for (const frame of framesFor(kit, mode.id, idleId)) {
        frames++;
        if (frame.rects.length === 0) {
          problem(`${id}/${mode.id} ${frame.kind} t=${frame.t.toFixed(2)}: no rects at all`);
          continue;
        }
        for (const r of visible(frame.rects)) {
          for (const key of ["x", "y", "w", "h", "o"]) {
            if (!Number.isFinite(r[key]))
              problem(`${id}/${mode.id} ${frame.kind} t=${frame.t.toFixed(2)}: ${r.role} has a non-finite ${key}`);
          }
          if (r.o > 1 + EPS)
            problem(`${id}/${mode.id} ${frame.kind} t=${frame.t.toFixed(2)}: opacity ${r.o}`);
          // Effects may hang off the view (Omi's confetti); the body may not.
          // The official pack lets the body drift a few units during a morph,
          // so only a gross placement error is a failure.
          const vx0 = view[0] - VIEW_TOLERANCE, vy0 = view[1] - VIEW_TOLERANCE;
          const vx1 = view[0] + view[2] + VIEW_TOLERANCE;
          const vy1 = view[1] + view[3] + VIEW_TOLERANCE;
          const over = Math.max(
            vx0 - r.x,
            vy0 - r.y,
            r.x + r.w - vx1,
            r.y + r.h - vy1
          );
          if (over > 0) {
            if (over > 80 && r.role === "frame")
              problem(`${id}/${mode.id}: the body is ${Math.round(over)} units off the view`);
            else if (!overflow.has(r.role)) {
              overflow.add(r.role);
              warning(
                `${id}/${mode.id}: ${r.role} pieces reach ${Math.round(over)} units outside the view`
              );
            }
          }
        }
        for (const size of SIZES) {
          const parts = mapped(frame, kit, size);
          let ink = 0;
          for (const part of parts) {
            ink += part.w * part.h;
            // Paint.rect guarantees this for frame pieces; a regression here
            // would make the peek squash blink, so check the outcome too.
            if (part.r.role === "frame" && (part.w < 1 || part.h < 1))
              problem(
                `${id}/${mode.id} ${frame.kind} t=${frame.t.toFixed(2)} at ${size.px}px: ` +
                `a frame piece is ${part.w}x${part.h}`
              );
          }
          if (ink === 0)
            problem(
              `${id}/${mode.id} ${frame.kind} t=${frame.t.toFixed(2)} at ${size.px}px: nothing visible`
            );
        }
        if (frame.kind === "rest") {
          const have = roles(visible(frame.rects));
          // A knockout face is drawn as holes in the body, not ink.
          sawEye = sawEye || have.has("eye") || have.has("hole");
          sawExtra = sawExtra || have.has("extra");
        }
      }
      if (faces.has(mode.id) && !sawEye && !sawExtra)
        warning(`${id}/${mode.id}: a face with neither eyes nor a face effect`);
      if (mode.id === "spin") checkSpin(kit, mode, id, problem);
    }
  }

  for (const message of problems.slice(0, 20)) fail(message);
  if (problems.length > 20) fail(`${problems.length - 20} more render problem(s); first 20 shown`);
  for (const message of warnings.slice(0, 10)) warn(message);
  if (warnings.length > 10) warn(`${warnings.length - 10} more render warning(s)`);

  return { packs, modes, frames, problems: problems.length, warnings: warnings.length };
}

// The measurement behind the peek fix: the head's top line at every real size.
function probe() {
  const kit = read("vendor/avatars/ghostmi/kit.json");
  const lines = [];
  for (const size of SIZES) {
    const l = Paint.layout(size.px, size.px, kit.view, kit.grid);
    let minimum = Infinity;
    let raw = Infinity;
    // A fresh player per size: the peek animation is one 4 s loop, and a
    // player's own clock carries over between runs.
    const player = new Omi(null, kit, { animate: true, bodyMotion: true });
    player.set("peek", { instant: true });
    player.frame(0);
    for (let ms = 0; ms <= 4000; ms += 40) {
      if (ms) player.frame(ms);
      const rects = visible(player.rects());
      let top = null;
      for (const r of rects) {
        if (r.role === "frame" && (!top || r.y < top.y)) top = r;
      }
      if (!top) continue;
      const grow = size.thickFrame ? 5 : 0;
      const d = Paint.rect(top, l, { sx: 1, sy: 1, grow: grow });
      minimum = Math.min(minimum, d ? d[3] - d[1] : 0);
      const rx = top.x - grow, ry = top.y - grow;
      const rw = top.w + grow * 2, rh = top.h + grow * 2;
      const y0 = Math.round(l.py + (ry * l.s + l.oy - l.py));
      const y1 = Math.round(l.py + ((ry + rh) * l.s + l.oy - l.py));
      raw = Math.min(raw, y1 - y0);
    }
    lines.push({ size, minimum, raw });
  }
  console.log("peek: the head's top line, minimum device pixels over one animation");
  for (const line of lines) {
    const thick = line.size.thickFrame ? ", thick frame" : "";
    console.log(
      `  ${String(line.size.px).padStart(3)} px  drawn ${line.minimum}  ` +
      `(unclamped ${Math.max(0, line.raw)}${thick})`
    );
  }
  return lines;
}

if (require.main === module) {
  if (process.argv.includes("--probe")) {
    probe();
  } else {
    let failed = 0;
    const result = check(
      (message) => { failed++; console.log(`FAIL ${message}`); },
      (message) => console.log(`WARN ${message}`)
    );
    if (failed) {
      console.log(`${result.problems} render problem(s)`);
      process.exit(1);
    }
    console.log(
      `ok: ${result.packs} pack(s), ${result.modes} mode(s), ` +
      `${result.frames} sampled frame(s), no render problems`
    );
  }
}

module.exports = { check, probe, framesFor, checkPaint };
