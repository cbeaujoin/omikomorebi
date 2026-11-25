// The push-to-talk chord, translated once for both cards. A Qt key event as
// an xkb keysym Hyprland understands; modifier-only presses wait for the rest
// of the chord. Mouse buttons use the evdev numbers Hyprland spells as
// `mouse:272` and up. Kept as a plain script because QML scripts cannot import
// one another.
.pragma library

function name(event) {
  switch (event.key) {
    case Qt.Key_Escape: return "Escape"
    case Qt.Key_Tab: return "Tab"
    case Qt.Key_Backtab: return "ISO_Left_Tab"
    case Qt.Key_Backspace: return "BackSpace"
    case Qt.Key_Return:
    case Qt.Key_Enter: return "Return"
    case Qt.Key_Insert: return "Insert"
    case Qt.Key_Delete: return "Delete"
    case Qt.Key_Home: return "Home"
    case Qt.Key_End: return "End"
    case Qt.Key_PageUp: return "Prior"
    case Qt.Key_PageDown: return "Next"
    case Qt.Key_Left: return "left"
    case Qt.Key_Right: return "right"
    case Qt.Key_Up: return "up"
    case Qt.Key_Down: return "down"
    case Qt.Key_Print: return "Print"
    case Qt.Key_Menu: return "Menu"
    case Qt.Key_CapsLock: return "Caps_Lock"
    case Qt.Key_NumLock: return "Num_Lock"
    case Qt.Key_ScrollLock: return "Scroll_Lock"
    case Qt.Key_Pause: return "Pause"
    case Qt.Key_VolumeUp: return "XF86AudioRaiseVolume"
    case Qt.Key_VolumeDown: return "XF86AudioLowerVolume"
    case Qt.Key_VolumeMute: return "XF86AudioMute"
    case Qt.Key_MediaPlay: return "XF86AudioPlay"
    case Qt.Key_MediaPause: return "XF86AudioPause"
    case Qt.Key_MediaStop: return "XF86AudioStop"
    case Qt.Key_MediaNext: return "XF86AudioNext"
    case Qt.Key_MediaPrevious: return "XF86AudioPrev"
    case Qt.Key_MonBrightnessUp: return "XF86MonBrightnessUp"
    case Qt.Key_MonBrightnessDown: return "XF86MonBrightnessDown"
  }
  if (event.key >= Qt.Key_F1 && event.key <= Qt.Key_F35)
    return "F" + (event.key - Qt.Key_F1 + 1)
  if (event.key === Qt.Key_Shift || event.key === Qt.Key_Control
      || event.key === Qt.Key_Alt || event.key === Qt.Key_Meta
      || event.key === Qt.Key_AltGr || event.key === Qt.Key_Super_L
      || event.key === Qt.Key_Super_R || event.key === Qt.Key_Hyper_L)
    return ""
  var text = String(event.text || "")
  if (text.length === 1) {
    var ch = text.toLowerCase()
    var names = {
      " ": "space", "-": "minus", "=": "equal", "+": "plus",
      "/": "slash", ",": "comma", ".": "period", ";": "semicolon",
      "'": "apostrophe", "[": "bracketleft", "]": "bracketright",
      "\\": "backslash", "`": "grave", "~": "asciitilde",
      "!": "exclam", "@": "at", "#": "numbersign", "$": "dollar",
      "%": "percent", "^": "asciicircum", "&": "ampersand",
      "*": "asterisk", "(": "parenleft", ")": "parenright",
      "_": "underscore", "{": "braceleft", "}": "braceright",
      "|": "bar", ":": "colon", "\"": "quotedbl",
      "<": "less", ">": "greater", "?": "question"
    }
    return names[ch] || ch
  }
  return ""
}

function modifiers(flags) {
  var mods = []
  if (flags & Qt.MetaModifier) mods.push("SUPER")
  if (flags & Qt.ControlModifier) mods.push("CTRL")
  if (flags & Qt.AltModifier) mods.push("ALT")
  if (flags & Qt.ShiftModifier) mods.push("SHIFT")
  return mods
}

function chord(event) {
  var key = name(event)
  if (key === "") return ""
  var parts = modifiers(event.modifiers)
  parts.push(key)
  return parts.join(" + ")
}

function mouseName(button) {
  var qt = Number(button)
  if (qt === 1) return "mouse:272"   // Qt.LeftButton
  if (qt === 2) return "mouse:273"   // Qt.RightButton
  if (qt === 4) return "mouse:274"   // Qt.MiddleButton
  if (qt >= 8 && qt <= 0x04000000 && (qt & (qt - 1)) === 0) {
    var step = Math.round(Math.log2(qt)) - 3
    if (step >= 0 && step <= 17) return "mouse:" + (275 + step)
  }
  return ""
}

function mouseChord(button, flags) {
  var key = mouseName(button)
  if (key === "") return ""
  var parts = modifiers(flags)
  parts.push(key)
  return parts.join(" + ")
}

// The raw setting in human words ("mouse:275" -> "side button").
function label(key) {
  var pieces = String(key || "F8").trim().split(/\s*\+\s*/)
  var last = pieces[pieces.length - 1]
  var names = {
    "mouse:272": "left click",
    "mouse:273": "right click",
    "mouse:274": "middle click",
    "mouse:275": "side button",
    "mouse:276": "extra button",
    "mouse:277": "forward button",
    "mouse:278": "back button"
  }
  var pretty = names[last.toLowerCase()]
  if (pretty) pieces[pieces.length - 1] = pretty
  else if (last.toLowerCase().indexOf("mouse:") === 0)
    pieces[pieces.length - 1] = "mouse button " + last.slice(6)
  return pieces.join(" + ")
}
