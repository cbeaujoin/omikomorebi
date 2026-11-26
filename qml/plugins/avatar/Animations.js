.pragma library
.import "../../../vendor/avatars/kits.js" as Kits

// The single animation library, per character.
//
// Everything that knows an animation's name or which mode belongs to which
// state lives here: the daemon's status vocabulary, the active kit's modes,
// its app-level state_faces table, and the few effects the avatar draws
// itself (the settings cog, the mute face). The avatar and the settings
// gallery both read this file; nothing else keeps a second copy of the list.
//
// The kits (`vendor/avatars/<id>/kit.json`) and app tables
// (`vendor/avatars/<id>/app.json`) are bundled by `tools/avatars/build.js`
// into `vendor/avatars/kits.js`; this file only adapts them to the UI.

// Effects are not kit modes: the avatar draws them itself. `id` is what the
// gallery selects, `label` is the human sentence shown under it. They sit
// with the state faces: both answer a state (settings open, listening muted)
// rather than expressing something.
var effects = [
  {
    id: "settings",
    name: "Settings wheel",
    group: "State faces",
    label: "The character is adjusting",
    kind: "effect"
  },
  {
    id: "mute",
    name: "Mute listening",
    group: "State faces",
    label: "The character is not listening",
    kind: "effect"
  }
]

var groupOrder = [
  "Core", "System states", "Thinking", "Notifications", "Emotions",
  "Actions", "Requests", "State faces", ""
]

function kit(avatar) {
  return Kits.kits[avatar] || Kits.kits[Kits.defaultAvatar] || {}
}

function app(avatar) {
  return Kits.apps[avatar] || Kits.apps[Kits.defaultAvatar] || {}
}

function name(avatar) {
  var meta = app(avatar)
  return String(meta.name || avatar || "")
}

function faces(avatar) {
  var out = []
  var raw = kit(avatar).modes || []
  for (var i = 0; i < raw.length; i++) {
    var mode = raw[i]
    out.push({
      id: String(mode.id),
      name: String(mode.name || mode.id),
      group: String(mode.group || ""),
      label: String(mode.label || ""),
      kind: String(mode.kind || "state")
    })
  }
  return out
}

function all(avatar) {
  return faces(avatar).concat(effects)
}

// The gallery: the groups in `groupOrder`, then the mode's name; an entry
// without a group lands last.
function sorted(avatar) {
  var list = all(avatar)
  list.sort(function (a, b) {
    var ga = groupOrder.indexOf(a.group)
    var gb = groupOrder.indexOf(b.group)
    if (ga !== gb) return ga - gb
    return String(a.name).localeCompare(String(b.name))
  })
  return list
}

function find(avatar, id) {
  var list = all(avatar)
  for (var i = 0; i < list.length; i++) {
    if (list[i].id === id) return list[i]
  }
  return null
}

function label(avatar, id) {
  var found = find(avatar, id)
  return found ? found.label : ""
}

function hasMode(avatar, id) {
  var raw = kit(avatar).modes || []
  for (var i = 0; i < raw.length; i++) {
    if (String(raw[i].id) === String(id)) return true
  }
  return false
}

// Daemon status → kit mode id, from the active character's state_faces table.
function modeFor(avatar, status) {
  var map = app(avatar).state_faces || {}
  if (map[status]) return map[status]
  if (map.idle) return map.idle
  var modes = kit(avatar).modes || []
  return modes.length ? String(modes[0].id) : "logo"
}

// One loop of a mode's own animations (duration + rest), in milliseconds.
// Used by the idle listening pulse: three loops, pause, repeat.
function loopMs(avatar, id) {
  var raw = kit(avatar).modes || []
  var animations = kit(avatar).animations || {}
  for (var i = 0; i < raw.length; i++) {
    if (String(raw[i].id) !== id) continue
    var longest = 0
    var pieces = raw[i].pieces || []
    for (var j = 0; j < pieces.length; j++) {
      var animName = pieces[j].anim
      // The generic eye blink and the aura pulse are not the mode's
      // signature loop; the listening waves are. Ignore them when measuring.
      if (animName === "eye" || animName === "brow" || animName === "aura") continue
      var anim = animations[animName]
      if (!anim) continue
      var total = (Number(anim.duration) || 0) + (Number(anim.rest) || 0)
      if (total > longest) longest = total
    }
    return longest > 0 ? longest * 1000 : 2000
  }
  return 2000
}

function hold(avatar, id) {
  var raw = kit(avatar).modes || []
  for (var i = 0; i < raw.length; i++) {
    if (String(raw[i].id) === id) {
      var held = Number(raw[i].hold)
      return isFinite(held) && held > 0 ? held : 1.6
    }
  }
  return 1.5
}
