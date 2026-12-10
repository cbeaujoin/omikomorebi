// Builds Ghostmi's kit and the QML-facing kit bundle.
//
//   node tools/avatars/build.js           write the files
//   node tools/avatars/build.js --check   fail if the files are stale
//
// The source is tools/avatars/sources/ghostmi.js. The shipped files are
// vendor/avatars/ghostmi/kit.json (omi-kit v1), app.json (our tables), and
// conformance.json (a sample of the official player for this kit). Every kit
// is also bundled into vendor/avatars/kits.js so the QML side can switch
// characters synchronously, without a FileView reload dance.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = require("./sources/ghostmi.js");
const Omi = require(path.join(root, "vendor/avatars/lib/omi.js"));

const AVATARS = path.join(root, "vendor/avatars");

function fail(message) {
  throw new Error(message);
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validateKit(kit, id) {
  if (!isObject(kit)) fail(`${id}: kit is not an object`);
  if (kit.format !== "omi-kit") fail(`${id}: format must be "omi-kit"`);
  if (kit.version !== 1) fail(`${id}: version must be 1`);
  if (!(kit.grid > 0)) fail(`${id}: grid must be positive`);
  if (!Array.isArray(kit.view) || kit.view.length !== 4)
    fail(`${id}: view must be [x, y, w, h]`);
  if (!Array.isArray(kit.roles) || kit.roles.length === 0)
    fail(`${id}: roles is empty`);
  const roles = new Set(kit.roles);
  if (!isObject(kit.morph)) fail(`${id}: morph is missing`);
  if (!isObject(kit.animations)) fail(`${id}: animations is missing`);
  if (!Array.isArray(kit.modes) || kit.modes.length === 0)
    fail(`${id}: modes is empty`);

  const ids = new Set();
  for (const mode of kit.modes) {
    if (!isObject(mode)) fail(`${id}: a mode is not an object`);
    if (!mode.id) fail(`${id}: a mode has no id`);
    if (ids.has(mode.id)) fail(`${id}: duplicate mode "${mode.id}"`);
    ids.add(mode.id);
    if (!mode.label) fail(`${id}/${mode.id}: no label`);
    if (!Array.isArray(mode.pieces)) fail(`${id}/${mode.id}: no pieces`);
    if (!Array.isArray(mode.bounds) || mode.bounds.length !== 4)
      fail(`${id}/${mode.id}: bounds must be [x, y, w, h]`);
    for (const piece of mode.pieces) {
      for (const key of ["x", "y", "w", "h"]) {
        if (typeof piece[key] !== "number" || !Number.isFinite(piece[key]))
          fail(`${id}/${mode.id}: piece has no numeric ${key}`);
      }
      if (piece.w <= 0 || piece.h <= 0)
        fail(`${id}/${mode.id}: piece is empty`);
      if (!roles.has(piece.role))
        fail(`${id}/${mode.id}: unknown role "${piece.role}"`);
      if (piece.anim && !kit.animations[piece.anim])
        fail(`${id}/${mode.id}: unknown animation "${piece.anim}"`);
    }
    if (mode.anim && !kit.animations[mode.anim])
      fail(`${id}/${mode.id}: unknown body animation "${mode.anim}"`);
  }
  return ids;
}

function validateApp(app, kitIds, id) {
  if (!isObject(app)) fail(`${id}: app is not an object`);
  if (app.id !== id) fail(`${id}: app.id is "${app.id}"`);
  for (const [state, mode] of Object.entries(app.state_faces || {})) {
    if (!kitIds.has(mode))
      fail(`${id}: state_faces.${state} names unknown mode "${mode}"`);
  }
  const stateFaces = new Set(Object.values(app.state_faces || {}));
  const seen = new Set();
  for (const [level, moods] of Object.entries(app.idle_moods || {})) {
    if (!Array.isArray(moods)) fail(`${id}: idle_moods.${level} is not a list`);
    for (const mood of moods) {
      if (!kitIds.has(mood))
        fail(`${id}: idle_moods.${level} names unknown mode "${mood}"`);
      if (stateFaces.has(mood))
        fail(`${id}: idle_moods.${level} uses state face "${mood}"`);
      if (seen.has(mood))
        fail(`${id}: idle mood "${mood}" is listed twice`);
      seen.add(mood);
    }
  }
  if (!isObject(app.anchors)) fail(`${id}: anchors is missing`);
  for (const key of ["eyeLeft", "eyeRight"]) {
    if (!Array.isArray(app.anchors[key]) || app.anchors[key].length !== 2)
      fail(`${id}: anchors.${key} must be [x, y]`);
  }
  if (!Array.isArray(app.anchors.mouth) || app.anchors.mouth.length !== 4)
    fail(`${id}: anchors.mouth must be [x0, y0, x1, y1]`);
  return app;
}

function conformance(kit) {
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  const faces = {};
  for (const mode of kit.modes) {
    const times = [0, 0.5, 1];
    const samples = {};
    for (const t of times) {
      samples[String(t)] = player
        .modeRects(player.modes[mode.id], t)
        .filter((r) => r.o > 0.001)
        .map((r) => [r.x, r.y, r.w, r.h, r.o, r.role]);
    }
    faces[mode.id] = samples;
  }
  return {
    tolerance: { position: 0.51, opacity: 0.01 },
    faces,
  };
}

// Two-space JSON, except that an array of plain values (a rect, a pixel row)
// stays on one line. Pretty-printing put every number of every rect on its own
// line, which made Ghostmi's kit and conformance files several times larger
// than their data, and the marketplace install is a full clone that every
// user downloads. One rect per line still diffs cleanly.
function packedJson(value, indent = "") {
  if (Array.isArray(value)) {
    if (value.every((item) => item === null || typeof item !== "object")) {
      // Element by element: a global comma replace would also rewrite a
      // comma inside a string element.
      return "[" + value.map((item) => JSON.stringify(item)).join(", ") + "]";
    }
    if (value.length === 0) return "[]";
    const inner = indent + "  ";
    return "[\n" + value.map((item) => inner + packedJson(item, inner)).join(",\n") +
      "\n" + indent + "]";
  }
  if (value !== null && typeof value === "object") {
    const keys = Object.keys(value);
    if (keys.length === 0) return "{}";
    const inner = indent + "  ";
    return "{\n" + keys
      .map((key) => inner + JSON.stringify(key) + ": " + packedJson(value[key], inner))
      .join(",\n") + "\n" + indent + "}";
  }
  return JSON.stringify(value);
}

function readJson(file) {
  return JSON.parse(fs.readFileSync(path.join(root, file), "utf8"));
}

function renderAll() {
  if (!isObject(source) || !isObject(source.kit) || !isObject(source.app))
    fail("source must export { kit, app }");

  const ghostmiIds = validateKit(source.kit, "ghostmi");
  validateApp(source.app, ghostmiIds, "ghostmi");

  const omiKit = readJson("vendor/avatars/omi/kit.json");
  const omiApp = readJson("vendor/avatars/omi/app.json");
  const omiIds = validateKit(omiKit, "omi");
  validateApp(omiApp, omiIds, "omi");

  const index = readJson("vendor/avatars/index.json");
  const order = (index.avatars || []).map((a) => a.id);
  if (!order.includes(index.default)) fail("index.default is not installed");
  if (!order.includes("ghostmi") || !order.includes("omi"))
    fail("index must list ghostmi and omi");

  const kits = { ghostmi: source.kit, omi: omiKit };
  const apps = { ghostmi: source.app, omi: omiApp };

  const files = {};
  files["vendor/avatars/ghostmi/kit.json"] = packedJson(source.kit) + "\n";
  files["vendor/avatars/ghostmi/app.json"] =
    JSON.stringify(source.app, null, 2) + "\n";
  files["vendor/avatars/ghostmi/conformance.json"] =
    packedJson(conformance(source.kit)) + "\n";

  const bundle = [
    "// Generated by tools/avatars/build.js — do not edit.",
    "// The kits and app tables the QML side reads. JSON sources:",
    "// vendor/avatars/<id>/kit.json and app.json.",
    ".pragma library",
    "var defaultAvatar = " + JSON.stringify(index.default),
    "var order = " + JSON.stringify(order),
    "var avatars = " + JSON.stringify(index.avatars || [], null, 2),
    "var kits = " + JSON.stringify(kits),
    "var apps = " + JSON.stringify(apps),
    "",
  ].join("\n");
  files["vendor/avatars/kits.js"] = bundle;

  return { files, order, kits, apps, index };
}

function main() {
  const { files } = renderAll();
  if (process.argv.includes("--check")) {
    const stale = Object.keys(files).filter((name) => {
      const file = path.join(root, name);
      return !fs.existsSync(file) || fs.readFileSync(file, "utf8") !== files[name];
    });
    for (const name of stale) console.log(`FAIL ${name} is out of date`);
    if (stale.length) {
      console.log("run node tools/avatars/build.js and commit what it writes");
      process.exit(1);
    }
    console.log("ok: avatar data is up to date");
    return;
  }
  for (const [name, text] of Object.entries(files)) {
    const file = path.join(root, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, text);
    console.log(`${name} (${Buffer.byteLength(text)} bytes)`);
  }
}

if (require.main === module) main();

module.exports = { renderAll, validateKit, validateApp, conformance };
