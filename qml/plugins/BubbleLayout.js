.pragma library

// Where the speech bubble goes around the character.
//
// The bubble prefers the top, then the bottom, then the right, then the left:
// the first side with room on the screen wins. The top keeps clear of the
// shell bar (`topEdge`), the other sides keep `edge` pixels from the screen.
// A bubble that fits nowhere is clamped to the side with the most room.
//
// `omi` and the result are screen-local; `omi` is {x, y, w, h}, `screen` is
// {w, h}, `desired` is {w, h}.
function place(omi, screen, desired, opts) {
  var gap = (opts && opts.gap) || 10
  var edge = (opts && opts.edge) || 8
  var topEdge = (opts && opts.topEdge) || 8
  var w = desired.w
  var h = desired.h
  var screenW = screen.w
  var screenH = screen.h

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
    if (sides[i].fits) return sides[i]
  }

  // No side fits: use the one with the most room and clamp it.
  var room = [
    { side: top, space: omi.y - gap - topEdge },
    { side: bottom, space: screenH - edge - (omi.y + omi.h + gap) },
    { side: right, space: screenW - edge - (omi.x + omi.w + gap) },
    { side: left, space: omi.x - gap - edge }
  ]
  room.sort(function (a, b) { return b.space - a.space })
  var fallback = room[0].side
  fallback.x = Math.max(0, Math.min(screenW - w, fallback.x))
  fallback.y = Math.max(0, Math.min(screenH - h, fallback.y))
  return fallback
}

if (typeof module !== "undefined") module.exports = { place: place };
