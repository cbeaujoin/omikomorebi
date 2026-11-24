pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import Quickshell.Io
import qs.Commons
import "../omi"
import "../omi/Animations.js" as Animations
import "../Size.js" as Size
import "SettingsIndex.js" as SettingsIndex
import "../../../vendor/avatars/kits.js" as Kits

// Omi's settings card: a section menu on the left (Look, Behavior, Voice,
// Media, Agent, Animations, About) and the active section on the right, in
// the style of the Hyprdrive panel. It is still a pure view: it reads the
// daemon's config and emits intents; nothing here writes files or talks to
// the socket directly.
Item {
  id: root

  property var config: ({})
  // The live avatar push from the daemon (the config copy can lag a ctl set).
  property string avatar: ""
  // The agents Omarchy knows, described by the daemon's config reply:
  // {id, name, installed, drivable, default, selected}.
  property var agents: []
  // The piper voices this machine has, described by the same reply:
  // {id: "<abs .onnx path>", text: "<stem>", current: bool}, current first.
  // The plugin installs nothing, so this is exactly what is on disk.
  property var voices: []
  // voxtype's whisper model, from the daemon: {model, english_only}.
  property var voxtype: ({})
  // The push-to-talk key's live state: {enabled, key, bound}.
  property var ptt: ({})
  property bool piperInstalled: false
  // Kokoro is a worker + downloaded assets: the reply says whether the
  // provisioner has run, which voices it recorded, and what is missing.
  property var kokoroVoices: []
  property bool kokoroReady: false
  property string kokoroNote: ""
  // The wake ear, as the daemon reports it (enabled/armed/running/…), and the
  // models it can offer: a custom one under wakewords/, or a builtin name.
  property var wake: ({})
  property var wakeModels: []
  // `wake test`'s live summary: {active, seconds_left, samples, median, max, wakes}.
  property var wakeTest: ({})
  // What the daemon is doing right now, so a test control can show the stop
  // square while the thing it started is still running.
  property string daemonState: ""
  readonly property bool voicePlaying: root.daemonState === "speaking"
  // The microphone is only open during the capture itself: once voxtype is
  // transcribing there is nothing left to stop, so the control goes back to
  // its resting shape.
  readonly property bool listeningNow: root.daemonState === "listening"
  readonly property bool wakeTesting: !!root.wakeTest && root.wakeTest.active === true
  // True while the character on the desktop is playing a mode from this card.
  property bool playbackActive: false
  property var skills: []
  property string skillsNotice: ""
  property bool skillsFailed: false
  property bool skillsBusy: false
  // The live box size from the overlay: the wheel and the right-drag change it
  // outside this card, and the slider follows until the user grabs it.
  property int liveSize: 240
  property int pendingSize: 240
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"

  signal closeRequested()
  signal patch(var value)      // a config patch object
  signal mute(var value)       // {listen?: bool, voice?: bool}
  signal sizeRequested(int px)
  signal testVoice()
  signal wakeTestRequested()
  signal wakeTestStopRequested()
  signal testListen()
  signal cancelRequested()
  signal chatReset()
  signal pickAgent()
  signal skillsRequested()
  signal skillsLinkRequested(string id)
  signal skillsUnlinkRequested(string id)
  signal skillsInstallRequested()
  signal voxtypeConfig()
  signal demoMotion()
  signal playAnimation(string id, int times)
  signal stopPlayback()

  readonly property var defaultAgentRow: {
    const list = root.agents || []
    for (let i = 0; i < list.length; i++) {
      const row = list[i]
      if (row && row.default === true) return row
    }
    return null
  }

  readonly property bool defaultAgentInstalled:
    !!root.defaultAgentRow && root.defaultAgentRow.installed === true

  readonly property string defaultAgentName:
    root.defaultAgentRow ? String(root.defaultAgentRow.name || root.defaultAgentRow.id) : ""

  readonly property int buttonHeight: 26
  readonly property int rowGap: 8
  // Voice output is off, piper, or kokoro; the model/voice row only means
  // something when an engine is on (and when that engine can run).
  readonly property bool voiceOn: root.cfg("tts", "off") !== "off"
  readonly property bool engineIsKokoro: root.cfg("tts", "off") === "kokoro"
  property bool pickerOpen: false

  // The service wiring: the plugin links the user unit and the CLI on first
  // load, and this row is the off switch. It shells out to the same helper so
  // there is one source of truth for "is the service on".
  readonly property string wirePath:
    Qt.resolvedUrl("../../../bin/omikomorebi-wire").toString().replace(/^file:\/\//, "")
  property bool serviceOn: true
  property string serviceNote: ""

  function refreshService() {
    if (root.wirePath === "") return
    serviceStatus.running = true
  }

  function setService(enabled) {
    root.serviceNote = ""
    serviceToggle.mode = enabled ? "on" : "off"
    serviceToggle.running = true
  }

  Process {
    id: serviceStatus
    command: ["python3", root.wirePath, "status", "--json"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          const info = JSON.parse(String(text || "{}"))
          root.serviceOn = String(info.service) !== "off"
        } catch (error) {
          root.serviceNote = "cannot read the service status"
        }
      }
    }
  }

  Process {
    id: serviceToggle
    property string mode: "on"
    command: ["python3", root.wirePath, mode]
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        const line = String(text || "").trim().split("\n")[0]
        root.serviceNote = line
        // A successful toggle says nothing on stderr; re-read the state then.
        if (line === "") root.refreshService()
      }
    }
  }

  // The left-nav section and the animation preview (the old About picker).
  property string section: "look"
  property string previewMode: "idle"
  property string version: ""
  property string author: ""
  function show(name) {
    root.cancelKeyCapture()
    root.section = String(name || "look")
    root.query = ""
    searchField.text = ""
    if (root.section === "behavior") root.refreshService()
    if (root.section === "agent") root.refreshSkills()
  }

  onSectionChanged: {
    root.cancelKeyCapture()
    if (root.section === "behavior") root.refreshService()
    if (root.section === "agent") root.refreshSkills()
  }
  onPttOnChanged: if (!root.pttOn) root.cancelKeyCapture()
  onSkillsChanged: root.skillsBusy = false

  function refreshSkills() {
    root.skillsBusy = false
    root.skillsRequested()
  }

  function skillState(row) {
    if (!row) return ""
    if (row.linked) return "linked"
    if (row.installed) return "not linked"
    return String(row.id) === "mocchi" ? "not installed" : "missing"
  }

  // The search box: matches come from the static index, and a pick switches
  // to the entry's section and scrolls to its heading.
  property string query: ""
  readonly property var searchResults: SettingsIndex.search(root.query)

  function clearSearch() {
    root.query = ""
    searchField.text = ""
  }

  function sectionTitle(id) {
    for (var i = 0; i < root.navSections.length; i++) {
      if (root.navSections[i].id === id) return String(root.navSections[i].title)
    }
    return ""
  }

  function jumpTo(entry) {
    if (!entry) return
    root.section = String(entry.section || "look")
    root.clearSearch()
    // Let the section page become visible and lay out before measuring it.
    root.pendingAnchor = String(entry.anchor || "")
    jumpTimer.restart()
  }

  property string pendingAnchor: ""
  Timer {
    id: jumpTimer
    interval: 60
    onTriggered: root.scrollToAnchor(root.pendingAnchor)
  }

  // One command per drag frame is wasteful; 30 ms still feels live.
  Timer {
    id: sizeTimer
    interval: 30
    onTriggered: root.sizeRequested(root.pendingSize)
  }

  function requestSize(value) {
    root.pendingSize = Math.round(value)
    sizeTimer.restart()
  }

  onLiveSizeChanged: if (!sizeSlider.pressed) sizeSlider.value = root.liveSize

  function scrollToAnchor(anchor) {
    if (anchor === "") return
    for (var i = 0; i < contentColumn.children.length; i++) {
      var page = contentColumn.children[i]
      if (!page || !page.visible || !page.children) continue
      for (var j = 0; j < page.children.length; j++) {
        var item = page.children[j]
        if (item && item.objectName === anchor) {
          var most = Math.max(0, contentScroll.contentHeight - contentScroll.height)
          contentScroll.contentY = Math.max(0, Math.min(most, item.y - 4))
          return
        }
      }
    }
  }

  readonly property string activeAvatar: {
    var id = String(root.avatar || root.cfg("avatar", Kits.defaultAvatar))
    return (Kits.kits[id] && Kits.apps[id]) ? id : Kits.defaultAvatar
  }
  readonly property var avatarList: Kits.avatars || []
  readonly property bool fullMotion: {
    var meta = Kits.apps[root.activeAvatar] || {}
    var caps = meta.capabilities || {}
    return String(caps.motion_styles || "full") === "full"
  }
  // What the character actually does with the stored style. Overlay.qml falls
  // back without rewriting the setting, so a Ghostmi style kept after switching
  // to Omi must not be shown as if Omi were using it.
  // Whether a path exists to mute at all — the rule the right-click menu
  // applies by hiding the row. Settings keeps the row and disables it, so the
  // card does not reflow when a mode is switched off.
  // The same rule the right-click menu applies: a mute only exists while its
  // path is on. `voiceOn` is declared with the voice rows; listening is either
  // hands-free mode.
  readonly property bool listeningOn: root.wakeOn || root.alwaysOn

  readonly property string motionStyle: String(root.cfg("motion_style", "calm"))
  function motionStyleName(id) {
    if (id === "matrix-stylized") return "matrix"
    if (id === "matrix-particle") return "particles"
    return String(id)
  }
  readonly property string motionStyleInEffect: {
    if (root.fullMotion) return root.motionStyle
    if (root.motionStyle === "jelly" || root.motionStyle === "matrix-stylized"
        || root.motionStyle === "matrix-particle") return "bouncy"
    // Teleport's CRT jump needs a full-motion pack too (see Overlay.motionName).
    if (root.motionStyle === "rolling" || root.motionStyle === "teleport") return "calm"
    return root.motionStyle
  }
  readonly property string activeCharacter: {
    var meta = Kits.apps[root.activeAvatar] || {}
    return String(meta.name || root.activeAvatar)
  }

  onActiveAvatarChanged: {
    if (!Animations.hasMode(root.activeAvatar, root.previewMode) &&
        root.previewMode !== "settings" && root.previewMode !== "mute")
      root.previewMode = Animations.modeFor(root.activeAvatar, "idle")
  }

  readonly property color dimInk: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)

  // The left menu: id, label, Nerd Font glyph.
  readonly property var navSections: [
    { id: "look", title: "Look", glyph: "󰏘" },
    { id: "movement", title: "Movement", glyph: "󰒊" },
    { id: "behavior", title: "Behavior", glyph: "󰒓" },
    { id: "voice", title: "Voice", glyph: "󰍬" },
    { id: "media", title: "Media", glyph: "󰝚" },
    { id: "agent", title: "Agent", glyph: "󰚩" },
    { id: "animations", title: "Animations", glyph: "󰐊" },
    { id: "about", title: "About", glyph: "󰋽" }
  ]

  // One list, two vocabularies: the ears take voxtype's code, the mouth the
  // reply language's display name.
  readonly property var languages: [
    { code: "en", name: "English" },
    { code: "fr", name: "Français" },
    { code: "de", name: "Deutsch" },
    { code: "es", name: "Español" },
    { code: "it", name: "Italiano" },
    { code: "pt", name: "Português" },
    { code: "nl", name: "Nederlands" },
    { code: "pl", name: "Polski" },
    { code: "sv", name: "Svenska" },
    { code: "da", name: "Dansk" },
    { code: "fi", name: "Suomi" },
    { code: "no", name: "Norsk" },
    { code: "tr", name: "Türkçe" },
    { code: "ru", name: "Русский" },
    { code: "uk", name: "Українська" },
    { code: "ar", name: "العربية" },
    { code: "hi", name: "हिन्दी" },
    { code: "zh", name: "中文" },
    { code: "ja", name: "日本語" },
    { code: "ko", name: "한국어" }
  ]

  function pttKey() {
    var key = String(root.cfg("listen.ptt_key", "F8")).trim()
    return key === "" ? "F8" : key
  }

  // The push-to-talk key is captured, not typed: while `capturingKey` is on,
  // the card dims and the next real chord — a key or a mouse button — is
  // written back in Hyprland's syntax. Modifier-only presses just wait for
  // the rest of the chord.
  property bool capturingKey: false

  function beginKeyCapture() {
    root.capturingKey = true
    keyField.forceActiveFocus()
  }

  function endKeyCapture() {
    root.capturingKey = false
  }

  function setPttKey(chord) {
    if (chord !== String(root.cfg("listen.ptt_key", "F8")))
      root.patch(root.nested("listen.ptt_key", chord))
  }

  // The chord as it reads on screen: a raw "mouse:275" means nothing to a
  // person, and the field shows the setting the daemon actually bound.
  function pttKeyLabel() {
    var pieces = String(root.pttKey()).split(/\s*\+\s*/)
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
    var name = names[last.toLowerCase()]
    if (name) pieces[pieces.length - 1] = name
    else if (last.toLowerCase().indexOf("mouse:") === 0)
      pieces[pieces.length - 1] = "mouse button " + last.slice(6)
    return pieces.join(" + ")
  }

  // A Qt key event as an xkb keysym name Hyprland understands. Printable
  // characters keep their keysym ("a", "1"); punctuation gets the name xkb
  // uses ("plus", "slash"); the special keys are spelled out.
  function keyCaptureName(event) {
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
    // A modifier alone changes the chord; wait for the real key.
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

  function chordModifiers(modifiers) {
    var mods = []
    if (modifiers & Qt.MetaModifier) mods.push("SUPER")
    if (modifiers & Qt.ControlModifier) mods.push("CTRL")
    if (modifiers & Qt.AltModifier) mods.push("ALT")
    if (modifiers & Qt.ShiftModifier) mods.push("SHIFT")
    return mods
  }

  function keyCaptureChord(event) {
    var name = root.keyCaptureName(event)
    if (name === "") return ""
    var mods = root.chordModifiers(event.modifiers)
    mods.push(name)
    return mods.join(" + ")
  }

  // A mouse button as Hyprland spells it. Qt (on Wayland) hands out its own
  // button flags, and QtWayland maps evdev 0x113 upward straight onto
  // BackButton (8), ForwardButton (16), TaskButton (32)… so 272+n follows.
  function mouseCaptureName(button) {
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

  function mouseCaptureChord(button, modifiers) {
    var name = root.mouseCaptureName(button)
    if (name === "") return ""
    var mods = root.chordModifiers(modifiers)
    mods.push(name)
    return mods.join(" + ")
  }

  function cancelKeyCapture() {
    if (root.capturingKey) root.endKeyCapture()
  }

  function hearingLanguages() {
    var out = [{ id: "", text: "Auto (voxtype's default)" }]
    for (var i = 0; i < root.languages.length; i++) {
      var l = root.languages[i]
      out.push({ id: l.code, text: l.name + "  (" + l.code + ")" })
    }
    return out
  }

  function replyLanguages() {
    var out = [{ id: "", text: "Match the user" }]
    for (var i = 0; i < root.languages.length; i++)
      out.push({ id: root.languages[i].name, text: root.languages[i].name })
    return out
  }

  function languageIndex(list, value) {
    for (var i = 0; i < list.length; i++)
      if (String(list[i].id) === String(value)) return i
    return 0
  }

  // The piper voices, as {id, text} for the shared Select. The daemon puts the
  // configured model first (marked "(missing)" when the file is gone), so the
  // picker always has a row and can never hide the model in use.
  function voiceOptions() {
    var list = root.voices || []
    var out = []
    for (var i = 0; i < list.length; i++) {
      var row = list[i] || ({})
      out.push({ id: String(row.id || ""), text: String(row.text || row.id || "") })
    }
    return out
  }

  function voiceIndex(value) {
    var opts = root.voiceOptions()
    for (var i = 0; i < opts.length; i++)
      if (opts[i].id === String(value)) return i
    return 0
  }

  // Kokoro's voices are the style names the provisioner recorded; an empty
  // list is the honest "not installed" (the picker is greyed, never guessed).
  function kokoroVoiceOptions() {
    var list = root.kokoroVoices || []
    var out = []
    for (var i = 0; i < list.length; i++) {
      var row = list[i] || ({})
      out.push({ id: String(row.id || ""), text: String(row.text || row.id || "") })
    }
    return out
  }

  function kokoroVoiceIndex(value) {
    var opts = root.kokoroVoiceOptions()
    for (var i = 0; i < opts.length; i++)
      if (opts[i].id === String(value)) return i
    return 0
  }

  // The wake models the daemon found: a custom one first, then the builtins
  // the venv carries (an unavailable one says so instead of disappearing).
  function wakeModelOptions() {
    var list = root.wakeModels || []
    var out = []
    for (var i = 0; i < list.length; i++) {
      var row = list[i] || ({})
      var label = String(row.text || row.id || "")
      if (row.available !== true) label += "  (not installed)"
      out.push({ id: String(row.id || ""), text: label })
    }
    return out
  }

  function wakeModelIndex(value) {
    var opts = root.wakeModelOptions()
    for (var i = 0; i < opts.length; i++)
      if (opts[i].id === String(value)) return i
    return 0
  }

  readonly property bool wakeOn: root.cfg("wakeword.enabled", false) === true
  // Wake wins while it is on: the daemon arms one capture loop, so a config
  // that still says `listen.always` reads as "wake word" here, not as two
  // lit modes.
  readonly property bool pttOn: root.cfg("listen.ptt", false) === true && !root.wakeOn
  readonly property bool alwaysOn: root.cfg("listen.always", false) === true
                                   && !root.wakeOn && !root.pttOn

  // The three hands-free modes share the microphone, so they are one choice.
  function setListening(mode) {
    root.patch({
      "listen": { "always": mode === "always", "ptt": mode === "ptt" },
      "wakeword": { "enabled": mode === "wake" }
    })
  }

  function wakeStatusArmed() {
    return (root.wake || ({})).armed === true
  }

  function animationOptions() {
    var list = Animations.sorted(root.activeAvatar)
    var out = []
    for (var i = 0; i < list.length; i++) {
      var m = list[i]
      out.push({ id: String(m.id), text: String(m.name) + (m.group ? "  ·  " + m.group : "") })
    }
    return out
  }

  function animationIndex() {
    var opts = root.animationOptions()
    for (var i = 0; i < opts.length; i++)
      if (String(opts[i].id) === root.previewMode) return i
    return 0
  }

  readonly property string inkSetting: String(cfg("ink", "theme"))
  readonly property bool inkIsHex: /^#[0-9a-fA-F]{6}$/.test(inkSetting)
  readonly property color inkColor: inkIsHex ? inkSetting : accent

  readonly property string placementMode: String(cfg("position_mode", "smart_follow"))

  function placementFollowsWindows(mode) {
    return ["smart_follow", "window_corners", "window_perimeter", "whitespace"]
      .indexOf(String(mode)) >= 0
  }

  function placementRoams(mode) {
    const id = String(mode)
    if (["free_placement", "smart_follow"].indexOf(id) >= 0) return false
    // Window corners and window perimeter both roam the current active window
    // even while Follow window switches is on.
    return true
  }

  readonly property string movementSummary: {
    const mode = root.placementMode
    var where = "Smart follow: cursor-steered"
    if (mode === "window_corners") where = "Window corners"
    else if (mode === "window_perimeter") where = "Window perimeter"
    else if (mode === "screen_corners") where = "Screen corners"
    else if (mode === "screen_perimeter") where = "Screen perimeter"
    else if (mode === "whitespace") where = "Whitespace"
    else if (mode === "free_placement") where = "Manual"
    var roam = "no roaming"
    if (root.placementRoams(mode)) {
      const profile = String(root.cfg("motion_profile", "normal"))
      if (profile === "calm") roam = "roams every 60 s"
      else if (profile === "energetic") roam = "roams every 8 s"
      else if (profile !== "off") roam = "roams every 20 s"
    }
    var follow = ""
    if (root.placementFollowsWindows(mode)) {
      follow = root.cfg("follow_active", true) === true
        ? " · follows windows"
        : " · stays on window switches"
    } else if (mode !== "free_placement") {
      follow = " · screen-anchored"
    }
    const transit = root.cfg("motion_on", true) === false
      ? "instant transit"
      : String(root.cfg("motion_style", "calm")) + " transit"
    if (mode === "smart_follow") return where + follow + " · " + transit
    return where + follow + " · " + roam + " · " + transit
  }

  readonly property string positionHelp: {
    const mode = root.placementMode
    if (mode === "window_corners")
      return "The active window's four corners, clockwise (TL → TR → BR → BL). At each corner there are two outside choices (side-aligned or edge-aligned); a spot outside the active window always wins, then the one with less overlap and more free gap. A clamped-inside spot is used only when both choices are inside (a full-height window at the screen edge). A window switch follows to TL, then roaming steps through the four corners of the current active window — even while Follow window switches is on."
    if (mode === "window_perimeter")
      return "The active window's frame: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Each stop is used outside the window when it fits on the screen, clamped inside at the screen edge otherwise. A window switch follows to TL, then roaming walks the frame of the current active window — even while Follow window switches is on."
    if (mode === "screen_corners")
      return "The screen's four corners, clockwise (TL → TR → BR → BL). It is screen-based, so window switches never move it; a monitor change or first placement lands on TL. Roaming walks all four corners in order, including a corner a window covers."
    if (mode === "screen_perimeter")
      return "The screen's eight rim stops, clockwise: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Screen-based: window switches never move it; a monitor change or first placement lands on TL. Roaming walks all eight stops in order, including a stop a window covers."
    if (mode === "whitespace")
      return "The empty space between windows. Follows re-park when the gaps change; roaming moves between gaps. When no gap fits, it behaves as screen corners: a follow lands on TL and the roam walks the four-corner ring."
    if (mode === "free_placement")
      return "Manual: only you move him."
    return "The active window's outer frame, split into a 3×3 grid: three vertical columns and three horizontal rows. The pointer's cell asks for a frame position, and he never covers the active window: a position with no room outside it at a screen edge is replaced by the nearest position that is outside — ML falls back to MR, TL to TR — so the cell is intent, not a guarantee. At a corner there are two outside choices (side-aligned or edge-aligned); the one with less overlap and more free gap wins. The centre cell is a dead zone: from a diagonal corner it steps to that side's middle (BL/TL → ML, BR/TR → MR), otherwise it keeps the spot it has. When no position is outside (a full-screen window), he is forced to the top middle, above the app's content. A window/monitor change still re-anchors. Follows window switches; no autonomous roaming — the pointer is the clock."
  }

  readonly property string followHelp: {
    if (!root.placementFollowsWindows(root.placementMode))
      return "Not used: this placement is screen-based."
    if (root.cfg("follow_active", true) !== true) {
      return root.placementMode === "smart_follow"
        ? "Stay put on a window switch; the pointer still steers inside the active window."
        : "Stay put when the active window changes; roaming still applies."
    }
    if (root.placementMode === "smart_follow")
      return "Re-anchor when the active window changes. Inside the active window the pointer steers the frame."
    return "Re-anchor when the active window changes. The pointer crossing windows never moves him."
  }

  readonly property string moveHelp: {
    const profile = String(root.cfg("motion_profile", "normal"))
    if (profile === "off") return "Off: no autonomous moves. Window follows and the cursor-steered smart follow still work."
    if (profile === "calm") return "Calm: at most one autonomous move a minute, between this placement's spots."
    if (profile === "energetic") return "Energetic: at most one autonomous move every 8 seconds, between this placement's spots."
    return "Normal: at most one autonomous move every 20 seconds, between this placement's spots."
  }

  readonly property string activityHelp: {
    const level = String(cfg("idle_activity", "balanced"))
    if (level === "off") return "Off: no idle moods at all; he keeps his state face. Agent reactions still show."
    if (level === "calm") return "Calm: only the calm moods (4 in the rotation). Agent reactions outside this level are skipped."
    if (level === "lively") return "Lively: every rotatable mood (23 in the rotation), including the loud reactions."
    return "Balanced: calm and balanced moods (13 in the rotation). Agent reactions outside this level are skipped."
  }

  function cfg(path, fallback) {
    var node = config
    var parts = path.split(".")
    for (var i = 0; i < parts.length; i++) {
      if (node === null || node === undefined) return fallback
      node = node[parts[i]]
    }
    return node === undefined || node === null ? fallback : node
  }

  function nested(path, value) {
    var parts = path.split(".")
    var out = value
    for (var i = parts.length - 1; i >= 0; i--) {
      var wrap = ({})
      wrap[parts[i]] = out
      out = wrap
    }
    return out
  }

  component Btn: Rectangle {
    id: btn
    property string label: ""
    property bool active: false
    signal clicked()
    height: root.buttonHeight
    width: Math.max(44, labelText.implicitWidth + 20)
    radius: 6
    opacity: enabled ? 1 : 0.38
    color: btn.active ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
    border.width: 1
    border.color: btn.active ? root.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

    Text {
      id: labelText
      anchors.centerIn: parent
      text: btn.label
      color: btn.active ? root.accent : root.foreground
      font.pixelSize: 11
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: btn.clicked()
    }
  }

  // A test action as one icon, the way a player does it: the classical play
  // triangle at rest, a stop square while the thing it started is running.
  // Drawn rather than glyphed, so the shape does not depend on the font that
  // landed and stays crisp at the bar's pixel grid. The wake test, the voice
  // sample and the hearing check all use it.
  component PlayBtn: Rectangle {
    id: play
    property bool running: false
    signal clicked()
    height: root.buttonHeight
    width: root.buttonHeight
    radius: 6
    opacity: enabled ? 1 : 0.38
    color: play.running
      ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
    border.width: 1
    border.color: play.running
      ? root.accent
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

    Canvas {
      id: glyph
      anchors.centerIn: parent
      width: 14
      height: 14
      onPaint: {
        var ctx = getContext("2d")
        ctx.clearRect(0, 0, width, height)
        ctx.fillStyle = play.running ? root.accent : root.foreground
        if (play.running) {
          ctx.fillRect(3, 3, 8, 8)
        } else {
          ctx.beginPath()
          ctx.moveTo(4, 2)
          ctx.lineTo(12, 7)
          ctx.lineTo(4, 12)
          ctx.closePath()
          ctx.fill()
        }
      }
      Connections {
        target: play
        function onRunningChanged() { glyph.requestPaint() }
      }
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: play.clicked()
    }
  }

  // The hearing check is a capture, not a playback: a record dot that turns
  // into a stop square while the microphone is open, in the same red the chat
  // card uses for recording. The voxtype button next to it is a microphone
  // glyph and opens the voxtype app, so the two never read as the same thing.
  component RecBtn: Rectangle {
    id: rec
    property bool recording: false
    signal clicked()
    height: root.buttonHeight
    width: root.buttonHeight
    radius: 6
    opacity: enabled ? 1 : 0.38
    color: rec.recording
      ? Qt.rgba(0.97, 0.46, 0.56, 0.18)
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
    border.width: 1
    border.color: rec.recording
      ? "#f7768e"
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on border.color { ColorAnimation { duration: 120 } }

    Canvas {
      id: recGlyph
      anchors.centerIn: parent
      width: 14
      height: 14
      onPaint: {
        var ctx = getContext("2d")
        ctx.clearRect(0, 0, width, height)
        ctx.fillStyle = rec.recording ? "#f7768e" : root.foreground
        if (rec.recording) {
          ctx.fillRect(3, 3, 8, 8)
        } else {
          ctx.beginPath()
          ctx.arc(7, 7, 4.5, 0, Math.PI * 2)
          ctx.fill()
        }
      }
      Connections {
        target: rec
        function onRecordingChanged() { recGlyph.requestPaint() }
      }
    }
    // The mic is open: the same breathing ring the chat card's dictate button
    // wears, so a glance says which window is capturing.
    Rectangle {
      anchors.fill: parent
      radius: rec.radius
      color: "transparent"
      border.width: 2
      border.color: "#f7768e"
      visible: rec.recording
      SequentialAnimation on opacity {
        running: rec.recording
        loops: Animation.Infinite
        NumberAnimation { from: 0.6; to: 0.0; duration: 900 }
      }
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: rec.clicked()
    }
  }

  component Section: Text {
    color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.6)
    font.pixelSize: 10
    font.letterSpacing: 1
    font.capitalization: Font.AllUppercase
    topPadding: 6
  }

  component Field: TextField {
    height: root.buttonHeight
    color: root.foreground
    font.pixelSize: 11
    selectByMouse: true
    clip: true
    padding: 6
    background: Rectangle {
      radius: 6
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
      border.width: 1
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
    }
  }

  // One line in the About card's credit list. The arrow is the only clickable
  // part, so a stray click in the card never opens a browser.
  component CreditLine: Text {
    property string who: ""
    property string detail: ""
    property string url: ""
    width: parent.width
    wrapMode: Text.WordWrap
    color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
    font.pixelSize: 10
    textFormat: Text.RichText
    linkColor: root.accent
    text: "<b>" + who + "</b>"
          + (detail !== "" ? " — " + detail : "")
          + (url !== "" ? " <a href=\"" + url + "\">↗</a>" : "")
    onLinkActivated: function (target) { Qt.openUrlExternally(target) }
  }

  // A dropdown that draws its own list (a ComboBox popup could not carry its
  // delegate model across this component boundary). `openDown` says which
  // side of the control the list grows on.
  component Select: Item {
    id: sel
    property var options: []
    property int currentIndex: 0
    property bool openDown: true
    signal activated(int index)

    readonly property string currentText: {
      if (currentIndex < 0 || currentIndex >= options.length) return ""
      return String(options[currentIndex].text || "")
    }

    height: root.buttonHeight + 4
    width: 200
    // A disabled picker greys like Btn does; `enabled` itself already stops
    // the MouseArea and the popup's delegates from taking clicks.
    opacity: enabled ? 1 : 0.38
    onEnabledChanged: if (!enabled) popup.close()

    Rectangle {
      anchors.fill: parent
      radius: 6
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
      border.width: 1
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

      Text {
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.right: arrow.left
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        text: sel.currentText
        color: root.foreground
        font.pixelSize: 11
        elide: Text.ElideRight
      }
      Text {
        id: arrow
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: "v"
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
        font.pixelSize: 9
      }
      MouseArea {
        anchors.fill: parent
        cursorShape: sel.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: popup.opened ? popup.close() : popup.open()
      }
    }

    Popup {
      id: popup
      x: 0
      y: sel.openDown ? sel.height + 2 : -height - 2
      width: sel.width
      height: Math.min(list.contentHeight + 8, 280)
      padding: 4
      background: Rectangle {
        radius: 8
        color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.99)
        border.width: 1
        border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
      }
      contentItem: ListView {
        id: list
        clip: true
        model: sel.options
        currentIndex: sel.currentIndex
        boundsBehavior: Flickable.StopAtBounds
        delegate: Item {
          id: row
          required property int index
          required property var modelData
          width: list.width
          height: 26
          Rectangle {
            anchors.fill: parent
            radius: 5
            color: hover.hovered
              ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.18)
              : (row.index === sel.currentIndex
                 ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.10)
                 : "transparent")
          }
          Text {
            anchors.left: parent.left
            anchors.leftMargin: 8
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            text: row.modelData ? String(row.modelData.text || "") : ""
            color: row.index === sel.currentIndex ? root.accent : root.foreground
            font.pixelSize: 11
            elide: Text.ElideRight
          }
          HoverHandler { id: hover }
          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: {
              sel.activated(row.index)
              popup.close()
            }
          }
        }
      }
    }
  }

  // A threshold/silence slider that commits on release and then re-binds to
  // the config, so an external change (the agent, ctl) moves it too.
  component WakeSlider: Slider {
    id: wakeSlider
    property string key: ""
    property real initial: 0
    property int decimals: 2
    height: 24
    live: true
    value: Number(root.cfg(key, initial))
    onPressedChanged: {
      if (!pressed) {
        var factor = Math.pow(10, decimals)
        root.patch(root.nested(key, Math.round(value * factor) / factor))
        value = Qt.binding(function () { return Number(root.cfg(key, initial)) })
      }
    }
    background: Rectangle {
      x: 0
      y: (wakeSlider.height - height) / 2
      width: wakeSlider.width
      height: 4
      radius: 2
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.15)
      Rectangle {
        width: wakeSlider.visualPosition * parent.width
        height: parent.height
        radius: 2
        color: root.accent
      }
    }
    handle: Rectangle {
      x: wakeSlider.visualPosition * (wakeSlider.width - width)
      y: (wakeSlider.height - height) / 2
      width: 14
      height: 14
      radius: 7
      color: root.accent
      border.width: 2
      border.color: root.background
    }
  }

  Rectangle {
    anchors.fill: parent
    radius: 12
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.96)
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.2)

    MouseArea { anchors.fill: parent; onClicked: {} }

    // ---------------------------------------------------------------- header
    Item {
      id: header
      anchors.top: parent.top
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.margins: 16
      height: 28
      Text {
        id: settingsTitle
        anchors.verticalCenter: parent.verticalCenter
        text: "Settings"
        color: root.foreground
        font.pixelSize: 18
        font.bold: true
      }
      Field {
        id: searchField
        anchors.left: settingsTitle.right
        anchors.leftMargin: 16
        anchors.right: closeBtn.left
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        placeholderText: "search settings"
        text: root.query
        onTextEdited: root.query = text
        Keys.onEscapePressed: root.clearSearch()
        Keys.onReturnPressed: {
          if (root.searchResults.length > 0) root.jumpTo(root.searchResults[0])
        }
      }
      // The same drawn cross the chat header uses, not a word button.
      IconAction {
        id: closeBtn
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        glyph: "close"
        hint: "Close"
        ink: root.foreground
        accent: root.accent
        background: root.background
        onClicked: root.closeRequested()
      }
    }

    // ------------------------------------------------------------------ body
    Row {
      id: body
      anchors.top: header.bottom
      anchors.topMargin: 10
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.bottom: footer.top
      anchors.leftMargin: 16
      anchors.rightMargin: 16
      anchors.bottomMargin: 8
      spacing: 12

      // The sections, on the left.
      Column {
        id: nav
        width: 132
        spacing: 2
        Repeater {
          model: root.navSections
          Item {
            id: navRow
            required property var modelData
            readonly property bool active: root.section === modelData.id
            width: nav.width
            height: 32

            Rectangle {
              anchors.fill: parent
              radius: 8
              color: navRow.active
                ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
                : (navHover.hovered ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05) : "transparent")
              Behavior on color { ColorAnimation { duration: 120 } }

              Rectangle {
                visible: navRow.active
                width: 3
                height: parent.height * 0.5
                radius: 1.5
                anchors.left: parent.left
                anchors.leftMargin: 3
                anchors.verticalCenter: parent.verticalCenter
                color: root.accent
              }
            }
            Text {
              anchors.left: parent.left
              anchors.leftMargin: 16
              anchors.verticalCenter: parent.verticalCenter
              width: 16
              horizontalAlignment: Text.AlignHCenter
              text: navRow.modelData.glyph
              color: navRow.active ? root.accent : root.dimInk
              font.pixelSize: 14
            }
            Text {
              anchors.left: parent.left
              anchors.leftMargin: 40
              anchors.right: parent.right
              anchors.rightMargin: 8
              anchors.verticalCenter: parent.verticalCenter
              text: navRow.modelData.title
              elide: Text.ElideRight
              color: navRow.active ? root.foreground : root.dimInk
              font.pixelSize: 12
              font.weight: navRow.active ? Font.DemiBold : Font.Normal
            }
            HoverHandler { id: navHover }
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: {
                root.section = navRow.modelData.id
                root.clearSearch()
              }
            }
          }
        }
      }

      // The active section, on the right, in its own scroll.
      Rectangle {
        id: contentBox
        width: body.width - nav.width - body.spacing
        height: body.height
        radius: 10
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.035)
        border.width: 1
        border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)
        clip: true

        Flickable {
          id: contentScroll
          anchors.fill: parent
          anchors.margins: 12
          clip: true
          contentWidth: width
          contentHeight: contentColumn.height
          boundsBehavior: Flickable.StopAtBounds
          ScrollBar.vertical: ScrollBar { width: 6; policy: ScrollBar.AsNeeded }

          Column {
            id: contentColumn
            width: contentScroll.width - 8
            spacing: root.rowGap

      // --------------------------------------------------------------- search
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query !== ""

        Section {
          width: parent.width
          text: root.searchResults.length > 0
            ? root.searchResults.length + " setting(s)"
            : "No setting matches “" + root.query + "”"
        }
        Repeater {
          model: root.searchResults
          delegate: Rectangle {
            id: resultRow
            required property var modelData

            width: contentColumn.width
            height: 30
            radius: 6
            color: resultHover.hovered
              ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
              : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)

            Text {
              anchors.left: parent.left
              anchors.leftMargin: 10
              anchors.right: resultSection.left
              anchors.rightMargin: 8
              anchors.verticalCenter: parent.verticalCenter
              text: String(resultRow.modelData.label || "")
              color: root.foreground
              font.pixelSize: 11
              elide: Text.ElideRight
            }
            Text {
              id: resultSection
              anchors.right: parent.right
              anchors.rightMargin: 10
              anchors.verticalCenter: parent.verticalCenter
              text: root.sectionTitle(String(resultRow.modelData.section || ""))
              color: root.dimInk
              font.pixelSize: 10
            }
            HoverHandler { id: resultHover }
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: root.jumpTo(resultRow.modelData)
            }
          }
        }
      }

      // ----------------------------------------------------------------- look
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "look"

        Section { text: "Character"; objectName: "sec-character"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 8
          Repeater {
            model: root.avatarList
            delegate: Rectangle {
              id: avatarCard
              required property var modelData
              readonly property bool active:
                String(modelData.id) === root.activeAvatar
              width: 104
              height: 132
              radius: 8
              color: avatarCard.active
                ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
                : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
              border.width: 1
              border.color: avatarCard.active
                ? root.accent
                : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.22)

              Column {
                anchors.centerIn: parent
                spacing: 3
                OmiAvatar {
                  width: 64
                  height: 64
                  viewPixels: 64
                  avatar: String(avatarCard.modelData.id)
                  status: "idle"
                  overrideMode: Animations.modeFor(String(avatarCard.modelData.id), "idle")
                  animate: false
                  bodyMotion: false
                  ink: root.inkColor
                }
                Text {
                  width: 92
                  horizontalAlignment: Text.AlignHCenter
                  text: String(avatarCard.modelData.name || avatarCard.modelData.id)
                  color: avatarCard.active ? root.accent : root.foreground
                  font.pixelSize: 11
                  font.bold: avatarCard.active
                }
                Text {
                  width: 92
                  horizontalAlignment: Text.AlignHCenter
                  elide: Text.ElideRight
                  text: String(avatarCard.modelData.license || "")
                  color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.42)
                  font.pixelSize: 8
                }
              }
              MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.patch(root.nested("avatar", String(avatarCard.modelData.id)))
              }
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Ghostmi is an original character under this plugin's MIT license. "
                + "Omi is Taha Hossein Nejad's mascot, shipped unmodified from the official kit; "
                + "the Omi design is not covered by the MIT license."
        }

        Section { text: "Ink"; objectName: "sec-ink"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "theme"
            active: root.inkSetting === "theme"
            onClicked: root.patch(root.nested("ink", "theme"))
          }
          Btn {
            label: "omarchy"
            active: root.inkSetting.toLowerCase() === "#9ece6a"
            onClicked: root.patch(root.nested("ink", "#9ece6a"))
          }
          Btn {
            label: "custom…"
            active: root.inkIsHex && root.inkSetting.toLowerCase() !== "#9ece6a"
            onClicked: root.pickerOpen = true
          }
          Rectangle {
            width: 26
            height: root.buttonHeight
            radius: 6
            color: root.inkColor
            border.width: 1
            border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
          }
        }

        Section { text: "Size"; objectName: "sec-size"; width: parent.width }
        Row {
          width: parent.width
          spacing: 8
          Slider {
            id: sizeSlider
            width: parent.width - 56
            height: 24
            from: Size.MIN
            to: Size.MAX
            stepSize: 1
            live: true
            value: root.liveSize
            onMoved: root.requestSize(value)
            onPressedChanged: {
              if (!pressed) {
                sizeTimer.stop()
                root.sizeRequested(Math.round(value))
              }
            }
            background: Rectangle {
              x: 0
              y: (sizeSlider.height - height) / 2
              width: sizeSlider.width
              height: 4
              radius: 2
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.15)
              Rectangle {
                width: sizeSlider.visualPosition * parent.width
                height: parent.height
                radius: 2
                color: root.accent
              }
            }
            handle: Rectangle {
              x: sizeSlider.visualPosition * (sizeSlider.width - width)
              y: (sizeSlider.height - height) / 2
              width: 14
              height: 14
              radius: 7
              color: root.accent
              border.width: 2
              border.color: root.background
            }
          }
          Text {
            width: 48
            anchors.verticalCenter: parent.verticalCenter
            horizontalAlignment: Text.AlignRight
            text: Math.round(sizeSlider.value) + " px"
            color: root.foreground
            font.pixelSize: 10
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "160\u2013320 px, continuously. The wheel moves in " + Size.STEP
                + " px steps (160 \u00b7 200 \u00b7 240 \u00b7 280 \u00b7 320); right-drag resizes freely and snaps on release."
        }

        Section { text: "Eyes"; objectName: "sec-eyes"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "follow the pointer"
            active: root.cfg("eyes_follow", true) === true
            onClicked: root.patch(root.nested("eyes_follow",
              !(root.cfg("eyes_follow", true) === true)))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The eyes turn toward the cursor, inside the kit\u2019s own gaze box. Off keeps them on the face\u2019s animation. A card (settings, chat, the first-run wizard), the menu, or sleep rests the gaze until it closes."
        }

      }

      // -------------------------------------------------------------- movement
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "movement"

        Section { text: "Where it sits"; objectName: "sec-where"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.accent
          font.pixelSize: 10
          text: root.movementSummary
        }
        Flow {
          width: parent.width
          spacing: 6
          Btn {
            label: "smart follow"
            active: root.placementMode === "smart_follow"
            onClicked: root.patch(root.nested("position_mode", "smart_follow"))
          }
          Btn {
            label: "window corners"
            active: root.placementMode === "window_corners"
            onClicked: root.patch(root.nested("position_mode", "window_corners"))
          }
          Btn {
            label: "window perimeter"
            active: root.placementMode === "window_perimeter"
            onClicked: root.patch(root.nested("position_mode", "window_perimeter"))
          }
          Btn {
            label: "screen corners"
            active: root.placementMode === "screen_corners"
            onClicked: root.patch(root.nested("position_mode", "screen_corners"))
          }
          Btn {
            label: "screen perimeter"
            active: root.placementMode === "screen_perimeter"
            onClicked: root.patch(root.nested("position_mode", "screen_perimeter"))
          }
          Btn {
            label: "whitespace"
            active: root.placementMode === "whitespace"
            onClicked: root.patch(root.nested("position_mode", "whitespace"))
          }
          Btn {
            label: "manual"
            active: root.placementMode === "free_placement"
            onClicked: root.patch(root.nested("position_mode", "free_placement"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.positionHelp
        }

        Section { text: "Follow window switches"; objectName: "sec-follow"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("follow_active", true) === true
            enabled: root.placementFollowsWindows(root.placementMode)
            onClicked: root.patch(root.nested("follow_active", true))
          }
          Btn {
            label: "off"
            active: root.cfg("follow_active", true) === false
            enabled: root.placementFollowsWindows(root.placementMode)
            onClicked: root.patch(root.nested("follow_active", false))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.followHelp
        }

        Section { text: "Roaming"; objectName: "sec-roaming"; width: parent.width }
        Row {
          spacing: 6
          visible: root.placementMode === "smart_follow"
          Rectangle {
            width: 104
            height: root.buttonHeight
            radius: 6
            color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
            border.width: 1
            border.color: root.accent
            Text {
              anchors.centerIn: parent
              text: "cursor-steered"
              color: root.accent
              font.pixelSize: 11
            }
          }
        }
        Flow {
          visible: root.placementMode !== "smart_follow"
          width: parent.width
          spacing: 6
          Btn {
            label: "off"
            active: String(root.cfg("motion_profile", "normal")) === "off"
            enabled: root.placementRoams(root.placementMode)
            onClicked: root.patch(root.nested("motion_profile", "off"))
          }
          Btn {
            label: "calm 60 s"
            active: String(root.cfg("motion_profile", "normal")) === "calm"
            enabled: root.placementRoams(root.placementMode)
            onClicked: root.patch(root.nested("motion_profile", "calm"))
          }
          Btn {
            label: "normal 20 s"
            active: String(root.cfg("motion_profile", "normal")) === "normal"
            enabled: root.placementRoams(root.placementMode)
            onClicked: root.patch(root.nested("motion_profile", "normal"))
          }
          Btn {
            label: "energetic 8 s"
            active: String(root.cfg("motion_profile", "normal")) === "energetic"
            enabled: root.placementRoams(root.placementMode)
            onClicked: root.patch(root.nested("motion_profile", "energetic"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          visible: root.placementRoams(root.placementMode)
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.moveHelp
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          visible: !root.placementRoams(root.placementMode)
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.pixelSize: 10
          text: root.placementMode === "smart_follow"
            ? "Cursor-steered: the pointer moves it inside the active window; there is no clock."
            : "Manual: only you move him; there is no second spot."
        }

        Section { text: "How it moves"; objectName: "sec-transit"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "instant"
            active: root.cfg("motion_on", true) === false
            onClicked: root.patch(root.nested("motion_on", false))
          }
          Btn {
            label: "animated"
            active: root.cfg("motion_on", true) === true
            onClicked: root.patch(root.nested("motion_on", true))
          }
        }
        Flow {
          width: parent.width
          spacing: 6
          Btn {
            label: "calm"
            enabled: root.cfg("motion_on", true) === true
            active: root.motionStyleInEffect === "calm"
            onClicked: root.patch(root.nested("motion_style", "calm"))
          }
          Btn {
            label: "bouncy"
            enabled: root.cfg("motion_on", true) === true
            active: root.motionStyleInEffect === "bouncy"
            onClicked: root.patch(root.nested("motion_style", "bouncy"))
          }
          Btn {
            label: "jelly"
            enabled: root.cfg("motion_on", true) === true && root.fullMotion
            active: root.motionStyleInEffect === "jelly"
            onClicked: root.patch(root.nested("motion_style", "jelly"))
          }
          Btn {
            label: "rolling"
            enabled: root.cfg("motion_on", true) === true && root.fullMotion
            active: root.motionStyleInEffect === "rolling"
            onClicked: root.patch(root.nested("motion_style", "rolling"))
          }
          Btn {
            label: "teleport"
            enabled: root.cfg("motion_on", true) === true && root.fullMotion
            active: root.motionStyleInEffect === "teleport"
            onClicked: root.patch(root.nested("motion_style", "teleport"))
          }
          Btn {
            label: "matrix"
            enabled: root.cfg("motion_on", true) === true && root.fullMotion
            active: root.motionStyleInEffect === "matrix-stylized"
            onClicked: root.patch(root.nested("motion_style", "matrix-stylized"))
          }
          Btn {
            label: "particles"
            enabled: root.cfg("motion_on", true) === true && root.fullMotion
            active: root.motionStyleInEffect === "matrix-particle"
            onClicked: root.patch(root.nested("motion_style", "matrix-particle"))
          }
          // The transit preview is an icon like the other play controls, so
          // the row stays a set of styles rather than styles plus a word.
          Item {
            width: root.buttonHeight
            height: root.buttonHeight
            PlayBtn {
              anchors.fill: parent
              enabled: root.cfg("motion_on", true) === true
              onClicked: root.demoMotion()
            }
            HoverHandler { id: demoHover }
            ToolTip.visible: demoHover.hovered
            ToolTip.delay: 350
            ToolTip.text: "Preview this transit"
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Transit only; it never changes where he goes."
                + (root.fullMotion ? " The chosen style is what he uses."
                   : " Omi is position-only: jelly, rolling, teleport, matrix and particles are disabled; switch to Ghostmi for the full set.")
                + (root.motionStyle === root.motionStyleInEffect ? ""
                   : " " + root.activeCharacter + " uses " + root.motionStyleName(root.motionStyleInEffect)
                     + " here; " + root.motionStyleName(root.motionStyle)
                     + " is kept for a character that can do it.")
        }
      }

      // ------------------------------------------------------------- behavior
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "behavior"

        Section { text: "Idle mood"; objectName: "sec-idle-mood"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "off"
            active: String(root.cfg("idle_activity", "balanced")) === "off"
            onClicked: root.patch(root.nested("idle_activity", "off"))
          }
          Btn {
            label: "calm"
            active: String(root.cfg("idle_activity", "balanced")) === "calm"
            onClicked: root.patch(root.nested("idle_activity", "calm"))
          }
          Btn {
            label: "balanced"
            active: String(root.cfg("idle_activity", "balanced")) === "balanced"
            onClicked: root.patch(root.nested("idle_activity", "balanced"))
          }
          Btn {
            label: "lively"
            active: String(root.cfg("idle_activity", "balanced")) === "lively"
            onClicked: root.patch(root.nested("idle_activity", "lively"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.activityHelp
        }

        Section { text: "Rest"; objectName: "sec-rest"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "off"
            active: Number(root.cfg("sleep_after", 0)) === 0
            onClicked: root.patch(root.nested("sleep_after", 0))
          }
          Btn {
            label: "5 min"
            active: Number(root.cfg("sleep_after", 0)) === 5
            onClicked: root.patch(root.nested("sleep_after", 5))
          }
          Btn {
            label: "15 min"
            active: Number(root.cfg("sleep_after", 0)) === 15
            onClicked: root.patch(root.nested("sleep_after", 15))
          }
          Btn {
            label: "30 min"
            active: Number(root.cfg("sleep_after", 0)) === 30
            onClicked: root.patch(root.nested("sleep_after", 30))
          }
          Btn {
            label: "60 min"
            active: Number(root.cfg("sleep_after", 0)) === 60
            onClicked: root.patch(root.nested("sleep_after", 60))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "After this long without a message or a listen, the character tucks into an empty corner, closes its ears and mouth, and stops roaming. A new message, a listen or Wake up wakes it. Off by default."
        }

        Section { text: "At startup"; objectName: "sec-startup"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "visible"
            active: root.cfg("start_hidden", false) === false
            onClicked: root.patch(root.nested("start_hidden", false))
          }
          Btn {
            label: "hidden"
            active: root.cfg("start_hidden", false) === true
            onClicked: root.patch(root.nested("start_hidden", true))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Visible: the character is on the desktop when the shell starts. Hidden: summon it from the bar widget or with omikomorebi-ctl toggle."
        }

        Section { text: "Daemon service"; objectName: "sec-service"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.serviceOn
            onClicked: root.setService(true)
          }
          Btn {
            label: "off"
            active: !root.serviceOn
            onClicked: root.setService(false)
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Installed on first load: the user unit is linked into systemd (never copied, so updates keep it current) and omikomorebi-ctl is linked into ~/.local/bin. Off disables and stops it now; this card keeps working, and on — or omikomorebi-wire on — starts it again."
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          visible: root.serviceNote !== ""
          color: "#f7768e"
          font.pixelSize: 10
          text: root.serviceNote
        }

      }

      // ---------------------------------------------------------------- voice
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "voice"

        Section { text: "Mutes"; objectName: "sec-mutes"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "mute listening"
            enabled: root.listeningOn
            active: root.cfg("muted.listen", false) === true
            onClicked: root.mute({listen: !(root.cfg("muted.listen", false) === true)})
          }
          Btn {
            label: "mute voice"
            enabled: root.voiceOn
            active: root.cfg("muted.voice", false) === true
            onClicked: root.mute({voice: !(root.cfg("muted.voice", false) === true)})
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The standing switches for the ears and the mouth. Sleeping and music hold the matching keys temporarily; those holds release on wake / when the music stops."
                + (root.listeningOn ? ""
                   : " Listening is off: mute listening has nothing to hold until Always listen or a wake word is on.")
                + (root.voiceOn ? ""
                   : " Voice is off: mute voice has nothing to hold until a voice provider is chosen.")
        }

        Section { text: "Hearing (voxtype)"; objectName: "sec-hearing"; width: parent.width }
        Row {
          spacing: 6
          Btn { label: "2 s"; active: Number(root.cfg("listen.seconds", 4)) === 2; onClicked: root.patch(root.nested("listen.seconds", 2)) }
          Btn { label: "4 s"; active: Number(root.cfg("listen.seconds", 4)) === 4; onClicked: root.patch(root.nested("listen.seconds", 4)) }
          Btn { label: "8 s"; active: Number(root.cfg("listen.seconds", 4)) === 8; onClicked: root.patch(root.nested("listen.seconds", 8)) }
          RecBtn {
            recording: root.listeningNow
            onClicked: root.listeningNow ? root.cancelRequested() : root.testListen()
          }

          // The voxtype app's own settings: a cog (Nerd Font), not a
          // microphone, so it never reads as a second capture button.
          Rectangle {
            id: voxtypeBtn
            width: root.buttonHeight + 4
            height: root.buttonHeight + 4
            radius: 6
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
            border.width: 1
            border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

            Text {
              anchors.centerIn: parent
              text: "󰒓"
              font.family: Style.font.family
              font.pixelSize: Style.bar.iconFont
              color: root.foreground
            }
            HoverHandler { id: voxtypeHover }
            ToolTip.visible: voxtypeHover.hovered
            ToolTip.delay: 350
            ToolTip.text: "Voxtype settings"
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: root.voxtypeConfig()
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The record button opens the microphone for the chosen seconds, transcribes what it hears with voxtype and sends it to Omi as a turn; the cog beside it opens the voxtype app."
        }
        Select {
          width: parent.width
          options: root.hearingLanguages()
          currentIndex: root.languageIndex(root.hearingLanguages(), String(root.cfg("listen.language", "")))
          openDown: true
          onActivated: function (index) {
            var opts = root.hearingLanguages()
            if (index < 0 || index >= opts.length) return
            root.patch(root.nested("listen.language", String(opts[index].id)))
          }
        }
        Text {
          // An English-only whisper model ignores the language entirely: the
          // picker would look like it works while voxtype keeps hearing the
          // wrong language. Say which model is in the way.
          width: parent.width
          visible: root.voxtype.english_only === true
                && String(root.cfg("listen.language", "")) !== ""
                && String(root.cfg("listen.language", "")) !== "en"
          wrapMode: Text.WordWrap
          color: root.accent
          font.pixelSize: 10
          text: "voxtype is using " + String(root.voxtype.model || "an English-only model")
                + ", which can only transcribe English. Install a multilingual "
                + "model (`voxtype info models`; `base` replaces `base.en`) and "
                + "this picker starts working."
        }

        Section { text: "Reply language"; objectName: "sec-reply-language"; width: parent.width }
        Select {
          width: parent.width
          options: root.replyLanguages()
          currentIndex: root.languageIndex(root.replyLanguages(), String(root.cfg("language", "")))
          openDown: false
          onActivated: function (index) {
            var opts = root.replyLanguages()
            if (index < 0 || index >= opts.length) return
            root.patch(root.nested("language", String(opts[index].id)))
          }
        }

        Section { text: "Hands-free listening"; objectName: "sec-listening"; width: parent.width }
        // Four modes, two per line: at this card's width the four labels do
        // not fit on one line, and half-width buttons stay comfortably tappable.
        Grid {
          id: listeningModes
          width: parent.width
          columns: 2
          spacing: 6
          Btn {
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "off"
            active: !root.wakeOn && !root.alwaysOn && !root.pttOn
            onClicked: root.setListening("off")
          }
          Btn {
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "wake word"
            active: root.wakeOn
            onClicked: root.setListening("wake")
          }
          Btn {
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "always listen"
            active: root.alwaysOn
            onClicked: root.setListening("always")
          }
          Btn {
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "push to talk"
            active: root.pttOn
            onClicked: root.setListening("ptt")
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: {
            if (root.wakeOn)
              return "The microphone is opened only to hear the phrase; a detected phrase runs the normal voxtype transcription. While the ear cannot run (no model, a worker restarting) Always listen covers for it."
            if (root.pttOn)
              return "Hold " + root.pttKeyLabel() + " to record with Omi's own ear, release to send the phrase to the agent. voxtype still transcribes, but its own dictation keys and config are untouched. The key is bound in Hyprland only while this mode is on."
            if (root.alwaysOn)
              return "The microphone stays open while the character is idle: local VAD costs ~0.4% of a core; each detected phrase runs the normal voxtype transcription. Off by default."
            return "Off: the microphone is closed while the character is idle. All three hands-free modes listen to the same microphone, so picking one replaces the other."
          }
        }
        Section {
          text: "Push-to-talk key"
          objectName: "sec-ptt-key"
          width: parent.width
          visible: root.pttOn
        }
        Row {
          width: parent.width
          visible: root.pttOn
          spacing: 6

          Field {
            id: keyField
            width: parent.width - captureBtn.width - parent.spacing
            readOnly: true
            // Bound, never assigned: the daemon may canonicalise what it binds
            // (or refuse a taken one), and the field must show that truth.
            text: root.pttKeyLabel()
            placeholderText: "F8"
            // The field is read-only: a click starts listening for the chord
            // instead of inviting the Hyprland syntax to be typed by hand.
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              enabled: !root.capturingKey
              onClicked: root.beginKeyCapture()
            }
            Keys.onPressed: function (event) {
              if (!root.capturingKey) return
              // Escape backs out without closing the settings panel: the key
              // handler accepts it before the shell sees it.
              if (event.key === Qt.Key_Escape) {
                root.endKeyCapture()
                event.accepted = true
                return
              }
              if (event.isAutoRepeat) {
                event.accepted = true
                return
              }
              var chord = root.keyCaptureChord(event)
              if (chord !== "") {
                root.capturingKey = false
                root.setPttKey(chord)
              }
              // Modifiers alone are part of the chord: swallow them all so a
              // stray SUPER press cannot reach a compositor binding.
              event.accepted = true
            }
          }
          Btn {
            id: captureBtn
            label: "record"
            onClicked: root.beginKeyCapture()
          }
        }
        Text {
          width: parent.width
          visible: root.pttOn
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Press “record”, then press the key or mouse button you want to hold (F8, ALT + F8, side button). F9 and Right Alt stay the system's dictation keys."
        }
        Text {
          width: parent.width
          visible: root.pttOn && root.ptt.enabled === true
                && root.ptt.bound === false
          wrapMode: Text.WordWrap
          color: root.accent
          font.pixelSize: 10
          text: "Another binding already owns " + String(root.ptt.key || root.pttKeyLabel())
                + ", so Omi left it alone. Pick a free key."
        }
        Column {
          width: parent.width
          spacing: root.rowGap
          visible: root.wakeOn

          Row {
            width: parent.width
            spacing: 6
            Select {
              width: parent.width - wakeTestBtn.width - 6
              enabled: root.wakeModelOptions().length > 0
              options: root.wakeModelOptions()
              currentIndex: root.wakeModelIndex(String(root.cfg("wakeword.model", "")))
              openDown: false
              onActivated: function (index) {
                var opts = root.wakeModelOptions()
                if (index < 0 || index >= opts.length) return
                root.patch(root.nested("wakeword.model", String(opts[index].id)))
              }
            }
            // An action, not a mode: play streams the ear's live scores to the
            // journal for 30 s (the summary appears under the sliders); the
            // same control shows a stop square while the window is open.
            PlayBtn {
              id: wakeTestBtn
              running: root.wakeTesting
              onClicked: root.wakeTesting
                ? root.wakeTestStopRequested()
                : root.wakeTestRequested()
            }
          }
          Row {
            width: parent.width
            spacing: 8
            WakeSlider {
              id: wakeThreshold
              width: parent.width - 56
              key: "wakeword.threshold"
              initial: 0.55
              decimals: 2
              from: 0.05
              to: 0.99
              stepSize: 0.05
            }
            Text {
              width: 48
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              text: Number(wakeThreshold.value).toFixed(2)
              color: root.foreground
              font.pixelSize: 10
            }
          }
          Row {
            width: parent.width
            spacing: 8
            WakeSlider {
              id: wakeSilence
              width: parent.width - 56
              key: "wakeword.vad.min_silence_ms"
              initial: 1800
              decimals: 0
              from: 400
              to: 5000
              stepSize: 100
            }
            Text {
              width: 48
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              text: Math.round(wakeSilence.value) + " ms"
              color: root.foreground
              font.pixelSize: 10
            }
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
            font.pixelSize: 10
            text: "Threshold is the score a phrase must reach; silence is how long a pause ends the command."
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
            font.pixelSize: 10
            text: {
              var info = root.wake || ({})
              if (info.detail)
                return "Unavailable: " + info.detail + " — run `omikomorebi-wire voice setup` in a terminal, then reopen this card."
              if (info.last_error)
                return "Last error: " + info.last_error
              if (info.armed)
                return "Armed: say the phrase. " + (info.wakes || 0) + " wake(s) so far. Play logs the live scores for 30 s."
              return "Starting the ear…"
            }
          }
          Text {
            width: parent.width
            visible: root.wakeTest
                     && root.wakeTest.samples !== undefined
            wrapMode: Text.WordWrap
            color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.75)
            font.pixelSize: 10
            text: {
              var t = root.wakeTest || ({})
              var base = (t.samples || 0) + " samples · median "
                         + Number(t.median || 0).toFixed(2)
                         + " · max " + Number(t.max || 0).toFixed(2)
                         + " · " + (t.wakes || 0) + " wake(s)"
              if (t.active)
                return "Listening… " + (t.seconds_left || 0) + " s left · " + base
              return "Test: " + base
            }
          }
        }

        Section { text: "Voice"; objectName: "sec-voice"; width: parent.width }
        Row {
          spacing: 6
          Btn { label: "off"; active: !root.voiceOn; onClicked: root.patch(root.nested("tts", "off")) }
          Btn { label: "piper"; active: root.cfg("tts", "off") === "piper"; onClicked: root.patch(root.nested("tts", "piper")) }
          Btn {
            label: "kokoro"
            active: root.engineIsKokoro
            onClicked: root.patch(root.nested("tts", "kokoro"))
          }
          // Playing a provider that is off (or absent) does nothing: grey it
          // with the picker instead of leaving a dead button. While the sample
          // plays, the control is a stop square that cancels it.
          PlayBtn {
            running: root.voicePlaying
            enabled: root.voiceOn
              && (root.engineIsKokoro ? root.kokoroReady : root.piperInstalled)
            onClicked: root.voicePlaying ? root.cancelRequested() : root.testVoice()
          }
        }
        Select {
          width: parent.width
          visible: !root.engineIsKokoro
          // Only meaningful with voice on and a piper to run: the list is what
          // this machine has (nothing is installed or downloaded here).
          enabled: root.voiceOn && root.piperInstalled
          options: root.voiceOptions()
          currentIndex: root.voiceIndex(String(root.cfg("piper.model", "")))
          openDown: false
          onActivated: function (index) {
            var opts = root.voiceOptions()
            if (index < 0 || index >= opts.length) return
            root.patch(root.nested("piper.model", String(opts[index].id)))
          }
        }
        Text {
          width: parent.width
          visible: !root.engineIsKokoro
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: !root.voiceOn
            ? "Turn Voice on (piper) to pick the voice model."
            : (root.piperInstalled
               ? "piper is local and CPU-only; the voice is an .onnx file in ~/.local/share/piper/voices. Play speaks a sample through it."
               : "piper is not installed: run `uv tool install piper-tts` (or install piper-tts from the AUR), then reopen this card. The button stays disabled until then.")
        }

        Section { text: "Kokoro"; objectName: "sec-kokoro"; width: parent.width; visible: root.engineIsKokoro }
        Select {
          width: parent.width
          visible: root.engineIsKokoro
          enabled: root.kokoroReady
          options: root.kokoroVoiceOptions()
          currentIndex: root.kokoroVoiceIndex(String(root.cfg("kokoro.voice", "af_heart")))
          openDown: false
          onActivated: function (index) {
            var opts = root.kokoroVoiceOptions()
            if (index < 0 || index >= opts.length) return
            // Picking a voice replaces a blend: the picker is the simple path.
            var patch = root.nested("kokoro.voice", String(opts[index].id))
            patch.kokoro.blend = ""
            root.patch(patch)
          }
        }
        Row {
          spacing: 6
          visible: root.engineIsKokoro
          Btn {
            label: "0.8"
            enabled: root.kokoroReady
            active: Number(root.cfg("kokoro.speed", 1.0)) < 0.95
            onClicked: root.patch(root.nested("kokoro.speed", 0.8))
          }
          Btn {
            label: "1.0"
            enabled: root.kokoroReady
            active: Math.abs(Number(root.cfg("kokoro.speed", 1.0)) - 1.0) < 0.05
            onClicked: root.patch(root.nested("kokoro.speed", 1.0))
          }
          Btn {
            label: "1.2"
            enabled: root.kokoroReady
            active: Number(root.cfg("kokoro.speed", 1.0)) > 1.05
            onClicked: root.patch(root.nested("kokoro.speed", 1.2))
          }
        }
        Text {
          width: parent.width
          visible: root.engineIsKokoro
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: !root.voiceOn
            ? "Turn Voice on (kokoro) to pick the voice."
            : (root.kokoroReady
               ? "Kokoro runs in its own CPU worker (24 kHz); 0.8 is slower, 1.2 faster. Play speaks a sample."
               : "Kokoro is not installed: run `omikomorebi-wire voice setup` in a terminal, then reopen this card."
                 + (root.kokoroNote ? " (" + root.kokoroNote + ")" : ""))
        }

        Section { text: "Agent replies"; objectName: "sec-agent-replies"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "speak replies"
            active: root.cfg("reply.speak", true) === true
            onClicked: root.patch(root.nested("reply.speak", true))
          }
          Btn {
            label: "bubble only"
            active: root.cfg("reply.speak", true) === false
            onClicked: root.patch(root.nested("reply.speak", false))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The agent's reply always shows in the bubble; this switch also speaks it when a voice provider is on and the voice is not muted."
        }

      }

      // ---------------------------------------------------------------- media
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "media"

        Section { text: "Music"; objectName: "sec-music"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "auto-mute voice"
            active: root.cfg("media.mute_voice", false) === true
            onClicked: root.patch(root.nested("media.mute_voice",
              !(root.cfg("media.mute_voice", false) === true)))
          }
          Btn {
            label: "auto-mute listening"
            active: root.cfg("media.mute_listen", false) === true
            onClicked: root.patch(root.nested("media.mute_listen",
              !(root.cfg("media.mute_listen", false) === true)))
          }
        }

        Section { text: "Fullscreen & video"; objectName: "sec-video"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "hide in fullscreen/video"
            active: root.cfg("media.hide_video", true) === true
            onClicked: root.patch(root.nested("media.hide_video",
              !(root.cfg("media.hide_video", true) === true)))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "A playing MPRIS player gives the character the party face; a video player or a real fullscreen window (not a maximized or tiled one) hides it until it ends."
        }
      }

      // ----------------------------------------------------------------- agent
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "agent"

        Section { text: "Chat agent"; objectName: "sec-chat-agent"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Omarchy's default: "
                + (root.defaultAgentName !== ""
                  ? root.defaultAgentName
                    + (root.defaultAgentInstalled ? "" : " (not installed)")
                  : "none chosen")
        }
        // The machine's default is a different agent from this chat's. The
        // chat keeps its own choice on purpose (changing it mid-conversation
        // would start a fresh session), so following is one explicit click.
        Row {
          spacing: 6
          visible: String(root.cfg("agent", "")) !== ""
                   && root.defaultAgentName !== ""
                   && String(root.cfg("agent", "")) !== String(root.defaultAgentRow
                     ? root.defaultAgentRow.id : "")
          Btn {
            label: "follow Omarchy's default"
            onClicked: root.patch(root.nested("agent", ""))
          }
          Text {
            anchors.verticalCenter: parent.verticalCenter
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
            font.pixelSize: 10
            text: "starts a fresh conversation with it"
          }
        }
        // No agent set yet (Omarchy has no default of its own): the pick
        // happens in Omarchy's menu, and Omi adopts the choice when the
        // next config fetch resolves it.
        Row {
          spacing: 6
          visible: String(root.cfg("agent", "")) === ""
          Btn {
            label: "no agent — pick one"
            onClicked: root.pickAgent()
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          visible: root.defaultAgentName !== "" && !root.defaultAgentInstalled
          text: "That name is set in Omarchy, but its binary is not on PATH yet: "
                + "the launcher installs it on first use (omarchy default agent "
                + String(root.defaultAgentRow ? root.defaultAgentRow.id : "")
                + "). Omi leaves the setting alone until it can actually run."
        }
        Flow {
          width: parent.width
          spacing: 6
          Repeater {
            model: root.agents
            delegate: Btn {
              required property var modelData
              label: String(modelData.name || modelData.id)
              active: String(root.cfg("agent", "")) === String(modelData.id)
              enabled: modelData.drivable === true && modelData.installed === true
              onClicked: root.patch(root.nested("agent", String(modelData.id)))
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The character chats in its own session: OpenCode gets a dedicated session in the workspace below, other agents answer headlessly there. Voice and dictation write into this same session, and new session clears both. Until you pick an agent, it takes Omarchy\u2019s default; after that it owns the choice, and following a changed default is one click. Greyed agents have no headless mode or are not installed: when the chosen one cannot be driven, the chat\u2019s terminal button hands your draft to Omarchy\u2019s default agent in a terminal."
        }

        Section { text: "Workspace"; objectName: "sec-workspace"; width: parent.width }
        Field {
          width: parent.width
          text: String(root.cfg("agent_dir", ""))
          placeholderText: "~/.local/share/omikomorebi/agent"
          onEditingFinished: root.patch(root.nested("agent_dir", text.trim()))
        }
        Row {
          spacing: 6
          Btn { label: "new session"; onClicked: root.chatReset() }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The folder is where the agent works (the Omarchy agents' own tabs see it too). New session starts a fresh conversation; the old one stays in the agent's history."
        }

        Section { text: "Controls"; objectName: "sec-controls"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "draw controls"
            active: root.cfg("chat.a2ui", false) === true
            onClicked: root.patch(root.nested("chat.a2ui", true))
          }
          Btn {
            label: "text only"
            active: root.cfg("chat.a2ui", false) === false
            onClicked: root.patch(root.nested("chat.a2ui", false))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Some answers can carry native controls under the text: pick one of a few options, a small form, a checklist. Drawn by the chat panel from the A2UI document the agent sends, never from code. Off, every answer is markdown."
        }

        Section { text: "Acting"; objectName: "sec-acting"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "ask before acting"
            active: root.cfg("agent_ask", false) === true
            onClicked: root.patch(root.nested("agent_ask",
              !(root.cfg("agent_ask", false) === true)))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "OpenCode only. On, commands, edits, web access, outside folders and subagents wait for Allow or Deny in the chat panel. Off, the agent inherits your own OpenCode permissions (its default is to act). The plugin writes the workspace's opencode.json; a file you already have there is left untouched."
        }

        Section { text: "Skills"; objectName: "sec-skills"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "auto"
            active: root.cfg("skills", "auto") !== "off"
            onClicked: root.patch(root.nested("skills", "auto"))
          }
          Btn {
            label: "off"
            active: root.cfg("skills", "auto") === "off"
            onClicked: root.patch(root.nested("skills", "off"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Auto links the plugin\u2019s own skill and any installed pack into ~/.agents/skills, where OpenCode and other agents look. Nothing is copied; a removed plugin\u2019s link heals on the next start. Off leaves that directory alone."
        }
        Repeater {
          model: root.skills
          delegate: Column {
            id: skillRow
            required property var modelData
            width: parent.width
            spacing: 2

            Row {
              spacing: 6
              Text {
                anchors.verticalCenter: parent.verticalCenter
                text: String(skillRow.modelData.label || skillRow.modelData.id)
                color: root.foreground
                font.pixelSize: 11
                font.bold: true
              }
              Text {
                anchors.verticalCenter: parent.verticalCenter
                text: root.skillState(skillRow.modelData)
                color: skillRow.modelData.linked
                  ? root.accent
                  : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
                font.pixelSize: 10
              }
              Btn {
                label: "link"
                visible: skillRow.modelData.managed === true
                         && skillRow.modelData.installed === true
                         && skillRow.modelData.linked !== true
                enabled: !root.skillsBusy
                onClicked: root.skillsLinkRequested(String(skillRow.modelData.id))
              }
              Btn {
                label: "unlink"
                visible: skillRow.modelData.managed === true
                         && skillRow.modelData.linked === true
                enabled: !root.skillsBusy
                onClicked: root.skillsUnlinkRequested(String(skillRow.modelData.id))
              }
              Btn {
                label: "install"
                visible: String(skillRow.modelData.id) === "mocchi"
                         && skillRow.modelData.installed !== true
                enabled: !root.skillsBusy
                onClicked: {
                  root.skillsBusy = true
                  root.skillsInstallRequested()
                }
              }
            }
            Text {
              width: parent.width
              wrapMode: Text.WordWrap
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
              font.pixelSize: 10
              text: String(skillRow.modelData.note || "")
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.pixelSize: 10
          visible: root.skillsBusy
          text: "working\u2026"
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.skillsFailed
            ? "#f7768e"
            : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.pixelSize: 10
          visible: root.skillsNotice !== "" && !root.skillsBusy
          text: root.skillsNotice
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Mocchi\u2019s triage skill is an optional pack: a \"my computer is doing X\" workflow from the Omarchy community. Install downloads the plugin without adding its bar icon (\u201cfiles only\u201d); omarchy plugin update keeps it current, and unlink removes only the skill link."
        }
      }

      // -------------------------------------------------------------- animations
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "animations"

        Section { text: "Animation library"; objectName: "sec-animation-library"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Pick an animation; the character plays it on the desktop, not in this window."
        }
        Select {
          width: parent.width
          options: root.animationOptions()
          currentIndex: root.animationIndex()
          openDown: true
          onActivated: function (index) {
            var opts = root.animationOptions()
            if (index < 0 || index >= opts.length) return
            root.previewMode = String(opts[index].id)
            root.playAnimation(root.previewMode, 3)
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.pixelSize: 10
          text: Animations.label(root.activeAvatar, root.previewMode)
        }
        PlayBtn {
          running: root.playbackActive
          onClicked: root.playbackActive
            ? root.stopPlayback()
            : root.playAnimation(root.previewMode, 3)
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "The play button runs the selected animation three times on the character, with a short gap between; while it plays, the same button stops it and returns the character to its current face. The character is one colour: the ink chosen in Look."
        }
      }

      // ------------------------------------------------------------------- about
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "about"

        Section { text: "Omikomorebi"; objectName: "sec-about"; width: parent.width }
        Text {
          width: parent.width
          color: root.foreground
          font.pixelSize: 13
          font.bold: true
          text: "Omikomorebi" + (root.version !== "" ? "  " + root.version : "")
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.pixelSize: 10
          text: "Omikomorebi by " + (root.author !== "" ? root.author : "…")
                + "  ·  MIT  ·  Ghostmi + Omi"
        }
        CreditLine {
          who: "Source"
          detail: "github.com/cbeaujoin/omikomorebi"
          url: "https://github.com/cbeaujoin/omikomorebi"
        }
        Section { text: "Character"; objectName: "sec-about-character"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.foreground
          font.pixelSize: 11
          text: root.activeCharacter + "  ·  "
                + String(((Kits.apps[root.activeAvatar] || {}).license) || "")
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Ghostmi is an original MIT character: its silhouette and the >_ "
                + "prompt face are inspired by the Ghostty mascot (Ghostty is MIT; "
                + "the mascot is a Ghostty trademark), and no Ghostty image, frame "
                + "or code is used. Omi is the Omarchy mascot by Taha Hossein Nejad; "
                + "the Omi design keeps its own license. Every face is drawn in the "
                + "shell's own QML, in the ink chosen in Look."
        }

        Section { text: "Credits"; objectName: "sec-about-credits"; width: parent.width }
        CreditLine {
          who: "Omarchy"
          detail: "the shell, voxtype and the agent registry this builds on"
          url: "https://omarchy.org"
        }
        CreditLine {
          who: "Ghostty"
          detail: "the mascot Ghostmi's silhouette and prompt face are inspired by; "
                  + "no asset, frame or code is copied"
          url: "https://ghostty.org"
        }
        CreditLine {
          who: "A2UI"
          detail: "the agent-UI protocol behind the chat's optional controls; "
                  + "the core is vendored under Apache-2.0"
          url: "https://a2ui.org"
        }
        CreditLine {
          who: "Pawmpt"
          detail: "qempexe's desktop pal; its feature set shaped the roadmap. "
                  + "No code is vendored"
          url: "https://github.com/qempexe/omarchy-pawmpt"
        }
        CreditLine {
          who: "Mocchi"
          detail: "Signal Directive's optional triage skill pack, installed "
                  + "from your checkout and never vendored"
          url: "https://github.com/signaldirective/mocchi"
        }
        CreditLine {
          who: "Dragosol"
          detail: "ideas and support"
          url: "https://github.com/dragosol"
        }
      }
          }
        }
      }
    }

    // ---------------------------------------------------------------- footer
    Text {
      id: footer
      anchors.bottom: parent.bottom
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.margins: 16
      height: 28
      wrapMode: Text.WordWrap
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
      font.pixelSize: 10
      text: "Hover the character to breathe. Click the mouth to toggle the chat; " +
            "click the hem to spin it. Right-click: menu. Right-drag / wheel: resize. " +
            "Middle-click: mute. Left-drag: move. Ctrl+left-drag: precise move."
    }
  }

  ColorPicker {
    anchors.fill: parent
    anchors.margins: 6
    visible: root.pickerOpen
    startColor: root.inkIsHex ? root.inkSetting : root.accent
    accent: root.accent
    foreground: root.foreground
    background: root.background
    onChosen: function (value) {
      root.pickerOpen = false
      var c = Qt.color(value)
      var hex = "#" + ((1 << 24) + (Math.round(c.r * 255) << 16)
        + (Math.round(c.g * 255) << 8) + Math.round(c.b * 255)).toString(16).slice(1)
      root.patch(root.nested("ink", hex))
    }
    onCancelled: root.pickerOpen = false
  }

  // While a chord is captured the card dims and every press belongs to the
  // capture — that is the only way a mouse button can be recorded, since a
  // button's press would otherwise land on whatever control is under it. The
  // dimming hides the "record" row, so it carries its own cancel link;
  // Escape does the same. The keyboard still goes to keyField, which keeps
  // the focus: a mouse press does not move focus in Qt Quick.
  Rectangle {
    id: keyCaptureVeil
    anchors.fill: parent
    z: 200
    visible: root.capturingKey
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.93)

    MouseArea {
      anchors.fill: parent
      acceptedButtons: Qt.AllButtons
      cursorShape: Qt.CrossCursor
      onPressed: function (mouse) {
        var chord = root.mouseCaptureChord(mouse.button, mouse.modifiers)
        if (chord === "") return
        root.capturingKey = false
        root.setPttKey(chord)
      }
    }

    Column {
      anchors.centerIn: parent
      width: parent.width - 80
      spacing: 6

      Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        color: root.foreground
        font.pixelSize: 12
        text: "Press the key or mouse button to hold"
      }
      Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5)
        font.pixelSize: 10
        text: "Hold a modifier too if the chord needs one. A click on a side button is the easiest mouse choice."
      }
    }

    Text {
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.bottom: parent.bottom
      anchors.bottomMargin: 48
      text: "cancel"
      color: root.accent
      font.pixelSize: 11
      MouseArea {
        anchors.fill: parent
        anchors.margins: -8
        cursorShape: Qt.PointingHandCursor
        onClicked: root.endKeyCapture()
      }
    }
  }
}
