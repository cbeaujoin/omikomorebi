// Checks the avatar packs: structure, the official player, the official Omi
// conformance, the app tables, the bundle, and the licenses.
//
//   node tools/avatars/check.js
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.resolve(__dirname, "../..");
const { renderAll, validateKit, validateApp } = require("./build.js");
const render = require("./render.js");
const face = require("./face.js");
const gaze = require("./gaze.js");
const Omi = require(path.join(root, "vendor/avatars/lib/omi.js"));

let failed = 0;
function fail(message) {
  failed++;
  console.log(`FAIL ${message}`);
}

function read(file) {
  return fs.readFileSync(path.join(root, file), "utf8");
}

function same(a, b, tol) {
  for (let i = 0; i < 4; i++)
    if (Math.abs(a[i] - b[i]) > tol.position) return false;
  if (Math.abs(a[4] - b[4]) > tol.opacity) return false;
  return a[5] === b[5];
}

// 1. The generated files must be current.
const rendered = renderAll();
for (const [name, text] of Object.entries(rendered.files)) {
  if (!fs.existsSync(path.join(root, name))) {
    fail(`${name} is missing`);
  } else if (read(name) !== text) {
    fail(`${name} is out of date (run node tools/avatars/build.js)`);
  }
}

// 2. The bundle must parse and carry every avatar.
try {
  const source = read("vendor/avatars/kits.js").replace(/^\.pragma library\s*$/m, "");
  const ctx = vm.createContext({});
  vm.runInContext(source, ctx, { filename: "kits.js" });
  if (!ctx.kits || !ctx.apps) fail("kits.js does not define kits/apps");
  for (const id of ctx.order || []) {
    if (!ctx.kits[id]) fail(`kits.js has no kit for "${id}"`);
    if (!ctx.apps[id]) fail(`kits.js has no app for "${id}"`);
  }
} catch (error) {
  fail(`kits.js does not parse: ${error.message}`);
}

// 3. Every pack: structure, app cross-references, player, license.
const index = JSON.parse(read("vendor/avatars/index.json"));
const ids = new Set();
for (const entry of index.avatars || []) {
  const id = entry.id;
  if (ids.has(id)) fail(`duplicate avatar "${id}"`);
  ids.add(id);
  const dir = `vendor/avatars/${id}`;
  const kitPath = `${dir}/kit.json`;
  const appPath = `${dir}/app.json`;
  if (!fs.existsSync(path.join(root, kitPath))) {
    fail(`${id}: missing ${kitPath}`);
    continue;
  }
  if (!fs.existsSync(path.join(root, appPath))) {
    fail(`${id}: missing ${appPath}`);
    continue;
  }
  const kit = JSON.parse(read(kitPath));
  const app = JSON.parse(read(appPath));
  let modeIds;
  try {
    modeIds = validateKit(kit, id);
    validateApp(app, modeIds, id);
  } catch (error) {
    fail(`${id}: ${error.message}`);
    continue;
  }
  if (!fs.existsSync(path.join(root, dir, "LICENSE")))
    fail(`${id}: missing LICENSE`);
  try {
    const player = new Omi(null, kit, { animate: false, bodyMotion: true });
    for (const mode of kit.modes) {
      const rects = player.modeRects(player.modes[mode.id], 0);
      if (!Array.isArray(rects)) fail(`${id}/${mode.id}: modeRects is not an array`);
    }
  } catch (error) {
    fail(`${id}: the official player rejected the kit: ${error.message}`);
  }
}
if (!ids.has(index.default)) fail(`index.default "${index.default}" is not installed`);

// 4. The official Omi pack against the upstream conformance data.
try {
  const kit = JSON.parse(read("vendor/avatars/omi/kit.json"));
  const conformance = JSON.parse(read("vendor/avatars/omi/conformance.json"));
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  for (const [mode, times] of Object.entries(conformance.faces || {})) {
    for (const [t, want] of Object.entries(times)) {
      const got = player
        .modeRects(player.modes[mode], parseFloat(t))
        .filter((r) => r.o > 0.001)
        .map((r) => [r.x, r.y, r.w, r.h, r.o, r.role]);
      if (got.length !== want.length || !got.every((r, i) => same(r, want[i], conformance.tolerance)))
        fail(`omi/${mode} t=${t}: does not match the upstream conformance`);
    }
  }
} catch (error) {
  fail(`omi conformance: ${error.message}`);
}

// 5. The generated Ghostmi conformance must match its player too.
try {
  const kit = JSON.parse(read("vendor/avatars/ghostmi/kit.json"));
  const conformance = JSON.parse(read("vendor/avatars/ghostmi/conformance.json"));
  const player = new Omi(null, kit, { animate: false, bodyMotion: true });
  for (const [mode, times] of Object.entries(conformance.faces || {})) {
    for (const [t, want] of Object.entries(times)) {
      const got = player
        .modeRects(player.modes[mode], parseFloat(t))
        .filter((r) => r.o > 0.001)
        .map((r) => [r.x, r.y, r.w, r.h, r.o, r.role]);
      if (got.length !== want.length || !got.every((r, i) => same(r, want[i], conformance.tolerance)))
        fail(`ghostmi/${mode} t=${t}: does not match its conformance data`);
    }
  }
} catch (error) {
  fail(`ghostmi conformance: ${error.message}`);
}

// 6. Render invariants: every mode, its loop and its morphs, at every size the
// app draws. This runs the shared paint code from qml/plugins/avatar/Paint.js.
let warned = 0;
const drawn = render.check(
  (message) => fail(message),
  (message) => {
    warned++;
    console.log(`WARN ${message}`);
  }
);

// 7. The diamond mouth's state table: hover, media, the Settings cog, the
// gallery, mute, and the hand-back to idle.
const faceCases = face.checkFace(fail);
const gazeCases = gaze.checkGaze(fail);

if (failed) {
  console.log(`${failed} avatar check(s) failed`);
  process.exit(1);
}
console.log(
  `ok: ${ids.size} avatar pack(s), ${drawn.modes} mode(s), ` +
  `${drawn.frames} rendered frame(s), ${faceCases} face case(s), ` +
  `${gazeCases} gaze case(s), official Omi conformance, Ghostmi conformance`
);
if (warned) console.log(`(${warned} render warning(s), first few above)`);
