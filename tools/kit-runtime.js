// Builds the runtime kit from the authoring file.
//
// The authoring file (vendor/omi-kit/omi.json) is the single source of
// truth: the shared frame silhouette lives once (base.pieces), a face
// carries only its non-frame pieces, and a custom frame (face.frame)
// appears only where the face's frame differs from the base. The runtime
// (vendor/omi-kit/omi-kit.js) is the fully expanded face array the QML and
// the player read.
//
// The expansion is exact: a face's frame pieces form a clean prefix of its
// pieces array, so the runtime pieces are (face.frame ?? base.pieces)
// followed by face.pieces.
//
// What the runtime leaves out: `doc` (authoring metadata) and `idle_moods`
// (the idle_activity layer's table, read by the daemon, not the avatar).
"use strict";

function runtime(kit) {
  if (!kit) throw new Error("runtime: missing kit data");
  const base = kit.base && kit.base.pieces;
  if (!Array.isArray(base) || base.length === 0)
    throw new Error("runtime: missing base.pieces");

  const faces = kit.faces.map((f) => {
    const frames = f.frame !== undefined ? f.frame : base;
    // The player's face key order: id, name, label, [group], kind,
    // [family], [hold], bounds, [anim], [clip], pieces.
    const out = { id: f.id, name: f.name, label: f.label };
    for (const k of ["group", "kind", "family", "hold", "bounds", "anim", "clip"])
      if (f[k] !== undefined) out[k] = f[k];
    out.pieces = frames.concat(f.pieces);
    return out;
  });

  return {
    grid: kit.grid,
    view: kit.view,
    parts: kit.parts,
    morph: kit.morph,
    gaze: kit.gaze,
    animations: kit.animations,
    faces: faces,
    state_faces: kit.state_faces,
  };
}

module.exports = { runtime };
