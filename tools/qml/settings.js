// The settings search index.
//
//   node tools/qml/settings.js        the checks (also run by `mise run check`)
//
// SettingsCard.qml scrolls to a Section by `objectName`; this makes sure every
// entry points at one that still exists, that the section ids are the nav's,
// and that the searches the README promises land where they should.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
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
const setupCard = fs.readFileSync(path.join(cardDir, "SetupCard.qml"), "utf8");
const overlay = fs.readFileSync(path.join(root, "Overlay.qml"), "utf8");
const languagePicker = fs.readFileSync(path.join(cardDir, "LanguagePicker.qml"), "utf8");
const replyPicker = fs.readFileSync(path.join(cardDir, "ReplyPicker.qml"), "utf8");
const voicePicker = fs.readFileSync(path.join(cardDir, "VoicePicker.qml"), "utf8");
const picker = fs.readFileSync(path.join(cardDir, "Picker.qml"), "utf8");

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

// The language dropdown is shared by both cards. Pin the order (English first,
// other Latin names alphabetical, non-Latin scripts last) and the search keys
// that make type-to-jump work without reading a non-Latin character.
function checkLanguages(fail) {
  let cases = 0;
  const source = fs
    .readFileSync(path.join(cardDir, "Languages.js"), "utf8")
    .replace(/^\s*\.pragma library\s*$/m, "");
  const Languages = new Function(source + "\n;return { sorted, searchKey, option };")();
  const list = Languages.sorted();
  cases++;
  if (list.length < 2 || list[0].code !== "en")
    fail("settings: the language list must start with English");
  for (let i = 1; i < list.length; i++) {
    cases++;
    const a = list[i];
    const b = list[i + 1];
    if (!a || !b) continue;
    if (a.script === "other" && b.script === "latin")
      fail(`settings: non-Latin language "${a.name}" must come after Latin ones`);
    if (a.script === b.script) {
      const left = String(a.key || a.name).toLowerCase();
      const right = String(b.key || b.name).toLowerCase();
      if (left >= right)
        fail(`settings: languages "${a.name}" and "${b.name}" are out of order`);
    }
  }
  for (const lang of list) {
    cases++;
    const key = String(lang.key || "");
    if (!Languages.searchKey(lang).toLowerCase().startsWith(key.toLowerCase()))
      fail(`settings: language "${lang.name}" cannot be found by typing "${key}"`);
  }
  cases++;
  if (!languagePicker.includes("Languages.sorted()") || !languagePicker.includes("Languages.searchKey"))
    fail("settings: LanguagePicker must use the shared language table");
  cases++;
  const custom = Languages.option("en,fr");
  if (custom.name !== "en,fr" || custom.key !== "en,fr")
    fail("settings: an unknown voxtype language code must fall back to itself");
  cases++;
  if (!languagePicker.includes("voxtypeLanguage")
      || !languagePicker.includes("Languages.sortedCodes"))
    fail("settings: the hearing picker must use voxtype's active-engine choices");
  cases++;
  if (!picker.includes("function selectPrefix") || !picker.includes("popupMaxHeight"))
    fail("settings: Picker must support type-to-jump and a bounded popup");
  return cases;
}

// Agent replies come before Voice, and both cards expose the same speech
// dialect so a provider can never be selected while speech is off.
function checkSpeechCoupling(fail) {
  let cases = 0;
  const replyAt = card.indexOf('objectName: "sec-agent-replies"');
  const voiceAt = card.indexOf('objectName: "sec-voice"');
  cases++;
  if (replyAt < 0 || voiceAt < 0 || replyAt > voiceAt)
    fail("settings: Agent replies must appear before Voice");
  cases++;
  if (!card.includes("readonly property bool replySpeaks")
      || !setupCard.includes("readonly property bool replySpeaks"))
    fail("settings: both cards need the shared replySpeaks dialect property");
  const setupReplyAt = setupCard.indexOf("ReplyPicker { dialect: root }");
  const setupVoiceAt = setupCard.indexOf("VoicePicker { dialect: root }");
  cases++;
  if (setupReplyAt < 0 || setupVoiceAt < 0 || setupReplyAt > setupVoiceAt)
    fail("settings: the wizard must put Agent replies before Voice");
  const replyLanguageAt = card.indexOf('objectName: "sec-reply-language"');
  const chatAgentAt = card.indexOf('objectName: "sec-chat-agent"');
  cases++;
  if (replyLanguageAt < 0 || chatAgentAt < 0 || replyLanguageAt < chatAgentAt)
    fail("settings: Reply language must live under Agent, after Chat agent");
  const wizardReplyAt = setupCard.indexOf('mode: "reply"');
  const wizardAgentAt = setupCard.indexOf("AgentPicker { dialect: root }");
  cases++;
  if (wizardReplyAt < 0 || wizardAgentAt < 0 || wizardReplyAt < wizardAgentAt)
    fail("settings: the wizard must place Reply language with the agent choices");
  cases++;
  if (!cardSources.includes("patch.tts = \"off\""))
    fail("settings: bubble only must switch the voice provider off in the same patch");
  cases++;
  if (!cardSources.includes("patch.reply = { speak: true }")
      || !cardSources.includes("host.selectEngine("))
    fail("settings: choosing a voice provider must also turn speech back on");
  // Voice off must not deadlock the switch: speech can be enabled first
  // (ready but silent), and only then does the provider row open up.
  cases++;
  if (!replyPicker.includes("active: host.dialect.replySpeaks")
      || replyPicker.includes("enabled: host.dialect.voiceOn"))
    fail("settings: speak replies must stay clickable while Voice is off");
  cases++;
  if (!voicePicker.includes("readonly property bool providerRows: host.dialect.voiceOn")
      || !voicePicker.includes("visible: !host.providerRows")
      || (voicePicker.match(/visible: host\.providerRows/g) || []).length < 5)
    fail("settings: provider voice rows must hide while Voice is off");
  return cases;
}

// The wizard must inherit the Settings controls rather than pin a popup side
// that only happens to fit one of the two card layouts. It also closes a
// dropdown when its page scrolls, so cached popup coordinates cannot strand it
// outside the frame.
function checkWizard(fail) {
  let cases = 0;
  cases++;
  if (cardSources.includes("openDown: false"))
    fail("wizard: shared pickers must let Picker choose the side that fits");
  cases++;
  if (!picker.includes("host.dialect.pageScroll")
      || !picker.includes("function onMovementStarted"))
    fail("wizard: a picker popup must close when its page scrolls");
  cases++;
  if (!setupCard.includes("property alias pageScroll: contentScroll"))
    fail("wizard: SetupCard must expose its page scroll to shared pickers");
  cases++;
  if (overlay.includes("setConfig({onboarded")
      || !overlay.includes("client.setupDone()"))
    fail("wizard: finishing setup must use the companion-owned setup done verb");
  return cases;
}

function checkSettings(fail) {
  let cases = 0;
  cases += checkDuplicateProperties(fail) > 0 ? 1 : 0;
  cases += checkLanguages(fail);
  cases += checkSpeechCoupling(fail);
  cases += checkWizard(fail);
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
    ["reply language", "sec-reply-language"],
    ["agent reply language", "sec-reply-language"],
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
