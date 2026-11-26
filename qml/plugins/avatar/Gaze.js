.pragma library

// The eyes look toward the pointer.
//
// The daemon feeds the global cursor (`pointer x y`, 4 Hz), because the
// overlay's input mask only covers the character, so QML never sees the
// pointer elsewhere. This maps that point to the player's gaze vector: -1..1
// on each axis, at full tilt `reach` pixels from the character's centre. The
// player keeps the eyes inside the kit's gaze box, so a far pointer cannot
// pull them out of the face.
function aim(pointerX, pointerY, screenX, screenY, x, y, width, height, reach) {
  var r = Number(reach) > 0 ? Number(reach) : 320
  var dx = ((pointerX - screenX) - (x + width / 2)) / r
  var dy = ((pointerY - screenY) - (y + height / 2)) / r
  return [
    Math.max(-1, Math.min(1, dx)),
    Math.max(-1, Math.min(1, dy))
  ]
}

// The pointer cue belongs to an idle, alone character. A card (settings,
// chat, the first-run wizard) or the menu replaces the face the eyes are
// drawn on, and a sleeping Omi has its eyes closed; the overlay rests the
// gaze while any of them holds, and re-aims when they release.
function paused(settingsOpen, chatOpen, menuOpen, setupOpen, state) {
  return settingsOpen === true
    || chatOpen === true
    || menuOpen === true
    || setupOpen === true
    || String(state) === "sleeping"
}

if (typeof module !== "undefined") module.exports = { aim: aim, paused: paused };
