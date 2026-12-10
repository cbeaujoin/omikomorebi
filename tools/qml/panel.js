// Where the chat and settings cards go.
//
//   node tools/qml/panel.js        the cases (also run by `mise run check`)
//
// `qml/plugins/PanelLayout.js` puts the cards beside Omi, clamped to the
// screen. A card must never open under a bar's reserved zone (the top bar by
// default, any side when the bar moves).
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/PanelLayout.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Panel = new Function(source + "\n;return { layout };")();

// The XPS this was seen on: 1800x1125 logical, Omarchy's bar reserves 22 px.
const SCREEN = { screenW: 1800, screenH: 1125 };
const BAR_TOP = { top: 22, right: 0, bottom: 0, left: 0 };

function layout(over) {
  return Panel.layout({
    omiX: 800, omiY: 400, omiSize: 240, ...SCREEN,
    chatOpen: true, settingsOpen: false, ...over,
  });
}

function checkPanel(fail) {
  let cases = 0;
  const eq = (name, got, want) => {
    cases++;
    if (got !== want) fail(`panel: ${name}: expected ${want}, got ${got}`);
  };
  const atLeast = (name, got, floor) => {
    cases++;
    if (got < floor) fail(`panel: ${name}: ${got} < ${floor}`);
  };

  // No insets: the old frame, 8 px from every edge.
  eq("no insets keep the 8 px top", layout({ omiY: 56 }).chatY, 8);
  eq("a centred chat sits at Omi's bottom", layout().chatY, 400 + 240 - 500);

  // G7: Omi near the top must not put the card over the bar.
  const nearTop = layout({ omiY: 34, insets: BAR_TOP });
  atLeast("the chat clears the top bar", nearTop.chatY, 22 + 8);
  eq("the chat sits just under the bar", nearTop.chatY, 30);
  const settingsTop = layout({ omiY: 34, chatOpen: false, settingsOpen: true, insets: BAR_TOP });
  atLeast("the settings clear the top bar", settingsTop.settingsY, 30);

  // Both cards stacked in one column (no room for a side each).
  const stacked = layout({
    omiX: 700, omiY: 40, chatOpen: true, settingsOpen: true, insets: BAR_TOP,
    screenW: 1200,
  });
  atLeast("a stacked settings card clears the bar", stacked.settingsY, 30);

  // A bar at the bottom or on a side is avoided as well.
  const bottomBar = layout({ omiY: 880, insets: { bottom: 40 } });
  cases++;
  if (bottomBar.chatY + bottomBar.chatH > 1125 - 40 - 8)
    fail(`panel: the chat runs under a bottom bar: ${bottomBar.chatY}`);
  const leftBar = layout({ omiX: 60, insets: { left: 50 } });
  atLeast("a left bar is avoided", leftBar.chatX, 58);
  const rightBar = layout({ omiX: 1400, insets: { right: 50 } });
  cases++;
  if (rightBar.chatX + rightBar.chatW > 1800 - 50 - 8)
    fail(`panel: the chat runs under a right bar: ${rightBar.chatX}`);

  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkPanel((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} panel case(s)`);
}

module.exports = { checkPanel };
