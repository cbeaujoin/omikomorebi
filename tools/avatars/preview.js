// Preview sheets for the avatar packs.
//
//   node tools/avatars/preview.js [--out DIR] [--pack ghostmi|omi|all]
//                                 [--size 240] [--png]
//
// Writes one contact sheet with every mode at rest, and one strip per mode
// with five frames across its own loop. The rects go through
// `qml/plugins/avatar/Paint.js`, the same mapping the shell uses, so a sheet is
// what the canvas draws rather than an idealised version of the kit.
//
// Nothing is committed: the default folder is outside the repository. Pass
// --png to also rasterise with rsvg-convert when it is installed.
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

const root = path.resolve(__dirname, "../..");
const Omi = require(path.join(root, "vendor/avatars/lib/omi.js"));

const paintSource = fs
  .readFileSync(path.join(root, "qml/plugins/avatar/Paint.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Paint = new Function(paintSource + "\n;return { cellSize, layout, rect, isHole };")();

const INK = "#a6e3a1";
const PAPER = "#11131a";
const CARD = "#191c26";
const EDGE = "#2b3040";
const LABEL = "#cdd6f4";
const MUTED = "#6b7385";

function option(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] !== undefined ? process.argv[i + 1] : fallback;
}

const outDir = path.resolve(option("--out", path.join(os.tmpdir(), "omikomorebi-previews")));
const cellSize = Math.max(64, Math.min(480, parseInt(option("--size", "240"), 10) || 240));
const which = option("--pack", "all");
const wantPng = process.argv.includes("--png");

function read(rel) {
  return JSON.parse(fs.readFileSync(path.join(root, rel), "utf8"));
}

function escape(text) {
  return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

// One cell: a rounded card, the character at the cell's inner size, a label.
function drawCell(x, y, size, kit, rects, label, note) {
  const pad = 8;
  // Keep the bottom of the cell for the label, so it never sits on the hem.
  const inner = size - pad * 2 - 18;
  const l = Paint.layout(inner, inner, kit.view, kit.grid);
  const parts = [`<g transform="translate(${x},${y})">`];
  parts.push(`<rect width="${size}" height="${size}" rx="10" fill="${CARD}" stroke="${EDGE}"/>`);
  parts.push(`<g transform="translate(${pad},${pad})">`);
  // Holes are cutouts in the solid body: collect them and mask the ink group,
  // exactly as the QML canvas erases them with destination-out. This keeps
  // the sheet an honest preview instead of filling the eyes with ink.
  const ink = [];
  const holes = [];
  for (const r of rects) {
    if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
    const d = Paint.rect(r, l, {});
    if (!d) continue;
    const cell =
      `<rect x="${d[0]}" y="${d[1]}" width="${d[2] - d[0]}" height="${d[3] - d[1]}" ` +
      `fill="${INK}" opacity="${Math.min(1, r.o).toFixed(3)}"/>`;
    if (Paint.isHole(r.role)) {
      holes.push(
        `<rect x="${d[0]}" y="${d[1]}" width="${d[2] - d[0]}" height="${d[3] - d[1]}" ` +
        `fill="black" opacity="${Math.min(1, r.o).toFixed(3)}"/>`
      );
    } else {
      ink.push(cell);
    }
  }
  if (holes.length) {
    const id = `hole-${x}-${y}`;
    parts.push(
      `<defs><mask id="${id}" maskUnits="userSpaceOnUse" x="0" y="0" ` +
      `width="${inner}" height="${inner}">` +
      `<rect width="${inner}" height="${inner}" fill="white"/>` +
      holes.join("") +
      `</mask></defs>`
    );
    parts.push(`<g mask="url(#${id})">${ink.join("")}</g>`);
  } else {
    parts.push(ink.join(""));
  }
  parts.push("</g>");
  const labelY = size - 24;
  parts.push(
    `<text x="${size / 2}" y="${labelY}" fill="${LABEL}" font-family="monospace" ` +
    `font-size="11" text-anchor="middle">${escape(label)}</text>`
  );
  if (note) {
    parts.push(
      `<text x="${size / 2}" y="${labelY + 13}" fill="${MUTED}" font-family="monospace" ` +
      `font-size="9" text-anchor="middle">${escape(note)}</text>`
    );
  }
  parts.push("</g>");
  return parts.join("\n");
}

function write(name, width, height, body) {
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" ` +
    `viewBox="0 0 ${width} ${height}">\n` +
    `<rect width="100%" height="100%" fill="${PAPER}"/>\n${body.join("\n")}\n</svg>\n`;
  const file = path.join(outDir, name + ".svg");
  fs.writeFileSync(file, svg);
  return file;
}

function raster(file) {
  if (!wantPng) return null;
  const png = file.replace(/\.svg$/, ".png");
  const result = spawnSync("rsvg-convert", ["-o", png, file], { stdio: "pipe" });
  if (result.error) return null;
  return result.status === 0 ? png : null;
}

function framesFor(kit, mode) {
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  const playerMode = player.modes[mode.id];
  if (!playerMode) return [0];
  // A mode's body animation is its signature move (the bob, the hop, the
  // spin); sample that loop, not the longest blink or wave, so a one-turn
  // mode shows rest → turn → rest instead of two unrelated phases.
  const body = kit.animations[playerMode.anim];
  const bodyLoop = body
    ? (Number(body.rest) || 0) + (Number(body.duration) || 0)
    : 0;
  const loop = bodyLoop > 0 ? bodyLoop : (player.loopSeconds(mode.id) || 1);
  return [0, 0.25, 0.5, 0.75, 1].map((part) => part * loop);
}

function sheet(id) {
  const kit = read(`vendor/avatars/${id}/kit.json`);
  const app = read(`vendor/avatars/${id}/app.json`);
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  const modes = kit.modes || [];
  const files = [];

  // Every mode at rest, six across.
  const cell = Math.min(cellSize, 160);
  const cols = 6;
  const rows = Math.max(1, Math.ceil(modes.length / cols));
  const gap = 8;
  const width = cols * cell + (cols + 1) * gap;
  const height = rows * cell + (rows + 1) * gap + 24;
  const body = [
    `<text x="${gap}" y="18" fill="${LABEL}" font-family="monospace" font-size="12">` +
    `${escape(app.name || id)} — ${modes.length} modes, at rest</text>`
  ];
  modes.forEach((mode, i) => {
    const x = gap + (i % cols) * (cell + gap);
    const y = 24 + gap + Math.floor(i / cols) * (cell + gap);
    const rects = player.modeRects(player.modes[mode.id], 0);
    body.push(drawCell(x, y, cell, kit, rects, mode.id));
  });
  files.push(write(`${id}-modes`, width, height, body));

  // One strip per mode: five frames across its loop.
  for (const mode of modes) {
    const times = framesFor(kit, mode);
    const stripWidth = times.length * cellSize + (times.length + 1) * gap;
    const stripHeight = cellSize + gap * 2 + 24;
    const strip = [
      `<text x="${gap}" y="18" fill="${LABEL}" font-family="monospace" font-size="12">` +
      `${escape(app.name || id)} / ${escape(mode.id)} — ${escape(mode.label || "")}</text>`
    ];
    times.forEach((t, i) => {
      const rects = player.modeRects(player.modes[mode.id], t);
      strip.push(drawCell(gap + i * (cellSize + gap), 24 + gap, cellSize, kit, rects,
        `${mode.id} ${t.toFixed(2)}s`));
    });
    files.push(write(`${id}-${mode.id}`, stripWidth, stripHeight, strip));
  }
  return files;
}

function main() {
  fs.mkdirSync(outDir, { recursive: true });
  const index = read("vendor/avatars/index.json");
  const ids = (index.avatars || [])
    .map((entry) => entry.id)
    .filter((id) => which === "all" || which === id);
  if (ids.length === 0) {
    console.log(`no pack matches --pack ${which}; installed: ${(index.avatars || []).map((e) => e.id).join(", ")}`);
    process.exit(1);
  }
  let count = 0;
  for (const id of ids) {
    for (const file of sheet(id)) {
      console.log(file);
      const png = raster(file);
      if (png) console.log(png);
      count++;
    }
  }
  console.log(`${count} sheet(s) in ${outDir}${wantPng ? " (png where rsvg-convert is installed)" : ""}`);
}

main();
