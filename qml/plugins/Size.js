.pragma library

// The character's box, one range for every input: the Settings slider, the
// wheel, the right-drag and the CLI. The slider is continuous inside the
// range; the wheel moves in STEP so a notch stays a predictable amount, and
// those are the values the hint under the slider names.
var MIN = 160
var MAX = 320
var STEP = 40

function clamp(px) {
  var value = Math.round(Number(px))
  if (!isFinite(value)) return 240
  return Math.max(MIN, Math.min(MAX, value))
}

function next(px, direction) {
  return clamp(clamp(px) + (Number(direction) >= 0 ? STEP : -STEP))
}

if (typeof module !== "undefined") module.exports = { MIN: MIN, MAX: MAX, STEP: STEP, clamp: clamp, next: next };
