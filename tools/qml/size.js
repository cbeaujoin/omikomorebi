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
const Size = new Function(source + "\n;return { MIN, MAX, STEP, NOTCH, clamp, next, wheel };")();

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

  // The wheel: feed events through Size.wheel and add up the steps.
  const roll = (events) => {
    let state = {};
    let steps = 0;
    for (const [delta, phase] of events) {
      const turn = Size.wheel(state, delta, phase || 0);
      state = turn.state;
      steps += turn.steps;
    }
    return steps;
  };
  eq("a mouse notch is one step", roll([[120]]), 1);
  eq("a notch down is one step down", roll([[-120]]), -1);
  eq("two notches in one event are two steps", roll([[240]]), 2);
  eq("small deltas wait for a notch", roll([[15], [15], [15]]), 0);
  eq("small deltas add up to a notch", roll(Array(8).fill([15])), 1);
  eq("a horizontal scroll is not a resize", roll([[0], [0], [0]]), 0);
  eq("a reversal starts over", roll([[90], [-90], [90]]), 0);
  // A touchpad swipe: begin, updates, end, then momentum (Qt's phases).
  const swipe = [[0, 1], ...Array(30).fill([40, 2]), [0, 3], ...Array(10).fill([30, 4])];
  eq("a touchpad swipe is one step", roll(swipe), 1);
  eq("two swipes are two steps", roll([...swipe, ...swipe]), 2);
  eq("a short swipe below a notch does nothing", roll([[0, 1], [40, 2], [40, 2], [0, 3]]), 0);
  eq("momentum alone does nothing", roll(Array(10).fill([60, 4])), 0);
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
