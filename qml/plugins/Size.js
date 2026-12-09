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

// The wheel. `angleDelta.y` is 120 per mouse notch, but a high-resolution
// wheel or a touchpad sends many small deltas for the same motion, and a
// horizontal scroll sends 0. Taking every event as a full step made one
// touchpad swipe slam the range end to end and a sideways swipe shrink.
// So deltas add up to a notch before a step, a reversal starts over, and a
// touchpad gesture (Qt's scroll phases: begin/update/end, then momentum)
// moves at most one step, ignoring its momentum tail.
var NOTCH = 120
var PHASE_NONE = 0      // Qt.NoScrollPhase: a plain mouse wheel
var PHASE_BEGIN = 1     // Qt.ScrollBegin
var PHASE_MOMENTUM = 4  // Qt.ScrollMomentum

// One wheel event: how many steps to take (signed), and the state to carry
// to the next event (start from `{}`).
function wheel(state, delta, phase) {
  var rest = Number(state && state.rest) || 0
  var spent = !!(state && state.spent)
  var d = Number(delta) || 0
  var p = Number(phase) || PHASE_NONE
  if (p === PHASE_BEGIN) {
    rest = 0
    spent = false
  }
  if (d === 0 || p === PHASE_MOMENTUM)
    return { steps: 0, state: { rest: rest, spent: spent } }
  if (rest !== 0 && (rest > 0) !== (d > 0)) rest = 0
  rest += d
  var steps = rest > 0 ? Math.floor(rest / NOTCH) : -Math.floor(-rest / NOTCH)
  rest -= steps * NOTCH
  if (p !== PHASE_NONE) {
    if (spent) steps = 0
    else if (steps !== 0) {
      steps = steps > 0 ? 1 : -1
      spent = true
    }
  }
  return { steps: steps, state: { rest: rest, spent: spent } }
}

if (typeof module !== "undefined") module.exports = { MIN: MIN, MAX: MAX, STEP: STEP, NOTCH: NOTCH, clamp: clamp, next: next, wheel: wheel };
