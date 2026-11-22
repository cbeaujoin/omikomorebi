pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import "../../../vendor/avatars/kits.js" as Kits

// The character's first-run wizard: the OS-installer shape — one question per page,
// live changes on the pet, and a skip. It is a pure view: it reads the config
// and emits patches; the overlay applies them through the daemon.
Item {
  id: root

  property var config: ({})
  property string avatar: ""
  property var agents: []
  // The wake models the daemon found, so the wizard can offer hands-free
  // without pretending a model exists.
  property var wakeModels: []
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"

  property int step: 0
  readonly property int lastStep: 5

  signal patch(var value)
  signal testVoice()
  signal demoMotion()
  signal finish()
  signal skip()
  signal pickAgent()

  readonly property int buttonHeight: 26
  readonly property int rowGap: 8
  readonly property color muted: Qt.rgba(root.foreground.r, root.foreground.g,
                                         root.foreground.b, 0.45)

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

  readonly property string defaultAgentName: {
    var list = root.agents || []
    for (var i = 0; i < list.length; i++) {
      if (list[i] && list[i].default === true)
        return String(list[i].name || list[i].id)
    }
    return ""
  }

  // What the character is set to chat with; empty while no agent has been chosen.
  readonly property string selectedAgentName: {
    var selected = String(root.cfg("agent", ""))
    if (selected === "") return ""
    var list = root.agents || []
    for (var i = 0; i < list.length; i++) {
      if (list[i] && String(list[i].id) === selected)
        return String(list[i].name || list[i].id)
    }
    return selected
  }

  readonly property string replyLanguage: String(root.cfg("language", ""))
  readonly property string activeAvatar: {
    var id = String(root.avatar || root.cfg("avatar", Kits.defaultAvatar))
    return (Kits.kits[id] && Kits.apps[id]) ? id : Kits.defaultAvatar
  }
  readonly property var avatarList: Kits.avatars || []
  readonly property string activeCharacter: {
    var meta = Kits.apps[root.activeAvatar] || {}
    return String(meta.name || root.activeAvatar)
  }
  readonly property string positionName: {
    const mode = String(root.cfg("position_mode", "smart_follow"))
    if (mode === "window_corners") return "window corners"
    if (mode === "window_perimeter") return "window perimeter"
    if (mode === "screen_corners") return "screen corners"
    if (mode === "screen_perimeter") return "screen perimeter"
    if (mode === "whitespace") return "whitespace"
    if (mode === "free_placement") return "manual"
    return "smart follow"
  }
  readonly property string summary:
    "Character: " + root.activeCharacter
    + "  ·  Language: " + (root.replyLanguage !== "" ? root.replyLanguage : "auto")
    + "  ·  Voice: " + String(root.cfg("tts", "off"))
    + "  ·  Wake: " + (root.cfg("wakeword.enabled", false) === true ? "on" : "off")
    + "  ·  Placement: " + root.positionName

  readonly property var wakeChoices: {
    var list = root.wakeModels || []
    var out = []
    for (var i = 0; i < list.length; i++) {
      if (list[i] && list[i].available === true) out.push(list[i])
    }
    return out
  }

  function wakeOn() {
    var choices = root.wakeChoices
    if (!choices.length) return
    var model = String(root.cfg("wakeword.model", ""))
    var keep = false
    for (var i = 0; i < choices.length; i++)
      if (String(choices[i].id) === model) keep = true
    // One patch: the daemon arms with the right model on the first try.
    var patch = root.nested("wakeword.enabled", true)
    if (!keep) patch.wakeword.model = String(choices[0].id)
    // One microphone, one mode: arming the ear turns Always listen off.
    patch.listen = {always: false}
    root.patch(patch)
  }

  function placementFollowsWindows(mode) {
    return ["smart_follow", "window_corners", "window_perimeter", "whitespace"]
      .indexOf(String(mode)) >= 0
  }

  function placementRoams(mode) {
    const id = String(mode)
    if (["smart_follow", "free_placement"].indexOf(id) >= 0) return false
    // Window corners and window perimeter both roam the current active window
    // even while Follow window switches is on.
    return true
  }

  readonly property var languages: [
    { label: "English", code: "en" },
    { label: "Français", code: "fr" },
    { label: "Deutsch", code: "de" },
    { label: "Español", code: "es" },
    { label: "Italiano", code: "it" },
    { label: "Português", code: "pt" },
    { label: "Nederlands", code: "nl" },
    { label: "Polski", code: "pl" },
    { label: "Русский", code: "ru" },
    { label: "日本語", code: "ja" },
    { label: "한국어", code: "ko" },
    { label: "中文", code: "zh" },
    { label: "Türkçe", code: "tr" },
    { label: "العربية", code: "ar" },
    { label: "हिन्दी", code: "hi" }
  ]

  component Btn: Rectangle {
    id: btn
    property string label: ""
    property bool active: false
    signal clicked()
    height: root.buttonHeight
    width: Math.max(44, labelText.implicitWidth + 20)
    radius: 6
    opacity: enabled ? 1 : 0.35
    color: btn.active ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
    border.width: 1
    border.color: btn.active ? root.accent
                             : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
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

  component Section: Text {
    color: root.muted
    font.pixelSize: 10
    font.letterSpacing: 1
    font.capitalization: Font.AllUppercase
    topPadding: 6
  }

  component Help: Text {
    width: parent ? parent.width : 0
    wrapMode: Text.WordWrap
    color: root.muted
    font.pixelSize: 10
  }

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
        font.pixelSize: 18
        font.bold: true
      }
      Text {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: (root.step + 1) + " / " + (root.lastStep + 1)
        color: root.muted
        font.pixelSize: 11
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

      // --------------------------------------------------------- welcome
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 0

        Text {
          text: "Hi, I'm " + root.activeCharacter + "."
          color: root.foreground
          font.pixelSize: 24
          font.bold: true
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.foreground
          font.pixelSize: 11
          lineHeight: 1.2
          text: "I live on your desktop, hear you through voxtype, and answer "
                + "in my bubble or in the chat. Let's set me up — every choice "
                + "applies right away and can be changed later in Settings."
        }
        Section { text: "Language"; width: parent.width }
        Text {
          text: "Which language should I speak?"
          color: root.foreground
          font.pixelSize: 12
        }
        Flow {
          width: parent.width
          spacing: 6
          Repeater {
            model: root.languages
            delegate: Btn {
              required property var modelData
              label: String(modelData.label)
              active: root.replyLanguage === String(modelData.label)
              onClicked: root.patch({
                "language": String(modelData.label),
                "listen": { "language": String(modelData.code) }
              })
            }
          }
        }
        Help {
          text: "This sets my replies, my voice, and the language I hear you "
                + "in. Leave it unset to match whatever language you speak."
        }
      }

      // ------------------------------------------------------------ voice
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 1

        Section { text: "Voice"; width: parent.width }
        Text {
          text: "How should I speak?"
          color: root.foreground
          font.pixelSize: 12
        }
        Row {
          spacing: 6
          Btn {
            label: "off"
            active: root.cfg("tts", "off") === "off"
            onClicked: root.patch(root.nested("tts", "off"))
          }
          Btn {
            label: "piper"
            active: root.cfg("tts", "off") === "piper"
            onClicked: root.patch(root.nested("tts", "piper"))
          }
          Btn { label: "test"; onClicked: root.testVoice() }
        }
        Help {
          text: "Off keeps every answer a speech bubble. piper is a local, "
                + "CPU-only voice (uv tool install piper-tts). You can test it "
                + "now or change it later."
        }

        Section { text: "Wake word"; width: parent.width }
        Text {
          text: "Hands-free: say a phrase instead of pressing a key?"
          color: root.foreground
          font.pixelSize: 12
        }
        Row {
          spacing: 6
          Btn {
            label: "off"
            active: root.cfg("wakeword.enabled", false) !== true
            onClicked: root.patch(root.nested("wakeword.enabled", false))
          }
          Btn {
            label: "hands-free"
            enabled: root.wakeChoices.length > 0
            active: root.cfg("wakeword.enabled", false) === true
            onClicked: root.wakeOn()
          }
        }
        Help {
          text: root.wakeChoices.length > 0
                ? "Uses the wake engine in the settings card: the microphone "
                  + "stays closed while it is off, muted, or asleep, and the ear "
                  + "pauses while Omi speaks. Fine-tune the model and threshold "
                  + "later in Settings → Voice."
                : "No wake model is installed: run `omikomorebi-wire voice setup` "
                  + "in a terminal, then reopen this card. You can turn it on later "
                  + "in Settings → Voice."
        }
      }

      // -------------------------------------------------------- look & motion
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 2

        Section { text: "Character"; width: parent.width }
        Row {
          spacing: 6
          Repeater {
            model: root.avatarList
            delegate: Btn {
              required property var modelData
              label: String(modelData.name || modelData.id)
              active: String(modelData.id) === root.activeAvatar
              onClicked: root.patch(root.nested("avatar", String(modelData.id)))
            }
          }
        }
        Help {
          text: "Ghostmi is the original MIT character. Omi is the official "
                + "Omarchy mascot, shipped unmodified; the Omi design keeps its "
                + "own license. You can change this later in Settings."
        }

        Section { text: "Ink"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "theme"
            active: String(root.cfg("ink", "theme")) === "theme"
            onClicked: root.patch(root.nested("ink", "theme"))
          }
          Btn {
            label: "omarchy"
            active: String(root.cfg("ink", "theme")) === "#9ece6a"
            onClicked: root.patch(root.nested("ink", "#9ece6a"))
          }
        }

        Section { text: "Size"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "160"
            active: Number(root.cfg("size", 240)) === 160
            onClicked: root.patch(root.nested("size", 160))
          }
          Btn {
            label: "210"
            active: Number(root.cfg("size", 240)) === 210
            onClicked: root.patch(root.nested("size", 210))
          }
          Btn {
            label: "260"
            active: Number(root.cfg("size", 240)) === 260
            onClicked: root.patch(root.nested("size", 260))
          }
          Btn {
            label: "320"
            active: Number(root.cfg("size", 240)) === 320
            onClicked: root.patch(root.nested("size", 320))
          }
        }

        Section { text: "Motion style"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("motion_on", true) === true
            onClicked: root.patch(root.nested("motion_on", true))
          }
          Btn {
            label: "off"
            active: root.cfg("motion_on", true) === false
            onClicked: root.patch(root.nested("motion_on", false))
          }
        }
        Flow {
          width: parent.width
          spacing: 6
          Btn {
            label: "calm"
            active: String(root.cfg("motion_style", "calm")) === "calm"
            onClicked: root.patch(root.nested("motion_style", "calm"))
          }
          Btn {
            label: "bouncy"
            active: String(root.cfg("motion_style", "calm")) === "bouncy"
            onClicked: root.patch(root.nested("motion_style", "bouncy"))
          }
          Btn {
            label: "jelly"
            active: String(root.cfg("motion_style", "calm")) === "jelly"
            onClicked: root.patch(root.nested("motion_style", "jelly"))
          }
          Btn {
            label: "rolling"
            active: String(root.cfg("motion_style", "calm")) === "rolling"
            onClicked: root.patch(root.nested("motion_style", "rolling"))
          }
          Btn {
            label: "teleport"
            active: String(root.cfg("motion_style", "calm")) === "teleport"
            onClicked: root.patch(root.nested("motion_style", "teleport"))
          }
          Btn {
            label: "matrix"
            active: String(root.cfg("motion_style", "calm")) === "matrix-stylized"
            onClicked: root.patch(root.nested("motion_style", "matrix-stylized"))
          }
          Btn {
            label: "particles"
            active: String(root.cfg("motion_style", "calm")) === "matrix-particle"
            onClicked: root.patch(root.nested("motion_style", "matrix-particle"))
          }
          Btn { label: "preview"; onClicked: root.demoMotion() }
        }
      }

      // --------------------------------------------------------- placement
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 3

        Section { text: "Placement"; width: parent.width }
        Flow {
          width: parent.width
          spacing: 6
          Btn {
            label: "smart follow"
            active: String(root.cfg("position_mode", "smart_follow")) === "smart_follow"
            onClicked: root.patch(root.nested("position_mode", "smart_follow"))
          }
          Btn {
            label: "window corners"
            active: String(root.cfg("position_mode", "smart_follow")) === "window_corners"
            onClicked: root.patch(root.nested("position_mode", "window_corners"))
          }
          Btn {
            label: "window perimeter"
            active: String(root.cfg("position_mode", "smart_follow")) === "window_perimeter"
            onClicked: root.patch(root.nested("position_mode", "window_perimeter"))
          }
          Btn {
            label: "screen corners"
            active: String(root.cfg("position_mode", "smart_follow")) === "screen_corners"
            onClicked: root.patch(root.nested("position_mode", "screen_corners"))
          }
          Btn {
            label: "screen perimeter"
            active: String(root.cfg("position_mode", "smart_follow")) === "screen_perimeter"
            onClicked: root.patch(root.nested("position_mode", "screen_perimeter"))
          }
          Btn {
            label: "whitespace parking"
            active: String(root.cfg("position_mode", "smart_follow")) === "whitespace"
            onClicked: root.patch(root.nested("position_mode", "whitespace"))
          }
          Btn {
            label: "manual"
            active: String(root.cfg("position_mode", "smart_follow")) === "free_placement"
            onClicked: root.patch(root.nested("position_mode", "free_placement"))
          }
        }
        Help {
          text: "Smart follow sits on the active window's outer frame, following "
                + "window switches; inside the window a 3×3 grid picks the position, "
                + "outside when it fits and clamped inside at a screen edge otherwise, "
                + "a corner picks the side with less overlap/more free gap, and a "
                + "diagonal entry to the centre moves to that side's middle. "
                + "Window perimeter and window corners both follow to TL, then "
                + "roam the current active window clockwise even while following "
                + "(the perimeter's frame, the corners' four weighted spots); "
                + "screen corners and perimeter "
                + "walk the screen's rim; whitespace parks in the gaps; manual never "
                + "moves unless you move me."
        }

        Section { text: "Follow window switches"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("follow_active", true) === true
            enabled: root.placementFollowsWindows(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("follow_active", true))
          }
          Btn {
            label: "off"
            active: root.cfg("follow_active", true) === false
            enabled: root.placementFollowsWindows(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("follow_active", false))
          }
        }
        Help {
          text: "Screen placements ignore window switches; smart follow uses "
                + "the cursor for its side."
        }

        Section { text: "Roaming"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "off"
            active: String(root.cfg("motion_profile", "normal")) === "off"
            enabled: root.placementRoams(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("motion_profile", "off"))
          }
          Btn {
            label: "calm 60 s"
            active: String(root.cfg("motion_profile", "normal")) === "calm"
            enabled: root.placementRoams(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("motion_profile", "calm"))
          }
          Btn {
            label: "normal 20 s"
            active: String(root.cfg("motion_profile", "normal")) === "normal"
            enabled: root.placementRoams(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("motion_profile", "normal"))
          }
          Btn {
            label: "energetic 8 s"
            active: String(root.cfg("motion_profile", "normal")) === "energetic"
            enabled: root.placementRoams(root.cfg("position_mode", "smart_follow"))
            onClicked: root.patch(root.nested("motion_profile", "energetic"))
          }
        }
        Help {
          text: "The gap between my own autonomous moves. Following the active "
                + "window still works with roaming off; smart follow is steered "
                + "by the pointer while it is inside the active window."
        }

        Section { text: "Idle mood"; width: parent.width }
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
        Help {
          text: "The moods I may show on my own. Calm is the quiet set, "
                + "balanced adds the everyday expressions, lively unlocks the "
                + "loud reactions; off keeps my state face."
        }
      }

      // ------------------------------------------------- startup & hearing
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 4

        Section { text: "At startup"; width: parent.width }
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
        Help {
          text: "Visible means I'm on the desktop when the shell starts; "
                + "hidden means you summon me from the bar."
        }

        Section { text: "Hearing"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "always listen: off"
            active: root.cfg("listen.always", false) === false
            onClicked: root.patch(root.nested("listen.always", false))
          }
          Btn {
            label: "on"
            active: root.cfg("listen.always", false) === true
            onClicked: root.patch({"listen": {"always": true},
                                   "wakeword": {"enabled": false}})
          }
        }
        Help {
          text: "On keeps the microphone open while I'm idle: a local VAD "
                + "detects phrases and voxtype transcribes them locally. Off by "
                + "default; you can still hold the microphone button. The wake "
                + "word and this mode share the microphone, so turning one on "
                + "turns the other off."
        }
      }

      // ------------------------------------------------------ agent & ready
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.step === 5

        Section { text: "Chat agent"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.foreground
          font.pixelSize: 11
          text: root.selectedAgentName !== ""
              ? "I'll chat with " + root.selectedAgentName + " in my own session."
              : "No agent is set yet — pick one and I'll take it on."
        }
        Row {
          spacing: 6
          visible: root.selectedAgentName === ""
          Btn {
            label: "pick one"
            onClicked: root.pickAgent()
          }
        }
        Help {
          text: "Omarchy's default: "
                + (root.defaultAgentName !== "" ? root.defaultAgentName : "none chosen")
                + ". Until an agent is picked, I follow it; after that I own "
                + "the choice. Voice, dictation and the chat all use it."
        }

        Section { text: "Ready"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: root.foreground
          font.pixelSize: 11
          text: root.summary
        }
        Help {
          text: "Finish opens the chat with my first session. Say hi — or "
                + "click my mouth any time. Everything is in Settings."
        }
      }
    }

    Item {
      id: footer
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.bottom: parent.bottom
      anchors.margins: 16
      height: 28

      Row {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        Btn { label: "skip setup"; onClicked: root.skip() }
      }
      Row {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        Btn {
          label: "back"
          enabled: root.step > 0
          onClicked: root.step -= 1
        }
        Btn {
          label: root.step === root.lastStep ? "finish" : "next"
          onClicked: {
            if (root.step === root.lastStep) root.finish()
            else root.step += 1
          }
        }
      }
    }
  }
}
