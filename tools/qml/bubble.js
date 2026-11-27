// Where the speech bubble goes.
//
//   node tools/qml/bubble.js        the cases (also run by `mise run check`)
//
// `qml/plugins/BubbleLayout.js` picks the side with room: top, bottom, right,
// left. The top keeps clear of the shell bar.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/BubbleLayout.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Bubble = new Function(source + "\n;return { place };")();

const SCREEN = { w: 1920, h: 1080 };
const OMI = { x: 800, y: 400, w: 240, h: 240 };
const DESIRED = { w: 220, h: 80 };
const OPTS = { gap: 10, edge: 8, topEdge: 60 };

function place(omi, desired, opts) {
  return Bubble.place(omi, SCREEN, desired || DESIRED, opts || OPTS);
}

function checkBubble(fail) {
  let cases = 0;
  const eq = (name, got, want) => {
    cases++;
    if (got !== want) fail(`bubble: ${name}: expected ${want}, got ${got}`);
  };
  const overlaps = (a, b) =>
    a.x < b.x + b.w && a.x + a.w > b.x
    && a.y < b.y + b.h && a.y + a.h > b.y;
  const clearOf = (name, got, box) => {
    cases++;
    if (overlaps(got, box)) fail(`bubble: ${name}: covered by an open card`);
  };

  // Default: above, centered.
  eq("a centered character puts it on top", place(OMI).side, "top");
  eq("top is centered", place(OMI).x, 810);

  // Near the top: below.
  eq("the top edge flips it below", place({ ...OMI, y: 70 }).side, "bottom");
  // Near the bottom: above.
  eq("the bottom edge keeps it above", place({ ...OMI, y: 800 }).side, "top");

  // Top and bottom blocked, right has room.
  const tight = { ...OMI, y: 60, h: 980 }
  eq("top and bottom blocked -> right", place(tight).side, "right");
  // Top, bottom and right blocked: left.
  const leftOnly = { x: 1650, y: 60, w: 240, h: 980 }
  eq("top, bottom and right blocked -> left", place(leftOnly).side, "left");

  // The top must not go under the bar.
  const nearTop = place({ ...OMI, y: 170 })
  cases++;
  if (nearTop.y < OPTS.topEdge) fail(`bubble: top overlaps the bar: y=${nearTop.y}`);

  // An open card is a sibling overlay window: the bubble must pick a clear
  // side rather than hide behind it (or rely on a z across windows).
  const topCard = { x: 780, y: 280, w: 300, h: 140 }
  const pastTopCard = place(OMI, null, { ...OPTS, avoid: [topCard] })
  eq("a card over the top moves the bubble below", pastTopCard.side, "bottom")
  clearOf("the top card", pastTopCard, topCard)

  const rightCard = { x: 1050, y: 60, w: 380, h: 500 }
  const pastRightCard = place(tight, null, { ...OPTS, avoid: [rightCard] })
  eq("a card on the right moves a side bubble left", pastRightCard.side, "left")
  clearOf("the right card", pastRightCard, rightCard)

  // Everything tight: still on screen.
  const huge = { ...OMI, y: 60, h: 980 }
  const fallback = Bubble.place(huge, SCREEN, { w: 900, h: 900 }, OPTS)
  cases++;
  if (fallback.x < 0 || fallback.y < 0
      || fallback.x + fallback.w > SCREEN.w
      || fallback.y + fallback.h > SCREEN.h)
    fail("bubble: the fallback leaves the screen")

  // Even the clamped fallback prefers a side a card does not cover.
  const fallbackCard = { x: 1020, y: 100, w: 900, h: 900 }
  const fallbackClear = Bubble.place(huge, SCREEN, { w: 900, h: 900 },
    { ...OPTS, avoid: [fallbackCard] })
  eq("fallback skips a covered side", fallbackClear.side, "left")
  clearOf("the fallback card", fallbackClear, fallbackCard)

  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkBubble((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} bubble case(s)`);
}

module.exports = { checkBubble };
