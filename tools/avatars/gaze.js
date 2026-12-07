// The eyes' aim.
//
//   node tools/avatars/gaze.js            the cases (also run by check.js)
//
// `qml/plugins/avatar/Gaze.js` maps the daemon's global pointer to the player's
// -1..1 gaze vector. These cases pin the mapping: centre, full tilt at the
// reach, the screen offset on a second monitor, and the clamp.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/avatar/Gaze.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Gaze = new Function(source + "\n;return { aim, paused };")();

function same(got, want) {
  return Math.abs(got[0] - want[0]) < 0.0001 && Math.abs(got[1] - want[1]) < 0.0001;
}

// 160 px box at (100, 300) on the primary screen; a 320 px reach.
function aim(px, py, over) {
  return Gaze.aim(
    px,
    py,
    (over && over.screenX) || 0,
    (over && over.screenY) || 0,
    (over && over.x) || 100,
    (over && over.y) || 300,
    160,
    160,
    (over && over.reach) || 320
  );
}

const CASES = [
  ["pointer on the face centre", () => aim(180, 380), [0, 0]],
  ["pointer one reach to the right", () => aim(500, 380), [1, 0]],
  ["pointer one reach down", () => aim(180, 700), [0, 1]],
  ["pointer far up-left clamps", () => aim(-2000, -2000), [-1, -1]],
  ["pointer far down-right clamps", () => aim(4000, 4000), [1, 1]],
  ["half a reach right", () => aim(340, 380), [0.5, 0]],
  ["a shorter custom reach", () => aim(260, 380, { reach: 80 }), [1, 0]],
  ["a zero reach falls back to 320", () => aim(500, 380, { reach: 0 }), [1, 0]],
  // A monitor to the right of the primary: the pointer and the item are in
  // different frames, and the screen origin is removed.
  ["a second monitor to the right", () => aim(1920 + 180, 380, { screenX: 1920 }), [0, 0]],
  ["a monitor below", () => aim(180, 1080 + 380, { screenY: 1080 }), [0, 0]],
  ["the item is positioned on the second monitor", () =>
    aim(1920 + 820, 380, { screenX: 1920, x: 420 }), [1, 0]],
];

// When the gaze is allowed at all: a card, the menu or a sleep rests the eyes.
const PAUSE_CASES = [
  ["idle and alone", [false, false, false, false, "idle"], false],
  ["settings open", [true, false, false, false, "idle"], true],
  ["chat open", [false, true, false, false, "idle"], true],
  ["menu open", [false, false, true, false, "idle"], true],
  ["the first-run wizard", [false, false, false, true, "idle"], true],
  ["sleeping", [false, false, false, false, "sleeping"], true],
  ["sleeping with a card open", [true, false, false, false, "sleeping"], true],
  ["listening is not sleep", [false, false, false, false, "listening"], false],
];

function checkGaze(fail) {
  let cases = 0;
  for (const [name, run, want] of CASES) {
    cases++;
    const got = run();
    if (!same(got, want)) {
      fail(`gaze: ${name}: expected [${want}], got [${got}]`);
    }
  }
  for (const [name, args, want] of PAUSE_CASES) {
    cases++;
    const got = Gaze.paused.apply(null, args);
    if (got !== want) {
      fail(`gaze: ${name}: expected ${want}, got ${got}`);
    }
  }
  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkGaze((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} gaze case(s)`);
}

module.exports = { checkGaze, CASES };
