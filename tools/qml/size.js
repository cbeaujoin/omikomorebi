// The character's size range.
//
//   node tools/qml/size.js        the cases (also run by `mise run check`)
//
// `qml/plugins/Size.js` is the one range for the Settings slider, the wheel,
// the right-drag and (via the constants checked in test_config) the CLI.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/Size.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Size = new Function(source + "\n;return { MIN, MAX, STEP, clamp, next };")();

function checkSize(fail) {
  let cases = 0;
  const eq = (name, got, want) => {
    cases++;
    if (got !== want) fail(`size: ${name}: expected ${want}, got ${got}`);
  };

  eq("the configured minimum", Size.MIN, 160);
  eq("the configured maximum", Size.MAX, 320);
  eq("the wheel step", Size.STEP, 40);

  eq("below the range clamps", Size.clamp(80), 160);
  eq("above the range clamps", Size.clamp(999), 320);
  eq("a value inside is kept", Size.clamp(247), 247);
  eq("a fraction rounds", Size.clamp(247.6), 248);
  eq("a non-number falls back to 240", Size.clamp("nope"), 240);

  eq("a wheel notch up", Size.next(240, 1), 280);
  eq("a wheel notch down", Size.next(240, -1), 200);
  eq("the top does not overflow", Size.next(320, 1), 320);
  eq("the bottom does not underflow", Size.next(160, -1), 160);
  eq("a slider value steps from itself", Size.next(247, 1), 287);
  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkSize((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} size case(s)`);
}

module.exports = { checkSize, Size };
