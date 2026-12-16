pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import Quickshell.Io
import qs.Commons as Commons
import "../avatar"
import "../avatar/Animations.js" as Animations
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
  // {id, name, installed, drivable, asks, default, selected}.
  property var agents: []
  // The piper voices this machine has, described by the same reply:
  // {id: "<abs .onnx path>", text: "<stem>", current: bool}, current first.
  // The plugin installs nothing, so this is exactly what is on disk.
  property var voices: []
  // voxtype's whisper model, from the daemon: {model, english_only}.
  property var voxtype: ({})
  // The active engine's language key and choices: {engine, key, choices, open}.
  property var voxtypeLanguage: ({})
  // The push-to-talk key's live state: {enabled, key, bound}.
  property var ptt: ({})
  property bool piperInstalled: false
  property bool voxtypeInstalled: false
  // Kokoro is a worker + downloaded assets: the reply says whether the
  // provisioner has run, which voices it recorded, and what is missing.
  property var kokoroVoices: []
  property bool kokoroReady: false
  property string kokoroNote: ""
  // Pocket is another worker + downloaded assets: the same reply carries its
  // pinned, license-checked catalog and whatever the provisioner reported.
  property var pocketVoices: []
  property bool pocketReady: false
  property string pocketNote: ""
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
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"
  // Errors, recording and destructive actions: the theme's urgent colour,
  // not a fixed Tokyo Night red. The shell's font family and its [font]
  // base-size scale (1 at the default 12 px) reach the shared controls
  // through fontFamily/fontPx(); a design size n is drawn at fontPx(n).
  property color urgent: "#f7768e"
  property string fontFamily: ""
  property real fontScale: 1
  function fontPx(n) { return Math.max(1, Math.round(n * root.fontScale)) }
  // Shared pickers close themselves when this page scrolls, so a popup never
  // keeps the coordinates it had when the page was at a different offset.
  property alias pageScroll: contentScroll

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
  signal installVoxtype()
  signal installPiper()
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
  // Voice output is off, piper, kokoro or pocket; the model/voice row only
  // means something when an engine is on (and when that engine can run).
  readonly property bool voiceOn: root.cfg("tts", "off") !== "off"
  readonly property bool replySpeaks: root.cfg("reply.speak", true) === true
  readonly property bool engineIsKokoro: root.cfg("tts", "off") === "kokoro"
  readonly property bool engineIsPocket: root.cfg("tts", "off") === "pocket"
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
  // The desktop's release (`omarchy version`), replayed by the daemon.
  property string omarchyVersion: ""
  // The issue link pre-fills the two versions a report needs and nothing
  // else: the body is empty for the user to write in.
  readonly property string issueUrl:
    "https://github.com/cbeaujoin/omikomorebi/issues/new?body="
    + encodeURIComponent("\n\n---\nOmikomorebi " + (root.version || "?")
                          + "\nOmarchy " + (root.omarchyVersion || "?"))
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

  function findAnchor(item, anchor) {
    if (!item) return null
    if (item.objectName === anchor) return item
    var kids = item.children || []
    for (var i = 0; i < kids.length; i++) {
      var hit = root.findAnchor(kids[i], anchor)
      if (hit) return hit
    }
    return null
  }

  // Tab can move focus to a row that is below the section's scroll: bring
  // it into view, the way a search jump already does.
  function ensureVisible(item) {
    if (!item) return
    var p = item
    while (p && p !== contentScroll.contentItem) p = p.parent
    if (!p) return
    var most = Math.max(0, contentScroll.contentHeight - contentScroll.height)
    var y = item.mapToItem(contentColumn, 0, 0).y
    if (y < contentScroll.contentY)
      contentScroll.contentY = Math.max(0, y - 4)
    else if (y + item.height > contentScroll.contentY + contentScroll.height)
      contentScroll.contentY = Math.min(most, y + item.height - contentScroll.height + 4)
  }
  Connections {
    target: root.Window.window
    function onActiveFocusItemChanged() {
      root.ensureVisible(root.Window.window.activeFocusItem)
    }
  }

  function scrollToAnchor(anchor) {
    if (anchor === "") return
    for (var i = 0; i < contentColumn.children.length; i++) {
      var page = contentColumn.children[i]
      if (!page || !page.visible) continue
      // Shared rows own their own section labels now, so the anchor can be a
      // grandchild of the page.
      var item = root.findAnchor(page, anchor)
      if (!item) continue
      var most = Math.max(0, contentScroll.contentHeight - contentScroll.height)
      var y = item.mapToItem(contentColumn, 0, 0).y
      contentScroll.contentY = Math.max(0, Math.min(most, y - 4))
      return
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

  // The daemon sends the whole pinned catalog, not just the last setup's
  // subset: a language choice never filters voices. An embedding this machine
  // has not downloaded yet stays selectable but says so, as wake models do.
  function pocketVoiceOptions() {
    var list = root.pocketVoices || []
    var out = []
    for (var i = 0; i < list.length; i++) {
      var row = list[i] || ({})
      var label = String(row.text || row.id || "")
      if (row.available !== true) label += "  (not installed)"
      out.push({ id: String(row.id || ""), text: label })
    }
    return out
  }

  function pocketVoiceIndex(value) {
    var opts = root.pocketVoiceOptions()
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
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(18)
        font.bold: true
      }
      Field { dialect: root; 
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
            function activate() {
              root.section = navRow.modelData.id
              root.clearSearch()
            }
            // A row is a control, not a pointer target: Tab reaches it,
            // Return/Enter/Space picks it, and a screen reader reads it as
            // a choice with the current section checked.
            activeFocusOnTab: true
            Keys.onReturnPressed: activate()
            Keys.onEnterPressed: activate()
            Keys.onSpacePressed: activate()
            Accessible.role: Accessible.Button
            Accessible.name: String(navRow.modelData.title || "")
            Accessible.checkable: true
            Accessible.checked: navRow.active
            Accessible.onPressAction: activate()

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
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(14)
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
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(12)
              font.weight: navRow.active ? Font.DemiBold : Font.Normal
            }
            HoverHandler { id: navHover }
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: navRow.activate()
            }
            Rectangle {
              anchors.fill: parent
              radius: 8
              color: "transparent"
              border.width: 2
              border.color: root.accent
              visible: navRow.activeFocus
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

        SectionLabel { dialect: root; 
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
            function activate() { root.jumpTo(resultRow.modelData) }
            activeFocusOnTab: true
            Keys.onReturnPressed: activate()
            Keys.onEnterPressed: activate()
            Keys.onSpacePressed: activate()
            Accessible.role: Accessible.Button
            Accessible.name: String(resultRow.modelData.label || "")
            Accessible.description: root.sectionTitle(String(resultRow.modelData.section || ""))
            Accessible.onPressAction: activate()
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
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(11)
              elide: Text.ElideRight
            }
            Text {
              id: resultSection
              anchors.right: parent.right
              anchors.rightMargin: 10
              anchors.verticalCenter: parent.verticalCenter
              text: root.sectionTitle(String(resultRow.modelData.section || ""))
              color: root.dimInk
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(10)
            }
            HoverHandler { id: resultHover }
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: resultRow.activate()
            }
            Rectangle {
              anchors.fill: parent
              radius: 6
              color: "transparent"
              border.width: 2
              border.color: root.accent
              visible: resultRow.activeFocus
            }
          }
        }
      }

      // ----------------------------------------------------------------- look
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "look"

        SectionLabel { dialect: root;  text: "Character"; objectName: "sec-character"; width: parent.width }
        AvatarPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Ink"; objectName: "sec-ink"; width: parent.width }
        InkPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Size"; objectName: "sec-size"; width: parent.width }
        SizeControl { dialect: root }

        SectionLabel { dialect: root;  text: "Eyes"; objectName: "sec-eyes"; width: parent.width }
        EyesToggle { dialect: root }

      }

      // -------------------------------------------------------------- movement
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "movement"

        SectionLabel { dialect: root;  text: "Where it sits"; objectName: "sec-where"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.accent
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: root.movementSummary
        }
        PlacementPicker { dialect: root }

        SectionLabel { dialect: root;  text: "How it moves"; objectName: "sec-transit"; width: parent.width }
        MotionStylePicker { dialect: root }
      }

      // ------------------------------------------------------------- behavior
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "behavior"

        SectionLabel { dialect: root;  text: "Idle mood"; objectName: "sec-idle-mood"; width: parent.width }
        IdleMoodPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Rest"; objectName: "sec-rest"; width: parent.width }
        RestPicker { dialect: root }

        SectionLabel { dialect: root;  text: "At startup"; objectName: "sec-startup"; width: parent.width }
        StartupPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Daemon service"; objectName: "sec-service"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: root; 
            label: "on"
            active: root.serviceOn
            onClicked: root.setService(true)
          }
          ChoiceBtn { dialect: root; 
            label: "off"
            active: !root.serviceOn
            onClicked: root.setService(false)
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "Installed on first load: the user unit is linked into systemd (never copied, so updates keep it current) and omikomorebi-ctl and omikomorebi-wire are linked into ~/.local/bin. Off disables and stops it now; this card keeps working, and on — or omikomorebi-wire on — starts it again."
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          visible: root.serviceNote !== ""
          color: root.urgent
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: root.serviceNote
        }

      }

      // ---------------------------------------------------------------- voice
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "voice"

        SectionLabel { dialect: root;  text: "Mutes"; objectName: "sec-mutes"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: root; 
            label: "mute listening"
            enabled: root.listeningOn
            active: root.cfg("muted.listen", false) === true
            tip: root.listeningOn ? ""
              : "Listening is off: choose wake word, always listen or push-to-talk below first."
            onClicked: root.mute({listen: !(root.cfg("muted.listen", false) === true)})
          }
          ChoiceBtn { dialect: root; 
            label: "mute voice"
            enabled: root.voiceOn
            active: root.cfg("muted.voice", false) === true
            tip: root.voiceOn ? ""
              : "Voice is off: choose piper, Kokoro or Pocket below first."
            onClicked: root.mute({voice: !(root.cfg("muted.voice", false) === true)})
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "The standing switches for the ears and the mouth. Sleeping and music hold the matching keys temporarily; those holds release on wake / when the music stops."
                + (root.listeningOn ? ""
                   : " Listening is off: mute listening has nothing to hold until Always listen or a wake word is on.")
                + (root.voiceOn ? ""
                   : " Voice is off: mute voice has nothing to hold until a voice provider is chosen.")
        }

        SectionLabel { dialect: root;  text: "Hearing (voxtype)"; objectName: "sec-hearing"; width: parent.width }
        InstallPicker { dialect: root; target: "voxtype" }
        Row {
          spacing: 6
          ChoiceBtn { dialect: root;  label: "2 s"; active: Number(root.cfg("listen.seconds", 4)) === 2; onClicked: root.patch(root.nested("listen.seconds", 2)) }
          ChoiceBtn { dialect: root;  label: "4 s"; active: Number(root.cfg("listen.seconds", 4)) === 4; onClicked: root.patch(root.nested("listen.seconds", 4)) }
          ChoiceBtn { dialect: root;  label: "8 s"; active: Number(root.cfg("listen.seconds", 4)) === 8; onClicked: root.patch(root.nested("listen.seconds", 8)) }
          RecBtn { dialect: root; 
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
              font.family: Commons.Style.font.family
              font.pixelSize: Commons.Style.bar.iconFont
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
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "The record button opens the microphone for the chosen seconds, transcribes what it hears with voxtype and sends it to Omi as a turn; the cog beside it opens the voxtype app."
        }
        LanguagePicker { dialect: root; mode: "hearing"; openDown: true }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "The choice is written into voxtype's active engine ("
                + String(root.voxtypeLanguage.engine || "whisper")
                + ") for our capture only; voxtype's own settings stay untouched."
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
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "voxtype is using " + String(root.voxtype.model || "an English-only model")
                + ", which can only transcribe English. Install a multilingual "
                + "model (`voxtype info models`; `base` replaces `base.en`) and "
                + "this picker starts working."
        }

        SectionLabel { dialect: root;  text: "Hands-free listening"; objectName: "sec-listening"; width: parent.width }
        // Four modes, two per line: at this card's width the four labels do
        // not fit on one line, and half-width buttons stay comfortably tappable.
        HandsFreePicker { dialect: root }
        SectionLabel { dialect: root; 
          text: "Push-to-talk key"
          objectName: "sec-ptt-key"
          width: parent.width
          visible: root.pttOn
        }

        SectionLabel { dialect: root;  text: "Agent replies"; objectName: "sec-agent-replies"; width: parent.width }
        ReplyPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Voice"; objectName: "sec-voice"; width: parent.width }
        VoicePicker { dialect: root }
        SectionLabel { dialect: root;  text: "Kokoro"; objectName: "sec-kokoro"; width: parent.width; visible: root.engineIsKokoro }
        SectionLabel { dialect: root;  text: "Pocket"; objectName: "sec-pocket"; width: parent.width; visible: root.engineIsPocket }

      }

      // ---------------------------------------------------------------- media
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "media"

        SectionLabel { dialect: root;  text: "Music"; objectName: "sec-music"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: root; 
            label: "auto-mute voice"
            active: root.cfg("media.mute_voice", false) === true
            onClicked: root.patch(root.nested("media.mute_voice",
              !(root.cfg("media.mute_voice", false) === true)))
          }
          ChoiceBtn { dialect: root; 
            label: "auto-mute listening"
            active: root.cfg("media.mute_listen", false) === true
            onClicked: root.patch(root.nested("media.mute_listen",
              !(root.cfg("media.mute_listen", false) === true)))
          }
        }

        SectionLabel { dialect: root;  text: "Fullscreen & video"; objectName: "sec-video"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: root; 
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
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "A playing MPRIS player gives the character the party face; a video (not a song in mpv or vlc) or a real fullscreen window (not a maximized or tiled one) hides it until it ends."
        }
      }

      // ----------------------------------------------------------------- agent
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "agent"

        SectionLabel { dialect: root;  text: "Chat agent"; objectName: "sec-chat-agent"; width: parent.width }
        AgentPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Reply language"; objectName: "sec-reply-language"; width: parent.width }
        LanguagePicker { dialect: root; mode: "reply" }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "This shapes the agent's answer before it reaches the bubble or any voice. It does not switch TTS engines; a voice provider may still pronounce it with its own language."
        }

        SectionLabel { dialect: root;  text: "Workspace"; objectName: "sec-workspace"; width: parent.width }
        Field { dialect: root; 
          width: parent.width
          text: String(root.cfg("agent_dir", ""))
          placeholderText: "~/.local/share/omikomorebi/agent"
          onEditingFinished: root.patch(root.nested("agent_dir", text.trim()))
        }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: root;  label: "new session"; onClicked: root.chatReset() }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "The folder is where the agent works (the Omarchy agents' own tabs see it too). New session starts a fresh conversation; the old one stays in the agent's history."
        }

        SectionLabel { dialect: root;  text: "Acting"; objectName: "sec-acting"; width: parent.width }
        AgentAskPicker { dialect: root }

        SectionLabel { dialect: root;  text: "Skills"; objectName: "sec-skills"; width: parent.width }
        SkillsPicker { dialect: root }
      }

      // -------------------------------------------------------------- animations
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "animations"

        SectionLabel { dialect: root;  text: "Animation library"; objectName: "sec-animation-library"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "Pick an animation; the character plays it on the desktop, not in this window."
        }
        Picker { dialect: root; 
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
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: Animations.label(root.activeAvatar, root.previewMode)
        }
        PlayBtn { dialect: root; 
          running: root.playbackActive
          onClicked: root.playbackActive
            ? root.stopPlayback()
            : root.playAnimation(root.previewMode, 3)
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "The play button runs the selected animation three times on the character, with a short gap between; while it plays, the same button stops it and returns the character to its current face. The character is one colour: the ink chosen in Look."
        }
      }

      // ------------------------------------------------------------------- about
      Column {
        width: parent.width
        spacing: root.rowGap
        visible: root.query === "" && root.section === "about"

        SectionLabel { dialect: root;  text: "Omikomorebi"; objectName: "sec-about"; width: parent.width }
        Text {
          width: parent.width
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(13)
          font.bold: true
          text: "Omikomorebi" + (root.version !== "" ? "  " + root.version : "")
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "Omikomorebi by " + (root.author !== "" ? root.author : "…")
                + "  ·  MIT  ·  Ghostmi + Omi"
        }
        Text {
          width: parent.width
          visible: root.omarchyVersion !== ""
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "Omarchy " + root.omarchyVersion
        }
        CreditLine { dialect: root; 
          who: "Source"
          detail: "github.com/cbeaujoin/omikomorebi"
          url: "https://github.com/cbeaujoin/omikomorebi"
        }
        CreditLine { dialect: root; 
          who: "Open an issue"
          detail: "a bug, a request, or a question"
          url: root.issueUrl
        }
        SectionLabel { dialect: root;  text: "Character"; objectName: "sec-about-character"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(11)
          text: root.activeCharacter + "  ·  "
                + String(((Kits.apps[root.activeAvatar] || {}).license) || "")
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
          text: "Ghostmi is an original MIT character: its silhouette and the >_ "
                + "prompt face are inspired by the Ghostty mascot (Ghostty is MIT; "
                + "the mascot is a Ghostty trademark), and no Ghostty image, frame "
                + "or code is used. Omi is the Omarchy mascot by Taha Hossein Nejad; "
                + "the Omi design keeps its own license. Every face is drawn in the "
                + "shell's own QML, in the ink chosen in Look."
        }

        SectionLabel { dialect: root;  text: "Credits"; objectName: "sec-about-credits"; width: parent.width }
        CreditLine { dialect: root; 
          who: "Omarchy"
          detail: "the shell, voxtype and the agent registry this builds on"
          url: "https://omarchy.org"
        }
        CreditLine { dialect: root; 
          who: "voxtype"
          detail: "the local STT CLI Omi calls; MIT, never vendored"
          url: "https://voxtype.io"
        }
        CreditLine { dialect: root;
          who: "Pocket TTS"
          detail: "Kyutai's optional CPU engine; MIT code, CC BY 4.0 model and "
                  + "27 pinned voices (three non-commercial). Never vendored"
          url: "https://github.com/kyutai-labs/pocket-tts"
        }
        CreditLine { dialect: root; 
          who: "Ghostty"
          detail: "the mascot Ghostmi's silhouette and prompt face are inspired by; "
                  + "no asset, frame or code is copied"
          url: "https://ghostty.org"
        }
        CreditLine { dialect: root; 
          who: "Pawmpt"
          detail: "qempexe's desktop pal; its feature set shaped the roadmap. "
                  + "No code is vendored"
          url: "https://github.com/qempexe/omarchy-pawmpt"
        }
        CreditLine { dialect: root;
          who: "agent-voice"
          detail: "duaneoca's voice extension; mic consent and wake-word work "
                  + "informed this voice path. No code is vendored"
          url: "https://github.com/duaneoca/agent-voice"
        }
        CreditLine { dialect: root; 
          who: "Mocchi"
          detail: "Signal Directive's optional triage skill pack, installed "
                  + "from your checkout and never vendored"
          url: "https://github.com/signaldirective/mocchi"
        }
        CreditLine { dialect: root; 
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
      // As tall as its wrapped lines: a fixed two-line box cut the third
      // line off at the card edge when the text wraps narrower (fractional
      // scale, a wider font).
      height: implicitHeight
      wrapMode: Text.WordWrap
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
      font.family: root.fontFamily
      font.pixelSize: root.fontPx(10)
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
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "Press the key or mouse button to hold"
      }
      Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5)
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(10)
        text: "Hold a modifier too if the chord needs one. A click on a side button is the easiest mouse choice."
      }
    }

    Text {
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.bottom: parent.bottom
      anchors.bottomMargin: 48
      text: "cancel"
      color: root.accent
      font.family: root.fontFamily
      font.pixelSize: root.fontPx(11)
      MouseArea {
        anchors.fill: parent
        anchors.margins: -8
        cursorShape: Qt.PointingHandCursor
        onClicked: root.endKeyCapture()
      }
    }
  }
}
