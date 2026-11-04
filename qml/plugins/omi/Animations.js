.pragma library
.import "../../../vendor/omi-kit/omi-kit.js" as Kit

// The single animation library.
//
// Everything that knows an animation's name or which face belongs to which
// state lives here: the daemon's status vocabulary, the kit's own modes, and
// the few effects Omi draws himself (the settings cog, the mute face). The avatar
// and the About window both read this file; nothing else keeps a second copy
// of the list.
//
// The kit file (`vendor/omi-kit/omi-kit.js`) is generated from `vendor/omi-kit/omi.json`
// by `tools/build-kit.js`; this file only adds the mapping and the effects.

// Daemon status → kit mode id.
var stateModes = {
  "offline": "logo",
  "idle": "idle",
  "listening": "listening",
  "transcribing": "typing",
  "thinking": "thinking",
  "speaking": "idle",
  "sleeping": "sleeping",
  "error": "warning"
}

// Effects are not kit modes: the avatar draws them itself. `id` is what the
// About picker selects, `label` is the human sentence shown under it.
var effects = [
  {
    id: "settings",
    name: "Settings wheel",
    group: "Omi",
    label: "Omi is adjusting",
    kind: "effect"
  },
  {
    id: "mute",
    name: "Mute listening",
    group: "Omi",
    label: "Omi is not listening",
    kind: "effect"
  }
]

var groupOrder = ["Core", "Thinking", "System states", "Emotions", "Extras", "Omi", ""]

function modes() {
  var out = []
  var raw = Kit.kit.modes || []
  for (var i = 0; i < raw.length; i++) {
    var mode = raw[i]
    out.push({
      id: String(mode.id),
      name: String(mode.name || mode.id),
      group: String(mode.group || "Omi"),
      label: String(mode.label || ""),
      kind: String(mode.kind || "state")
    })
  }
  return out
}

function all() {
  return modes().concat(effects)
}

// The About picker: kit groups first, the Omi effects next, the bare logo last.
function sorted() {
  var list = all()
  list.sort(function (a, b) {
    var ga = groupOrder.indexOf(a.group)
    var gb = groupOrder.indexOf(b.group)
    if (ga !== gb) return ga - gb
    return String(a.name).localeCompare(String(b.name))
  })
  return list
}

function find(id) {
  var list = all()
  for (var i = 0; i < list.length; i++) {
    if (list[i].id === id) return list[i]
  }
  return null
}

function label(id) {
  var found = find(id)
  return found ? found.label : ""
}

function isEffect(id) {
  var found = find(id)
  return found ? found.kind === "effect" : false
}

function modeFor(status) {
  return stateModes[status] || "idle"
}

// How long one showing of an animation should last when played on Omi.
// Reactions carry the kit's hold; looping states get one short cycle.
// One loop of a mode's own animations (duration + rest), in milliseconds.
// Used by the idle listening pulse: three loops, pause, repeat.
function loopMs(id) {
  var raw = Kit.kit.modes || []
  var animations = Kit.kit.animations || {}
  for (var i = 0; i < raw.length; i++) {
    if (String(raw[i].id) !== id) continue
    var longest = 0
    var pieces = raw[i].pieces || []
    for (var j = 0; j < pieces.length; j++) {
      var name = pieces[j].anim
      // The generic eye blink is not the mode's signature loop; the
      // listening waves are. Ignore the face parts when measuring.
      if (name === "eye" || name === "brow") continue
      var anim = animations[name]
      if (!anim) continue
      var total = (Number(anim.duration) || 0) + (Number(anim.rest) || 0)
      if (total > longest) longest = total
    }
    return longest > 0 ? longest * 1000 : 2000
  }
  return 2000
}

function hold(id) {
  var raw = Kit.kit.modes || []
  for (var i = 0; i < raw.length; i++) {
    if (String(raw[i].id) === id) {
      var held = Number(raw[i].hold)
      return isFinite(held) && held > 0 ? held : 1.6
    }
  }
  return 1.5
}
