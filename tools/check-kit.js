// Checks the shipped player + kit against the kit's own conformance data and
// its cross-references. Run from the plugin root: node tools/check-kit.js
const fs = require("fs");
const path = require("path");
const { runtime } = require("./kit-runtime.js");

const root = path.resolve(__dirname, "..");
const Omi = require(path.join(root, "vendor/omi-kit/omi.js"));
const kit = runtime(
  JSON.parse(fs.readFileSync(path.join(root, "vendor/omi-kit/omi.json"), "utf8"))
);
const conformance = require(path.join(root, "vendor/omi-kit/conformance.json"));

const tol = conformance.tolerance;
let checked = 0, failed = 0, problems = 0;

function same(a, b) {
  const keys = ["x", "y", "w", "h"];
  for (const k of keys) if (Math.abs(a[k] - b[keys.indexOf(k)]) > tol.position) return false;
  if (Math.abs(a.o - b[4]) > tol.opacity) return false;
  return a.part === b[5];
}

for (const [id, times] of Object.entries(conformance.faces)) {
  const player = new Omi(null, kit, { mode: id, animate: false, bodyMotion: true });
  for (const [t, want] of Object.entries(times)) {
    const got = player.modeRects(player.faces[id], parseFloat(t)).filter((r) => r.o > 0.001);
    checked++;
    if (got.length !== want.length || !got.every((r, i) => same(r, want[i]))) {
      failed++;
      console.log(`FAIL ${id} t=${t}: got ${got.length}, want ${want.length}`);
    }
  }
}

// The kit's own cross-references. A mood and a state face must name a face;
// a state face is never an idle mood; each mood appears at exactly one level.
const ids = new Set(kit.faces.map((f) => f.id));
const stateFaces = new Set(Object.values(kit.state_faces || {}));
const seen = new Set();
for (const [state, face] of Object.entries(kit.state_faces || {})) {
  if (!ids.has(face)) {
    problems++;
    console.log(`FAIL state_faces.${state}: unknown face "${face}"`);
  }
}
for (const [level, moods] of Object.entries(kit.idle_moods || {})) {
  for (const mood of moods) {
    if (!ids.has(mood)) {
      problems++;
      console.log(`FAIL idle_moods.${level}: unknown face "${mood}"`);
    }
    if (stateFaces.has(mood)) {
      problems++;
      console.log(`FAIL idle_moods.${level}: "${mood}" is a state face`);
    }
    if (seen.has(mood)) {
      problems++;
      console.log(`FAIL idle_moods.${level}: "${mood}" is listed twice`);
    }
    seen.add(mood);
  }
}

console.log(`${checked - failed}/${checked} face samples match conformance`);
if (problems) console.log(`${problems} kit cross-reference problem(s)`);
process.exit(failed || problems ? 1 : 0);
