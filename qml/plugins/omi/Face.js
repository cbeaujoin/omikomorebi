.pragma library

// Ghostmi's diamond mouth: when it is allowed to show.
//
// The mouth is drawn in QML, not in the kit, because it has to appear while
// the kit data is still morphing and because it breathes. That made it easy to
// hide by accident: the media face, the Settings cog, a mute, and a gallery
// playback all reach the same boolean from different directions.
//
// This file is the one place that decides. `OmiAvatar.qml` calls it, and
// `tools/avatars/face.js` runs the scenarios in Node.
//
// The rules, in order:
// - Mute replaces the face, so no mouth.
// - The Settings cog is the face while no real mode is being played back;
//   playing `speaking`/`love`/`success` from the Animations gallery does show
//   its mouth.
// - Hover is a look, not a face: it reveals the mouth whatever the character
//   is currently showing, including the media face.
// - Speaking, and the love/success reactions, keep it for their whole run,
//   both from the pushed status/mood and from the mode the player is showing.
// - A spin squashes the body horizontally; the mouth is drawn in item space,
//   so it waits for the turn to land instead of floating at full width.
// - Omi draws its own lip-sync bar, so the diamond never applies to it.

function hideMouth(o) {
  return !!o.muteVisible ||
    (o.ambient === "settings" && !o.playActive) ||
    o.playedMode === "settings";
}

// "About to reveal" for the hover breathing: hovering is a look either way.
function hoverLook(o) {
  return !!o.hovered || !!o.hoverMouth;
}

function showDiamond(o) {
  if (o.talkingMouth || hideMouth(o)) return false;
  if (o.spin) return false;
  return hoverLook(o) ||
    o.status === "speaking" ||
    o.mood === "love" || o.mood === "success" ||
    o.shownMode === "speaking" || o.shownMode === "love" ||
    o.shownMode === "success";
}

if (typeof module !== "undefined") module.exports = {
  hideMouth: hideMouth,
  hoverLook: hoverLook,
  showDiamond: showDiamond
};
