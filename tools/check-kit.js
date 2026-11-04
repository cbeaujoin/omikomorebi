// Checks the shipped player + kit against the kit's own conformance data.
// Run from the plugin root: node tools/check-kit.js
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const Omi = require(path.join(root, "vendor/omi-kit/omi.js"));
const kit = JSON.parse(fs.readFileSync(path.join(root, "vendor/omi-kit/omi.json"), "utf8"));
const modeFiles = fs.existsSync(path.join(root, "vendor/omi-kit/conformance.json"));
const conformance = require(path.join(root, "vendor/omi-kit/conformance.json"));

const tol = conformance.tolerance;
let checked = 0, failed = 0;

function same(a, b) {
  const keys = ["x", "y", "w", "h"];
  for (const k of keys) if (Math.abs(a[k] - b[keys.indexOf(k)]) > tol.position) return false;
  if (Math.abs(a.o - b[4]) > tol.opacity) return false;
  return a.role === b[5];
}

for (const [id, times] of Object.entries(conformance.modes)) {
  const player = new Omi(null, kit, { mode: id, animate: false, bodyMotion: true });
  for (const [t, want] of Object.entries(times)) {
    const got = player.modeRects(player.modes[id], parseFloat(t)).filter((r) => r.o > 0.001);
    checked++;
    if (got.length !== want.length || !got.every((r, i) => same(r, want[i]))) {
      failed++;
      console.log(`FAIL ${id} t=${t}: got ${got.length}, want ${want.length}`);
    }
  }
}

console.log(`${checked - failed}/${checked} mode samples match conformance`);
process.exit(failed ? 1 : 0);
