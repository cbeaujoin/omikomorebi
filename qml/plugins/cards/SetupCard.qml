pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import "../avatar/Animations.js" as Animations
import "../../../vendor/avatars/kits.js" as Kits

// First-run wizard. It is a pure view: it reads the daemon's config reply and
// emits patches, never writing a file or opening a socket itself. Every row is
// a component shared with SettingsCard, so a change to a control lands in both
// places at once.
Item {
  id: root

  property var config: ({})
  // Live values from the daemon; the config copy can lag a ctl set.
  property string avatar: ""
  property var agents: []
  property var voices: []
  property var voxtype: ({})
  property var voxtypeLanguage: ({})
  property var ptt: ({})
  property bool piperInstalled: false
  property bool voxtypeInstalled: false
  property var kokoroVoices: []
  property bool kokoroReady: false
  property string kokoroNote: ""
  property var pocketVoices: []
  property bool pocketReady: false
  property string pocketNote: ""
  property var wake: ({})
  property var wakeModels: []
  property var wakeTest: ({})
  property string daemonState: ""
  property var skills: []
  property string skillsNotice: ""
  property bool skillsFailed: false
  property bool skillsBusy: false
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

  property int step: 0
  readonly property int lastStep: 4
  property alias pageScroll: contentScroll
  readonly property var pageItem: pageLoader.item

  signal patch(var value)
  signal sizeRequested(int px)
  signal testVoice()
  signal wakeTestRequested()
  signal wakeTestStopRequested()
  signal testListen()
  signal cancelRequested()
  signal demoMotion()
  signal pickAgent()
  signal skillsRequested()
  signal skillsLinkRequested(string id)
  signal skillsUnlinkRequested(string id)
  signal skillsInstallRequested()
  signal installVoxtype()
  signal installPiper()
  signal finish()
  signal skip()

  readonly property int buttonHeight: 26
  readonly property int rowGap: 8
  readonly property color muted: Qt.rgba(root.foreground.r, root.foreground.g,
                                         root.foreground.b, 0.45)

  function cfg(path, fallback) {
    var node = root.config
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

  // Every shared row sees the same dialect: read through cfg(), write through
  // patch(), and style through these three colours.
  readonly property bool voiceOn: root.cfg("tts", "off") !== "off"
  readonly property bool replySpeaks: root.cfg("reply.speak", true) === true
  readonly property bool engineIsKokoro: root.cfg("tts", "off") === "kokoro"
  readonly property bool engineIsPocket: root.cfg("tts", "off") === "pocket"
  readonly property bool voicePlaying: root.daemonState === "speaking"
  readonly property bool listeningNow: root.daemonState === "listening"
  readonly property bool wakeTesting: !!root.wakeTest && root.wakeTest.active === true
  readonly property bool wakeOn: root.cfg("wakeword.enabled", false) === true
  readonly property bool pttOn: root.cfg("listen.ptt", false) === true && !root.wakeOn
  readonly property bool alwaysOn: root.cfg("listen.always", false) === true
                                   && !root.wakeOn && !root.pttOn
  property bool capturingKey: false
  property bool pickerOpen: false

  readonly property string inkSetting: String(root.cfg("ink", "theme"))
  readonly property bool inkIsHex: /^#[0-9a-fA-F]{6}$/.test(root.inkSetting)
  readonly property color inkColor: root.inkIsHex ? root.inkSetting : root.accent

  readonly property string activeAvatar: {
    var id = String(root.avatar || root.cfg("avatar", Kits.defaultAvatar))
    return (Kits.kits[id] && Kits.apps[id]) ? id : Kits.defaultAvatar
  }
  readonly property var avatarList: Kits.avatars || []
  readonly property string activeCharacter: {
    var meta = Kits.apps[root.activeAvatar] || {}
    return String(meta.name || root.activeAvatar)
  }
  readonly property bool fullMotion: {
    var meta = Kits.apps[root.activeAvatar] || {}
    var caps = meta.capabilities || {}
    return String(caps.motion_styles || "full") === "full"
  }
  readonly property string motionStyle: String(root.cfg("motion_style", "calm"))
  function motionStyleName(id) {
    if (id === "matrix-stylized") return "matrix"
    if (id === "matrix-particle") return "particles"
    return String(id)
  }
  // An unsupported style is kept in the config for another pack, never shown
  // as if this character could perform it.
  readonly property string motionStyleInEffect: {
    if (root.fullMotion) return root.motionStyle
    if (root.motionStyle === "jelly" || root.motionStyle === "matrix-stylized"
        || root.motionStyle === "matrix-particle") return "bouncy"
    if (root.motionStyle === "rolling" || root.motionStyle === "teleport") return "calm"
    return root.motionStyle
  }

  readonly property string placementMode: String(root.cfg("position_mode", "smart_follow"))
  function placementFollowsWindows(mode) {
    return ["smart_follow", "window_corners", "window_perimeter", "whitespace"]
      .indexOf(String(mode)) >= 0
  }
  function placementRoams(mode) {
    const id = String(mode)
    if (["free_placement", "smart_follow"].indexOf(id) >= 0) return false
    // Window corners and perimeter roam the current window even while they
    // follow window switches.
    return true
  }
  readonly property string positionHelp: {
    const mode = root.placementMode
    if (mode === "window_corners")
      return "The active window's four corners, clockwise (TL → TR → BR → BL). At each corner there are two outside choices (side-aligned or edge-aligned); a spot outside the active window always wins, then the one with less overlap and more free gap. A window switch follows to TL, then roaming steps through the four corners of the current active window — even while Follow window switches is on."
    if (mode === "window_perimeter")
      return "The active window's frame: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Each stop is used outside the window when it fits on the screen, clamped inside at the screen edge otherwise. A window switch follows to TL, then roaming walks the frame of the current active window — even while Follow window switches is on."
    if (mode === "screen_corners")
      return "The screen's four corners, clockwise (TL → TR → BR → BL). It is screen-based, so window switches never move it; a monitor change or first placement lands on TL."
    if (mode === "screen_perimeter")
      return "The screen's eight rim stops, clockwise: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Screen-based: window switches never move it."
    if (mode === "whitespace")
      return "The empty space between windows. Follows re-park when the gaps change; roaming moves between gaps. When no gap fits, it behaves as screen corners."
    if (mode === "free_placement")
      return "Manual: only you move him."
    return "The active window's outer frame, split into a 3×3 grid. The pointer's cell asks for a frame position, and he never covers the active window; a corner picks the side with less overlap and more free gap. The centre cell is a dead zone. Follows window switches; no autonomous roaming — the pointer is the clock."
  }
  readonly property string followHelp: {
    if (!root.placementFollowsWindows(root.placementMode))
      return "Not used: this placement is screen-based."
    if (root.cfg("follow_active", true) !== true)
      return root.placementMode === "smart_follow"
        ? "Stay put on a window switch; the pointer still steers inside the active window."
        : "Stay put when the active window changes; roaming still applies."
    return root.placementMode === "smart_follow"
      ? "Re-anchor when the active window changes. Inside the active window the pointer steers the frame."
      : "Re-anchor when the active window changes. The pointer crossing windows never moves him."
  }
  readonly property string moveHelp: {
    const profile = String(root.cfg("motion_profile", "normal"))
    if (profile === "off") return "Off: no autonomous moves. Window follows and the cursor-steered smart follow still work."
    if (profile === "calm") return "Calm: at most one autonomous move a minute, between this placement's spots."
    if (profile === "energetic") return "Energetic: at most one autonomous move every 8 seconds, between this placement's spots."
    return "Normal: at most one autonomous move every 20 seconds, between this placement's spots."
  }
  readonly property string activityHelp: {
    const level = String(root.cfg("idle_activity", "balanced"))
    if (level === "off") return "Off: no idle moods at all; he keeps his state face. Agent reactions still show."
    if (level === "calm") return "Calm: only the calm moods (4 in the rotation)."
    if (level === "lively") return "Lively: every rotatable mood (23 in the rotation), including the loud reactions."
    return "Balanced: calm and balanced moods (13 in the rotation)."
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
    if (root.placementFollowsWindows(mode))
      follow = root.cfg("follow_active", true) === true
        ? " · follows windows" : " · stays on window switches"
    const transit = root.cfg("motion_on", true) === false
      ? "instant transit" : root.motionStyleName(root.motionStyleInEffect) + " transit"
    if (mode === "smart_follow") return where + follow + " · " + transit
    return where + follow + " · " + roam + " · " + transit
  }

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
  readonly property string selectedAgentName: {
    var selected = String(root.cfg("agent", ""))
    if (selected === "") return ""
    var list = root.agents || []
    for (var i = 0; i < list.length; i++)
      if (list[i] && String(list[i].id) === selected)
        return String(list[i].name || list[i].id)
    return selected
  }

  function skillState(row) {
    if (!row) return ""
    if (row.linked) return "linked"
    if (row.installed) return "not linked"
    return String(row.id) === "mocchi" ? "not installed" : "missing"
  }

  readonly property string voiceSummary:
    root.cfg("tts", "off") === "off" ? "bubble only"
    : root.engineIsKokoro ? String(root.cfg("tts", "off")) + " / "
                            + String(root.cfg("kokoro.voice", "af_heart"))
    : root.engineIsPocket ? String(root.cfg("tts", "off")) + " / "
                            + String(root.cfg("pocket.voice", "marius"))
    : String(root.cfg("tts", "off")) + " / " + String(root.cfg("piper.model", "")).split("/").pop()
  readonly property string listeningSummary:
    root.wakeOn ? "wake word" : root.pttOn ? "push to talk"
    : root.alwaysOn ? "always listen" : "off"
  readonly property string replyLanguage: String(root.cfg("language", ""))
  readonly property string summary:
    "Character: " + root.activeCharacter
    + "  ·  Language: " + (root.replyLanguage !== "" ? root.replyLanguage : "auto")
    + "  ·  Voice: " + root.voiceSummary
    + "  ·  Listening: " + root.listeningSummary
    + "  ·  Placement: " + root.movementSummary

  function pttKey() {
    var key = String(root.cfg("listen.ptt_key", "F8")).trim()
    return key === "" ? "F8" : key
  }
  function pttKeyLabel() {
    var pieces = root.pttKey().split(/\s*\+\s*/)
    var last = pieces[pieces.length - 1]
    var names = {
      "mouse:272": "left click", "mouse:273": "right click",
      "mouse:274": "middle click", "mouse:275": "side button",
      "mouse:276": "extra button", "mouse:277": "forward button",
      "mouse:278": "back button"
    }
    var name = names[last.toLowerCase()]
    if (name) pieces[pieces.length - 1] = name
    else if (last.toLowerCase().indexOf("mouse:") === 0)
      pieces[pieces.length - 1] = "mouse button " + last.slice(6)
    return pieces.join(" + ")
  }
  function setPttKey(chord) {
    if (chord !== String(root.cfg("listen.ptt_key", "F8")))
      root.patch(root.nested("listen.ptt_key", chord))
  }
  function cancelKeyCapture() {
    if (root.capturingKey) root.capturingKey = false
  }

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
  // Same full-catalog, marked-subset contract as Settings: the wizard must
  // offer every pinned voice whatever the chosen reply/hearing language.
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

  // One microphone: the three hands-free modes replace each other in a single
  // patch, so the daemon never sees a transient two-mode config.
  function setListening(mode) {
    if (mode === "wake") {
      var choices = root.wakeModelOptions()
      if (!choices.length) return
      var model = String(root.cfg("wakeword.model", ""))
      var keep = false
      for (var i = 0; i < choices.length; i++)
        if (String(choices[i].id) === model) keep = true
      var patch = root.nested("wakeword.enabled", true)
      if (!keep) patch.wakeword.model = String(choices[0].id)
      patch.listen = { "always": false, "ptt": false }
      root.patch(patch)
      return
    }
    root.patch({
      "listen": { "always": mode === "always", "ptt": mode === "ptt" },
      "wakeword": { "enabled": false }
    })
  }

  onStepChanged: {
    root.cancelKeyCapture()
    root.pickerOpen = false
    root.pageScroll.contentY = 0
  }
  onSkillsChanged: root.skillsBusy = false
  onPttOnChanged: if (!root.pttOn) root.cancelKeyCapture()

  // ---------------------------------------------------------------- shell
  Rectangle {
    anchors.fill: parent
    radius: 12
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.96)
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.2)

    MouseArea { anchors.fill: parent; onClicked: {} }

    Item {
      id: header
      anchors.top: parent.top
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.margins: 16
      height: 28
      Text {
        anchors.verticalCenter: parent.verticalCenter
        text: "Set up " + root.activeCharacter
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(18)
        font.bold: true
      }
      Text {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: (root.step + 1) + " / " + (root.lastStep + 1)
        color: root.muted
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(11)
      }
    }

    Item {
      id: pages
      anchors.top: header.bottom
      anchors.topMargin: 10
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.leftMargin: 16
      anchors.rightMargin: 16
      anchors.bottom: footer.top
      anchors.bottomMargin: 8

      Flickable {
        id: contentScroll
        anchors.fill: parent
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: root.pageItem
                       ? Math.max(pages.height, root.pageItem.implicitHeight + 8)
                       : pages.height
        // A page taller than the card scrolls, and nothing said so: the next
        // row just peeked out under the footer. A thin bar stays visible
        // while there is more to see (the chat transcript's style).
        ScrollBar.vertical: ScrollBar {
          id: pageBar
          width: 6
          anchors.right: parent.right
          policy: contentScroll.contentHeight > contentScroll.height + 1
                  ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
          contentItem: Rectangle {
            implicitWidth: 4
            radius: 2
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b,
                           pageBar.pressed ? 0.6 : 0.34)
          }
          background: Item {}
        }

        Loader {
          id: pageLoader
          width: parent.width
          sourceComponent: root.step === 0 ? lookPage
                         : root.step === 1 ? movementPage
                         : root.step === 2 ? behaviorPage
                         : root.step === 3 ? voicePage
                         : agentPage
        }
      }
      // ...and the cut-off row fades into the card instead of ending on a
      // hard edge, until the page is scrolled to its end.
      Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 18
        visible: !contentScroll.atYEnd
        gradient: Gradient {
          GradientStop { position: 0.0; color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0) }
          GradientStop { position: 1.0; color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.96) }
        }
      }
    }

    Item {
      id: footer
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.bottom: parent.bottom
      anchors.margins: 16
      height: root.buttonHeight

      Row {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        ChoiceBtn {
          dialect: root
          label: "skip setup"
          onClicked: root.skip()
        }
      }
      Row {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        ChoiceBtn {
          dialect: root
          label: "back"
          enabled: root.step > 0
          tip: root.step > 0 ? "" : "This is the first step of setup."
          onClicked: root.step -= 1
        }
        ChoiceBtn {
          dialect: root
          label: root.step === root.lastStep ? "finish" : "next"
          onClicked: {
            if (root.step === root.lastStep) root.finish()
            else root.step += 1
          }
        }
      }
    }
  }

  // ---------------------------------------------------------------- pages
  // Each page is a Component so the Flickable only lays out the active one;
  // every control below is also used by SettingsCard.
  Component {
    id: lookPage
    Column {
      width: parent.width
      spacing: root.rowGap

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "Pick the face and the feel you want on your desktop. Every change shows up on me right away."
      }
      SectionLabel { dialect: root; text: "Character"; width: parent.width }
      AvatarPicker { dialect: root }
      SectionLabel { dialect: root; text: "Ink"; width: parent.width }
      InkPicker { dialect: root }
      SectionLabel { dialect: root; text: "Size"; width: parent.width }
      SizeControl { dialect: root }
      SectionLabel { dialect: root; text: "Eyes"; width: parent.width }
      EyesToggle { dialect: root }
      SectionLabel { dialect: root; text: "Motion style"; width: parent.width }
      MotionStylePicker { dialect: root }
    }
  }

  Component {
    id: movementPage
    Column {
      width: parent.width
      spacing: root.rowGap

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "Where should I sit, and how should I get there?"
      }
      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.accent
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(10)
        text: root.movementSummary
      }
      SectionLabel { dialect: root; text: "Where it sits"; width: parent.width }
      PlacementPicker { dialect: root }
    }
  }

  Component {
    id: behaviorPage
    Column {
      width: parent.width
      spacing: root.rowGap

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "These are my quiet habits. None of them stops you from talking to me."
      }
      SectionLabel { dialect: root; text: "Idle mood"; width: parent.width }
      IdleMoodPicker { dialect: root }
      SectionLabel { dialect: root; text: "Rest"; width: parent.width }
      RestPicker { dialect: root }
      SectionLabel { dialect: root; text: "At startup"; width: parent.width }
      StartupPicker { dialect: root }
    }
  }

  Component {
    id: voicePage
    Column {
      width: parent.width
      spacing: root.rowGap

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "Choose how I hear you and speak back. You can change every one of these later."
      }
      SectionLabel { dialect: root; text: "Hearing language"; width: parent.width }
      LanguagePicker { dialect: root; mode: "hearing" }
      InstallPicker { dialect: root; target: "voxtype" }
      SectionLabel { dialect: root; text: "Agent replies"; width: parent.width }
      ReplyPicker { dialect: root }
      SectionLabel { dialect: root; text: "Voice"; width: parent.width }
      VoicePicker { dialect: root }
      SectionLabel { dialect: root; text: "Hands-free listening"; width: parent.width }
      HandsFreePicker { dialect: root }
    }
  }

  Component {
    id: agentPage
    Column {
      width: parent.width
      spacing: root.rowGap

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(12)
        text: "Last thing: who should I think with, which language should I answer in, and what may they do?"
      }
      SectionLabel { dialect: root; text: "Chat agent"; width: parent.width }
      AgentPicker { dialect: root }
      SectionLabel { dialect: root; text: "Reply language"; width: parent.width }
      LanguagePicker { dialect: root; mode: "reply" }
      SectionLabel { dialect: root; text: "Ask before acting"; width: parent.width }
      AgentAskPicker { dialect: root }
      SectionLabel { dialect: root; text: "Skills"; width: parent.width }
      SkillsPicker { dialect: root }
      SectionLabel { dialect: root; text: "Ready"; width: parent.width }
      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(11)
        text: root.summary
      }
      HelpText {
        dialect: root
        text: "Finish opens the chat with my first session. Say hi — or click my mouth any time. Everything is in Settings."
      }
    }
  }

  // Custom ink needs the same colour wheel as Settings; the wizard's picker
  // flag is driven by the shared InkPicker.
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

  // The shared push-to-talk capture veil: it belongs to the host card so the
  // panel dims as a whole while a chord is being recorded.
  KeyCaptureVeil { dialect: root }
}
