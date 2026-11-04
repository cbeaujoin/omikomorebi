pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import qs.Commons

// Omi's settings card, now in four short pages instead of one long scroll:
// Look / Behavior / Voice / Media. It is still a pure view: it reads the
// daemon's config and emits intents; nothing here writes files or talks to the
// socket directly.
Item {
  id: root

  property var config: ({})
  // The agents Omarchy knows, described by the daemon's config reply:
  // {id, name, installed, drivable, default, selected}.
  property var agents: []
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"

  signal closeRequested()
  signal patch(var value)      // a config patch object
  signal mute(var value)       // {listen?: bool, voice?: bool}
  signal sizeRequested(int px)
  signal testVoice()
  signal testListen()
  signal chatReset()
  signal voxtypeConfig()
  signal demoMotion()

  readonly property string defaultAgentName: {
    const list = root.agents || []
    for (let i = 0; i < list.length; i++) {
      const row = list[i]
      if (row && row.default === true) return String(row.name || row.id)
    }
    return ""
  }

  readonly property int buttonHeight: 26
  readonly property int rowGap: 8
  property int tab: 0
  property bool pickerOpen: false

  readonly property string inkSetting: String(cfg("ink", "theme"))
  readonly property bool inkIsHex: /^#[0-9a-fA-F]{6}$/.test(inkSetting)
  readonly property color inkColor: inkIsHex ? inkSetting : accent

  readonly property string positionHelp: {
    const mode = String(cfg("position", "auto"))
    if (mode === "corners") return "Corners: follow the active window's nearest free corner. Idle moves alternate with a free screen corner."
    if (mode === "gaps") return "Gaps: park in the empty space between windows. When no gap fits, the floor takes over."
    if (mode === "still") return "Still: never move on his own; only you move him."
    return "Auto: perch on the active window's edges, then the floor. A window switch or cursor move follows within ~3 s."
  }

  readonly property string dwellHelp: {
    const seconds = Number(cfg("world_dwell", 20))
    if (seconds >= 60) return "Calm: at most one idle wander a minute. Window switches and cursor moves still follow within ~3 s."
    if (seconds <= 8) return "Energetic: at most one idle wander every 8 seconds. Follows still happen within ~3 s."
    return "Normal: at most one idle wander every 20 seconds. Follows still happen within ~3 s."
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
        anchors.verticalCenter: parent.verticalCenter
        text: "Settings"
        color: root.foreground
        font.pixelSize: 18
        font.bold: true
      }
      Btn {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        label: "close"
        onClicked: root.closeRequested()
      }
    }

    // ------------------------------------------------------------------ tabs
    Row {
      id: tabs
      anchors.top: header.bottom
      anchors.topMargin: 8
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.leftMargin: 16
      anchors.rightMargin: 16
      spacing: 6
      Btn { label: "Look"; active: root.tab === 0; onClicked: root.tab = 0 }
      Btn { label: "Behavior"; active: root.tab === 1; onClicked: root.tab = 1 }
      Btn { label: "Voice"; active: root.tab === 2; onClicked: root.tab = 2 }
      Btn { label: "Media"; active: root.tab === 3; onClicked: root.tab = 3 }
      Btn { label: "Agent"; active: root.tab === 4; onClicked: root.tab = 4 }
    }

    // ----------------------------------------------------------------- pages
    Item {
      id: pages
      anchors.top: tabs.bottom
      anchors.topMargin: 10
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.leftMargin: 16
      anchors.rightMargin: 16
      anchors.bottom: footer.top
      anchors.bottomMargin: 8

      // ----------------------------------------------------------------- look
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.tab === 0

        Section { text: "Ink"; width: parent.width }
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

        Section { text: "Size"; width: parent.width }
        Row {
          spacing: 6
          Btn { label: "160"; active: Number(root.cfg("size", 240)) === 160; onClicked: root.sizeRequested(160) }
          Btn { label: "210"; active: Number(root.cfg("size", 240)) === 210; onClicked: root.sizeRequested(210) }
          Btn { label: "260"; active: Number(root.cfg("size", 240)) === 260; onClicked: root.sizeRequested(260) }
          Btn { label: "320"; active: Number(root.cfg("size", 240)) === 320; onClicked: root.sizeRequested(320) }
        }

        Section { text: "Motion"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("motion.on", true) === true
            onClicked: root.patch(root.nested("motion.on", true))
          }
          Btn {
            label: "off"
            active: root.cfg("motion.on", true) === false
            onClicked: root.patch(root.nested("motion.on", false))
          }
        }
        Row {
          spacing: 6
          Btn {
            label: "calm"
            active: String(root.cfg("motion.style", "calm")) === "calm"
            onClicked: root.patch(root.nested("motion.style", "calm"))
          }
          Btn {
            label: "bouncy"
            active: String(root.cfg("motion.style", "calm")) === "bouncy"
            onClicked: root.patch(root.nested("motion.style", "bouncy"))
          }
          Btn {
            label: "jelly"
            active: String(root.cfg("motion.style", "calm")) === "jelly"
            onClicked: root.patch(root.nested("motion.style", "jelly"))
          }
          Btn {
            label: "rolling"
            active: String(root.cfg("motion.style", "calm")) === "rolling"
            onClicked: root.patch(root.nested("motion.style", "rolling"))
          }
          Btn { label: "demo"; onClicked: root.demoMotion() }
        }
      }

      // ------------------------------------------------------------- behavior
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.tab === 1

        Section { text: "Position"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "auto (windows)"
            active: String(root.cfg("position", "auto")) === "auto"
            onClicked: root.patch(root.nested("position", "auto"))
          }
          Btn {
            label: "corners"
            active: String(root.cfg("position", "auto")) === "corners"
            onClicked: root.patch(root.nested("position", "corners"))
          }
          Btn {
            label: "gaps (free space)"
            active: String(root.cfg("position", "auto")) === "gaps"
            onClicked: root.patch(root.nested("position", "gaps"))
          }
          Btn {
            label: "still"
            active: String(root.cfg("position", "auto")) === "still"
            onClicked: root.patch(root.nested("position", "still"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.positionHelp
        }

        Section { text: "Wander"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Wander lets Omi relocate while idle. The timeout is the minimum gap between those moves; half stay on the active window, half may wander. Switching windows or moving the cursor follows within ~3 s regardless, and he never moves asleep, talking, or with a bubble up."
        }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("world", true) === true
            onClicked: root.patch(root.nested("world", true))
          }
          Btn {
            label: "off"
            active: root.cfg("world", true) === false
            onClicked: root.patch(root.nested("world", false))
          }
          Btn {
            label: "60 s · calm"
            active: Number(root.cfg("world_dwell", 20)) === 60
            onClicked: root.patch(root.nested("world_dwell", 60))
          }
          Btn {
            label: "20 s · normal"
            active: Number(root.cfg("world_dwell", 20)) === 20
            onClicked: root.patch(root.nested("world_dwell", 20))
          }
          Btn {
            label: "8 s · energetic"
            active: Number(root.cfg("world_dwell", 20)) === 8
            onClicked: root.patch(root.nested("world_dwell", 8))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: root.dwellHelp
        }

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
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Visible: Omi is on the desktop when the shell starts. Hidden: summon him from the bar widget or with omikomorebi-ctl toggle."
        }

      }

      // ---------------------------------------------------------------- voice
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.tab === 2

        Section { text: "Mutes"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "mute listening"
            active: root.cfg("muted.listen", false) === true
            onClicked: root.mute({listen: !(root.cfg("muted.listen", false) === true)})
          }
          Btn {
            label: "mute voice"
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
        }

        Section { text: "Hearing (voxtype)"; width: parent.width }
        Row {
          spacing: 6
          Btn { label: "2 s"; active: Number(root.cfg("listen.seconds", 4)) === 2; onClicked: root.patch(root.nested("listen.seconds", 2)) }
          Btn { label: "4 s"; active: Number(root.cfg("listen.seconds", 4)) === 4; onClicked: root.patch(root.nested("listen.seconds", 4)) }
          Btn { label: "8 s"; active: Number(root.cfg("listen.seconds", 4)) === 8; onClicked: root.patch(root.nested("listen.seconds", 8)) }
          Field {
            width: 90
            text: String(root.cfg("listen.language", ""))
            placeholderText: "lang (auto)"
            onEditingFinished: root.patch(root.nested("listen.language", text.trim()))
          }
          Btn { label: "listen now"; onClicked: root.testListen() }

          // Same microphone as the bar's Dictate indicator (Nerd Font glyph).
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
              text: "󰍬"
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

        Section { text: "Reply language"; width: parent.width }
        Field {
          width: parent.width
          text: String(root.cfg("language", ""))
          placeholderText: "e.g. Français (empty = match the user)"
          onEditingFinished: root.patch(root.nested("language", text.trim()))
        }

        Section { text: "Always listen"; width: parent.width }
        Row {
          spacing: 6
          Btn {
            label: "on"
            active: root.cfg("listen.always", false) === true
            onClicked: root.patch(root.nested("listen.always", true))
          }
          Btn {
            label: "off"
            active: root.cfg("listen.always", false) === false
            onClicked: root.patch(root.nested("listen.always", false))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Microphone stays open while Omi is idle: local VAD costs ~0.4% of a core; each detected phrase runs the normal voxtype transcription. Off by default."
        }

        Section { text: "Voice"; width: parent.width }
        Row {
          spacing: 6
          Btn { label: "off"; active: root.cfg("tts", "off") === "off"; onClicked: root.patch(root.nested("tts", "off")) }
          Btn { label: "piper"; active: root.cfg("tts", "off") === "piper"; onClicked: root.patch(root.nested("tts", "piper")) }
          Btn { label: "soVITS"; active: root.cfg("tts", "off") === "sovits"; onClicked: root.patch(root.nested("tts", "sovits")) }
          Btn { label: "test"; onClicked: root.testVoice() }
        }
        Field {
          width: parent.width
          text: String(root.cfg("piper.model", ""))
          placeholderText: "piper voice model path"
          onEditingFinished: root.patch(root.nested("piper.model", text.trim()))
        }
        Field {
          width: parent.width
          text: String(root.cfg("sovits.url", ""))
          placeholderText: "soVITS server URL"
          onEditingFinished: root.patch(root.nested("sovits.url", text.trim()))
        }

        Section { text: "Agent replies"; width: parent.width }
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
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.tab === 3

        Section { text: "Music"; width: parent.width }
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

        Section { text: "Fullscreen & video"; width: parent.width }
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
          text: "A playing MPRIS player gives Omi the party face; a video player or any fullscreen window hides him until it ends."
        }
      }

      // ----------------------------------------------------------------- agent
      Column {
        anchors.fill: parent
        spacing: root.rowGap
        visible: root.tab === 4

        Section { text: "Chat agent"; width: parent.width }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Omarchy's default: "
                + (root.defaultAgentName !== "" ? root.defaultAgentName : "none chosen")
        }
        Row {
          spacing: 6
          Btn {
            label: "system default"
            active: String(root.cfg("agent", "")) === ""
            onClicked: root.patch(root.nested("agent", ""))
          }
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
          text: "Omi chats in his own session: OpenCode gets a dedicated \u201cOmi\u201d session in the workspace below, other agents answer headlessly there. Voice and dictation write into this same session, and new session clears both. Greyed agents have no headless mode or are not installed."
        }

        Section { text: "Workspace"; width: parent.width }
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
      text: "Hover Omi to breathe. Click the mouth to toggle the chat. " +
            "Right-click: menu. Right-drag / wheel: resize. Middle-click: mute. " +
            "Left-drag: move. Ctrl+left-drag: precise move."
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
}
