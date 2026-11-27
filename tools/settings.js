// The settings search index.
//
//   node tools/settings.js            the checks (also run by `mise run check`)
//
// SettingsCard.qml scrolls to a Section by `objectName`; this makes sure every
// entry points at one that still exists, that the section ids are the nav's,
// and that the searches the README promises land where they should.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/cards/SettingsIndex.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Index = new Function(source + "\n;return { entries, search };")();
const cardDir = path.join(root, "qml/plugins/cards");
const card = fs.readFileSync(path.join(cardDir, "SettingsCard.qml"), "utf8");
// A Section can live in a control shared with the wizard, so anchors are
// looked up in every card component, not just SettingsCard.qml.
const cardSources = fs
  .readdirSync(cardDir)
  .filter((name) => name.endsWith(".qml"))
  .map((name) => fs.readFileSync(path.join(cardDir, name), "utf8"))
  .join("\n");

const SECTIONS = new Set([
  "look", "movement", "behavior", "voice", "media", "agent", "animations",
  "about",
]);

// A duplicate property is a load-time failure in QML ("Duplicate property
// name") that qmllint does not report: it shipped once, and the settings card
// simply did not open. One pass over the card's own declarations is enough to
// catch it, and it costs nothing.
function checkDuplicateProperties(fail) {
  const seen = new Map();
  const lines = card.split("\n");
  // Two spaces exactly: a nested component redeclares names legitimately
  // (`Btn.active`, `PlayBtn.active`), and only the root's properties share
  // one scope.
  const declaration = /^  (?:(?:readonly|default)\s+)?property\s+[\w.]+\s+(\w+)/;
  lines.forEach((line, index) => {
    const match = declaration.exec(line);
    if (!match) return;
    const name = match[1];
    if (seen.has(name))
      fail(`settings: property "${name}" is declared twice (lines ${seen.get(name) + 1} and ${index + 1})`);
    else seen.set(name, index);
  });
  return seen.size;
}

function checkSettings(fail) {
  let cases = 0;
  cases += checkDuplicateProperties(fail) > 0 ? 1 : 0;
  for (const entry of Index.entries) {
    cases++;
    if (!SECTIONS.has(entry.section))
      fail(`settings: ${entry.label}: unknown section "${entry.section}"`);
    if (!cardSources.includes(`objectName: "${entry.anchor}"`))
      fail(`settings: ${entry.label}: anchor "${entry.anchor}" is not in SettingsCard.qml or a shared card component`);
    if (!String(entry.label || "").trim() || !String(entry.keywords || "").trim())
      fail(`settings: ${entry.anchor}: label and keywords are required`);
  }

  const finds = [
    ["sleep", "sec-rest"],
    ["pointer", "sec-eyes"],
    ["mute", "sec-mutes"],
    ["opencode", "sec-chat-agent"],
    ["ask acting", "sec-acting"],
    ["new session", "sec-workspace"],
    ["colour", "sec-ink"],
    ["systemd", "sec-service"],
    ["mocchi", "sec-skills"],
    ["controls", "sec-controls"],
    ["a2ui", "sec-controls"],
    ["credits", "sec-about-credits"],
    ["window perimeter", "sec-where"],
    ["roaming", "sec-roaming"],
    ["transit", "sec-transit"],
    ["follow window", "sec-follow"],
    ["wake word", "sec-listening"],
    ["push to talk key", "sec-ptt-key"],
    ["always listen", "sec-listening"],
    ["kokoro", "sec-kokoro"],
    ["pocket", "sec-pocket"],
    ["pocket quantize", "sec-pocket"],
  ];
  for (const [query, anchor] of finds) {
    cases++;
    const hits = Index.search(query).map((entry) => entry.anchor);
    if (!hits.includes(anchor))
      fail(`settings: search "${query}" did not find ${anchor}`);
  }

  cases++;
  if (Index.search("zzzz").length !== 0)
    fail("settings: a nonsense query found something");
  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkSettings((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) {
    console.log(`${failed} settings check(s) failed`);
    process.exit(1);
  }
  console.log(`ok: ${Index.entries.length} setting(s), ${cases} check(s)`);
}

module.exports = { checkSettings, Index };
