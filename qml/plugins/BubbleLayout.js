.pragma library

// Where the speech bubble goes around the character.
//
// The bubble prefers the top, then the bottom, then the right, then the left:
// the first side with room on the screen wins. The top keeps clear of the
// shell bar (`topEdge`), the other sides keep `edge` pixels from the screen.
// Cards are sibling overlay windows, so `opts.avoid` lists screen-local boxes
// a side must also clear; a fit that a card covers is not a fit. A bubble that
// fits nowhere is clamped to the clearest side with the most room.
//
// `omi`, `opts.avoid` and the result are screen-local; `omi` is {x, y, w, h},
// `screen` is {w, h}, `desired` is {w, h}.
function place(omi, screen, desired, opts) {
  var gap = (opts && opts.gap) || 10
  var edge = (opts && opts.edge) || 8
  var topEdge = (opts && opts.topEdge) || 8
  var avoid = (opts && opts.avoid) || []
  var w = desired.w
  var h = desired.h
  var screenW = screen.w
  var screenH = screen.h

  function blocked(box) {
    for (var j = 0; j < avoid.length; j++) {
      var r = avoid[j]
      if (box.x < r.x + r.w && box.x + box.w > r.x
          && box.y < r.y + r.h && box.y + box.h > r.y) return true
    }
    return false
  }

  function clampX(x) {
    return Math.max(edge, Math.min(screenW - w - edge, x))
  }
  function clampY(y) {
    return Math.max(topEdge, Math.min(screenH - h - edge, y))
  }

  var top = {
    side: "top",
    x: clampX(omi.x + (omi.w - w) / 2),
    y: omi.y - gap - h,
    w: w,
    h: h,
    fits: omi.y - gap - h >= topEdge
  }
  var bottom = {
    side: "bottom",
    x: clampX(omi.x + (omi.w - w) / 2),
    y: omi.y + omi.h + gap,
    w: w,
    h: h,
    fits: omi.y + omi.h + gap + h <= screenH - edge
  }
  var right = {
    side: "right",
    x: omi.x + omi.w + gap,
    y: clampY(omi.y + (omi.h - h) / 2),
    w: w,
    h: h,
    fits: omi.x + omi.w + gap + w <= screenW - edge
  }
  var left = {
    side: "left",
    x: omi.x - gap - w,
    y: clampY(omi.y + (omi.h - h) / 2),
    w: w,
    h: h,
    fits: omi.x - gap - w >= edge
  }

  var sides = [top, bottom, right, left]
  for (var i = 0; i < sides.length; i++) {
    if (sides[i].fits && !blocked(sides[i])) return sides[i]
  }

  // No side fits clear: prefer a clear clamped side with the most room, then
  // fall back to the roomiest even if every side is covered.
  var room = [
    { side: top, space: omi.y - gap - topEdge },
    { side: bottom, space: screenH - edge - (omi.y + omi.h + gap) },
    { side: right, space: screenW - edge - (omi.x + omi.w + gap) },
    { side: left, space: omi.x - gap - edge }
  ]
  room.sort(function (a, b) { return b.space - a.space })
  var fallback = null
  for (var k = 0; k < room.length; k++) {
    var candidate = room[k].side
    candidate.x = Math.max(0, Math.min(screenW - w, candidate.x))
    candidate.y = Math.max(0, Math.min(screenH - h, candidate.y))
    if (!blocked(candidate)) {
      fallback = candidate
      break
    }
  }
  if (!fallback) fallback = room[0].side
  fallback.x = Math.max(0, Math.min(screenW - w, fallback.x))
  fallback.y = Math.max(0, Math.min(screenH - h, fallback.y))
  return fallback
}

if (typeof module !== "undefined") module.exports = { place: place };
