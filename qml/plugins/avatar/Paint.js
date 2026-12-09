.pragma library

// The kit -> device-pixel mapping.
//
// `OmiAvatar.qml` paints one canvas frame by frame with these functions, and
// `tools/avatars/render.js` runs the same code over every mode, animation and
// morph in Node. Sharing it means the render checks exercise what the shell
// actually draws, instead of a copy that can quietly drift.
//
// The kit asks for whole-cell scaling (README, "Drawing Omi crisp"): every bar
// keeps the same thickness, so the character may be a little smaller than its
// canvas. Edges are then snapped to device pixels, and a frame piece is never
// allowed to collapse to nothing — at 64 px a 10-unit outline is already under
// two pixels, and during the peek squash it can round to zero.

// `width`/`height` are item (logical) pixels; `dpr` is the window's device
// pixel ratio. At a fractional scale a whole *logical* pixel is not a whole
// device pixel (at 1.6 a 9 px cell is 14.4 device px), so snapping in logical
// pixels left neighbouring bars 14 and 15 device px wide. Every size and edge
// below is therefore a whole number of device pixels, expressed back in
// logical units. `dpr` defaults to 1, which is what the Node checks use.
function ratio(dpr) {
  return dpr > 0 ? dpr : 1;
}

// How wide one kit cell is drawn: a whole number of device pixels, in
// logical units (a plain integer at dpr 1).
function cellSize(width, height, view, grid, dpr) {
  var vw = view[2], vh = view[3], k = ratio(dpr);
  return Math.max(1, Math.floor(Math.min(width / vw, height / vh) * grid * k + 1e-6)) / k;
}

// The whole view: the cell scale, its offset, and the squash origin (the
// feet, at the bottom centre).
function layout(width, height, view, grid, dpr) {
  var vw = view[2], vh = view[3], k = ratio(dpr);
  var cell = cellSize(width, height, view, grid, k);
  var s = cell / grid;
  return {
    s: s,
    cell: cell,
    dpr: k,
    ox: (width - vw * s) / 2 - view[0] * s,
    oy: (height - vh * s) / 2 - view[1] * s,
    px: width / 2,
    py: height
  };
}

// A `hole` is not ink: it is a cutout in a solid silhouette. The canvas erases
// it (destination-out), and the preview sheet masks it out. The role name is
// the contract, so this stays the one place that knows it.
function isHole(role) {
  return role === "hole";
}

// One kit rect snapped to device pixels: [x0, y0, x1, y1] in logical units
// (whole numbers at dpr 1), or null when it collapses to nothing. `o` carries the paint-time squash (`sx`, `sy`) and the bar's
// frame growth (`grow`, in kit units). Frame pieces are clamped to one pixel
// so a thin line cannot blink out; every other role is dropped instead.
function rect(r, l, o) {
  var sx = o && o.sx !== undefined ? o.sx : 1;
  var sy = o && o.sy !== undefined ? o.sy : 1;
  var grow = o && o.grow ? o.grow : 0;
  var rx = r.x - grow, ry = r.y - grow;
  var rw = r.w + grow * 2, rh = r.h + grow * 2;
  var k = ratio(l.dpr);
  // A half-cell edge lands exactly on .5 of a device pixel; the epsilon makes
  // every such tie round the same way instead of following float noise.
  var snap = function (v) { return Math.round(v * k + 1e-6) / k; };
  var x0 = snap(l.px + (rx * l.s + l.ox - l.px) * sx);
  var x1 = snap(l.px + ((rx + rw) * l.s + l.ox - l.px) * sx);
  var y0 = snap(l.py + (ry * l.s + l.oy - l.py) * sy);
  var y1 = snap(l.py + ((ry + rh) * l.s + l.oy - l.py) * sy);
  if (x1 <= x0) {
    if (r.role === "frame") x1 = x0 + 1 / k;
    else return null;
  }
  if (y1 <= y0) {
    if (r.role === "frame") y1 = y0 + 1 / k;
    else return null;
  }
  return [x0, y0, x1, y1];
}

// Node loads this file with the pragma stripped (tools/avatars/render.js).
if (typeof module !== "undefined") module.exports = {
  cellSize: cellSize,
  layout: layout,
  rect: rect,
  isHole: isHole
};
