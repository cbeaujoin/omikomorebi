// The diamond mouth's state table.
//
//   node tools/avatars/face.js            the cases (also run by check.js)
//
// Every case here is a way the mouth has actually been hidden by mistake:
// hovering while media gives Ghostmi another face, the Settings cog replacing
// the face, a gallery playback while Settings is open, mute, and the moment a
// mood hands back to idle. `qml/plugins/avatar/Face.js` owns the rules; this file
// holds them to the outcomes.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/avatar/Face.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const Face = new Function(source + "\n;return { hideMouth, hoverLook, showDiamond };")();

// The defaults of a quiet Ghostmi in idle: nothing hovered, nothing pushed.
function state(over) {
  return Object.assign(
    {
      muteVisible: false,
      ambient: "",
      playActive: false,
      playedMode: "",
      talkingMouth: false,
      hovered: false,
      hoverMouth: false,
      status: "idle",
      mood: "",
      shownMode: "idle",
      spin: false,
    },
    over
  );
}

const CASES = [
  // [name, state, eager expected]
  ["idle, nothing hovered", state({}), false],
  ["idle, the pointer on the character", state({ hovered: true }), true],
  ["idle, the pointer on the hidden mouth", state({ hoverMouth: true }), true],
  // The media face used to break the hover reveal.
  ["hover on the media/party face", state({ shownMode: "party", hovered: true }), true],

  // Settings replaces the face with the cog.
  ["settings cog, no playback", state({ ambient: "settings", playedMode: "settings" }), false],
  ["settings cog, pointer on it", state({ ambient: "settings", playedMode: "settings", hovered: true }), false],
  // The gallery plays a real mode while the card stays open.
  ["gallery playing love", state({ ambient: "settings", playActive: true, playedMode: "love", shownMode: "love" }), true],
  ["gallery playing speaking", state({ ambient: "settings", playActive: true, playedMode: "speaking", shownMode: "speaking" }), true],
  ["gallery playing success, hovering", state({ ambient: "settings", playActive: true, playedMode: "success", shownMode: "success", hovered: true }), true],
  ["gallery playing peek", state({ ambient: "settings", playActive: true, playedMode: "peek", shownMode: "peek" }), false],
  ["gallery playing the cog", state({ ambient: "settings", playActive: true, playedMode: "settings", shownMode: "settings" }), false],

  // Mute always wins, even over speaking.
  ["muted in idle", state({ muteVisible: true }), false],
  ["muted while speaking", state({ muteVisible: true, status: "speaking", shownMode: "speaking" }), false],
  ["muted and hovering", state({ muteVisible: true, hovered: true }), false],

  // The actual turn, from frame one.
  ["speaking", state({ status: "speaking", shownMode: "speaking" }), true],
  ["speaking during the morph (status first)", state({ status: "speaking", shownMode: "idle" }), true],
  ["speaking only in the shown mode", state({ shownMode: "speaking" }), true],
  ["love reaction", state({ mood: "love", shownMode: "love" }), true],
  ["success reaction", state({ mood: "success", shownMode: "success" }), true],
  ["sad reaction", state({ mood: "sad", shownMode: "sad" }), false],
  ["wink reaction", state({ mood: "wink", shownMode: "wink" }), false],
  ["peek mood", state({ mood: "peek", shownMode: "peek" }), false],
  ["thinking", state({ status: "thinking", shownMode: "thinking" }), false],
  // A spin is a horizontal squash; an item-space diamond would float off it.
  ["spin with the pointer on it", state({ hovered: true, spin: true, shownMode: "spin" }), false],
  ["spin from the idle rotation", state({ spin: true, shownMode: "spin" }), false],
  ["love while spinning", state({ spin: true, mood: "love", shownMode: "love" }), false],
  // ... and back to idle.
  ["back in idle after speaking", state({ status: "idle", shownMode: "idle" }), false],

  // Omi draws its own bar.
  ["Omi while speaking", state({ talkingMouth: true, status: "speaking", shownMode: "speaking" }), false],
  ["Omi while hovering", state({ talkingMouth: true, hovered: true }), false],
];

// hideMouth's own table, because showDiamond depends on it.
const HIDE = [
  ["quiet", state({}), false],
  ["muted", state({ muteVisible: true }), true],
  ["settings, no playback", state({ ambient: "settings" }), true],
  ["settings, playing love", state({ ambient: "settings", playActive: true, playedMode: "love" }), false],
  ["settings, playing the cog", state({ ambient: "settings", playActive: true, playedMode: "settings" }), true],
];

function checkFace(fail) {
  let cases = 0;
  for (const [name, input, want] of CASES) {
    cases++;
    const got = Face.showDiamond(input);
    if (got !== want) fail(`face: ${name}: expected ${want}, got ${got}`);
  }
  for (const [name, input, want] of HIDE) {
    cases++;
    const got = Face.hideMouth(input);
    if (got !== want) fail(`face: hideMouth, ${name}: expected ${want}, got ${got}`);
  }
  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkFace((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} face case(s)`);
}

module.exports = { checkFace, CASES, HIDE };
