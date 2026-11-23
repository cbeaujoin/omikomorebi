pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import qs.Commons

// Omi's chat panel: a second window onto Omarchy's running agent session.
//
// It is a pure view over `chat` (the daemon's shaped transcript) and emits
// intents; the daemon owns the opencode API. The session is whichever one the
// agent service calls active, so what is typed here lands in the same
// conversation the TUI is in — no parallel context, no fake memory.
Item {
  id: root

  property var chat: ({})
  property string notice: ""
  property bool active: false
  // Draw the agent's optional `ui` block (A2UI) under an answer. Off leaves
  // the chat as markdown; the daemon does not even forward the block then.
  property bool a2ui: false
  // The daemon's state and listening mute: they drive the dictation button
  // and the activity line (listening / transcribing / agent working).
  property string state: ""
  property bool muted: false
  // Always listen owns the microphone already, so the dictation button has
  // nothing to add there; it stays for "off" and for the wake word (talking
  // without saying the name).
  property bool alwaysListening: false
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"

  signal send(string text)
  signal closeRequested()
  signal refresh()
  signal voiceRequested()
  signal voiceStopRequested()
  signal cancelRequested()
  signal copyRequested(string text)
  signal resetRequested()
  signal openRequested()
  signal terminalRequested(string text)
  signal permissionRequested(string id, string decision)
  signal popoutRequested()
  signal dockRequested()

  // The docked card shows "float"; the popout window shows "dock".
  property bool poppedOut: false
  // The chat's way out when the selected agent has no headless mode (or is
  // missing): Omarchy's launcher opens the system default in a terminal.
  property bool terminalAvailable: false
  property string terminalAgent: ""

  readonly property var messages: chat && chat.messages ? chat.messages : []
  readonly property string sessionTitle: chat && chat.session && chat.session.title
    ? String(chat.session.title) : "agent"
  readonly property string agentName: chat && chat.session && chat.session.agent
    ? String(chat.session.agent) : ""
  readonly property bool busy: !!(chat && chat.busy === true)
  // OpenCode sessions have a server id (`ses_…`) that its own TUI can reopen;
  // a headless agent's transcript is ours alone, so the button stays hidden.
  readonly property bool canOpen:
    !!(chat && chat.session && /^ses_[A-Za-z0-9_-]+$/.test(String(chat.session.id)))
  // OpenCode may be waiting for the user before it continues.
  readonly property var permissions: chat && chat.permissions ? chat.permissions : []

  // The two ends of the conversation, for the action row: retry the last
  // question, or copy/continue the last answer.
  // The follow-ups the panel itself can send. "Ask that again" means the last
  // real question, not the "Go on." or the card press it may have just sent —
  // otherwise it and "Continue" repeat the same turn.
  readonly property var followUps: [
    "Go on.",
    "Explain that more simply, in a few sentences."
  ]
  readonly property string lastUser: {
    for (var i = root.messages.length - 1; i >= 0; i--) {
      var message = root.messages[i]
      if (!message || message.role !== "user") continue
      var text = String(message.text || "").trim()
      var raw = String(message.raw !== undefined ? message.raw : message.text || "").trim()
      if (text === "") continue
      if (raw.indexOf("[ui] ") === 0) continue
      if (root.followUps.indexOf(text) >= 0) continue
      return text
    }
    return ""
  }
  readonly property string lastAssistant: {
    for (var j = root.messages.length - 1; j >= 0; j--) {
      var answer = root.messages[j]
      if (answer && answer.role === "assistant" && String(answer.text || "") !== "")
        return String(answer.text)
    }
    return ""
  }
  // Which message was just copied (for its own ✓), and the send guard.
  property int copiedIndex: -1
  Timer {
    id: copiedTimer
    interval: 1500
    onTriggered: root.copiedIndex = -1
  }

  function copyMessage(index, text) {
    if (String(text || "") === "") return
    root.copyRequested(String(text))
    root.copiedIndex = index
    copiedTimer.restart()
  }

  // A turn is in flight from this panel. The daemon's `busy` arrives a poll
  // later, so without this a quick double-click sends the question twice.
  property bool sending: false
  property int sendMark: 0
  Timer {
    id: sendGuard
    interval: 30000
    onTriggered: root.sending = false
  }

  function sendOnce(text) {
    // Only our own guard: `busy` lags the daemon by a poll and would both
    // allow a double send before it arrives and block the row after the reply
    // has already been shown. The daemon still refuses a real second turn.
    if (root.sending) return
    root.sending = true
    root.sendMark = root.messages.length
    sendGuard.restart()
    root.send(text)
  }
  // The last control the user pressed, shown in the activity line for a
  // moment: an agent turn takes a second, and a silent click reads as broken.
  property string lastAction: ""
  Timer {
    id: actionTimer
    interval: 2500
    onTriggered: root.lastAction = ""
  }

  readonly property bool recording: root.active && root.state === "listening"
  // Listening itself is not a blocked state: the microphone button doubles as
  // "stop", so it stays live while its own capture runs.
  readonly property bool voiceBlocked:
    root.busy || root.state === "transcribing" ||
    root.state === "thinking" || root.state === "speaking"
  readonly property string activity: {
    if (root.notice !== "") return ""
    if (root.lastAction !== "") return "sent: " + root.lastAction
    if (root.state === "listening") return "listening…"
    if (root.state === "transcribing") return "transcribing…"
    if (root.state === "thinking" || root.busy) return "the agent is working…"
    return ""
  }

  function submit() {
    const text = input.text.trim()
    if (text === "" || root.sending) return
    input.text = ""
    root.sendOnce(text)
  }

  function scrollToEnd() {
    if (root.messages.length > 0) list.positionViewAtEnd()
  }

  onChatChanged: {
    // The turn is over the moment its answer is on screen. OpenCode keeps
    // `busy` true for a few seconds after the reply lands, so waiting for that
    // left the follow-ups greyed out long after the text was there.
    if (root.sending && root.messages.length > root.sendMark) {
      const last = root.messages[root.messages.length - 1]
      const replied = last && last.role === "assistant"
        && String(last.text || "").trim() !== ""
      if (replied || !root.busy) root.sending = false
    }
    Qt.callLater(root.scrollToEnd)
  }
  onActiveChanged: if (active) Qt.callLater(function () { input.forceActiveFocus() })
  onMessagesChanged: Qt.callLater(root.scrollToEnd)

  // A follow-up action, drawn rather than written: one small glyph per verb,
  // in the same Canvas language as the play and record controls. `on` is the
  // enabled state; a disabled action stays visible so the row does not jump.
  component IconAction: Rectangle {
    id: action
    // "again" (a loop), "continue" (an arrow), "simpler" (shortening lines).
    property string glyph: "again"
    property bool on: true
    property string hint: ""
    signal clicked()

    width: 24
    height: 24
    radius: 5
    opacity: action.on ? 1 : 0.35
    // No frame: these are glyphs, not buttons. The hover is a soft well.
    color: action.on && actionHover.hovered
      ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.10)
      : "transparent"

    Canvas {
      id: glyphCanvas
      anchors.fill: parent
      onPaint: {
        var ctx = getContext("2d")
        var ink = action.on && actionHover.hovered ? root.accent : root.foreground
        ctx.clearRect(0, 0, width, height)
        ctx.strokeStyle = ink
        ctx.lineWidth = 1.5
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        if (action.glyph === "again") {
          ctx.beginPath()
          ctx.arc(11, 11, 5.2, -0.55, 4.55)
          ctx.stroke()
          // The arrow head closes the loop at its gap.
          var a = -0.55
          var x = 11 + 5.2 * Math.cos(a)
          var y = 11 + 5.2 * Math.sin(a)
          ctx.beginPath()
          ctx.moveTo(x - 3.6, y - 1.6)
          ctx.lineTo(x, y)
          ctx.lineTo(x - 0.6, y - 4.2)
          ctx.stroke()
        } else if (action.glyph === "continue") {
          ctx.beginPath()
          ctx.moveTo(4, 11)
          ctx.lineTo(17, 11)
          ctx.stroke()
          ctx.beginPath()
          ctx.moveTo(12.2, 6.4)
          ctx.lineTo(17, 11)
          ctx.lineTo(12.2, 15.6)
          ctx.stroke()
        } else if (action.glyph === "simpler") {
          // Shorter and shorter lines: the same answer, less of it.
          ctx.beginPath()
          ctx.moveTo(4, 7); ctx.lineTo(17, 7)
          ctx.moveTo(4, 11); ctx.lineTo(13, 11)
          ctx.moveTo(4, 15); ctx.lineTo(9, 15)
          ctx.stroke()
        } else if (action.glyph === "new") {
          ctx.beginPath()
          ctx.moveTo(12, 5.5); ctx.lineTo(12, 18.5)
          ctx.moveTo(5.5, 12); ctx.lineTo(18.5, 12)
          ctx.stroke()
        } else if (action.glyph === "open") {
          // External link: a window with the arrow leaving through its corner.
          ctx.beginPath()
          ctx.moveTo(12, 6); ctx.lineTo(6, 6); ctx.lineTo(6, 18)
          ctx.lineTo(18, 18); ctx.lineTo(18, 12)
          ctx.stroke()
          ctx.beginPath()
          ctx.moveTo(11, 13); ctx.lineTo(19.5, 4.5)
          ctx.stroke()
          ctx.beginPath()
          ctx.moveTo(13.5, 4.5); ctx.lineTo(19.5, 4.5); ctx.lineTo(19.5, 10.5)
          ctx.stroke()
        } else if (action.glyph === "terminal") {
          // The project's own face: a prompt.
          ctx.beginPath()
          ctx.moveTo(6.5, 7.5); ctx.lineTo(12, 12); ctx.lineTo(6.5, 16.5)
          ctx.stroke()
          ctx.beginPath()
          ctx.moveTo(13.5, 16.5); ctx.lineTo(18, 16.5)
          ctx.stroke()
        } else if (action.glyph === "float") {
          // Two windows: the panel in one of its own.
          ctx.strokeRect(4.5, 5.5, 10.5, 9)
          ctx.fillStyle = root.background
          ctx.fillRect(9, 9.5, 10.5, 9)
          ctx.strokeRect(9, 9.5, 10.5, 9)
        } else if (action.glyph === "dock") {
          // One window, with the panel's own strip: back in the dock.
          ctx.strokeRect(4.5, 5.5, 15, 13)
          ctx.beginPath()
          ctx.moveTo(4.5, 15); ctx.lineTo(19.5, 15)
          ctx.stroke()
        } else {
          // close
          ctx.beginPath()
          ctx.moveTo(7, 7); ctx.lineTo(17, 17)
          ctx.moveTo(17, 7); ctx.lineTo(7, 17)
          ctx.stroke()
        }
      }
      Connections {
        target: root
        function onForegroundChanged() { glyphCanvas.requestPaint() }
        function onAccentChanged() { glyphCanvas.requestPaint() }
      }
      Connections {
        target: actionHover
        function onHoveredChanged() { glyphCanvas.requestPaint() }
      }
    }

    HoverHandler { id: actionHover }
    ToolTip.visible: actionHover.hovered && action.hint !== ""
    ToolTip.delay: 400
    ToolTip.text: action.hint
    MouseArea {
      anchors.fill: parent
      enabled: action.on
      cursorShape: Qt.PointingHandCursor
      onClicked: action.clicked()
    }
  }

  // A small text action: copy, retry, or one of the follow-ups. `on` is the
  // enabled state; a disabled action stays visible so the row does not jump.
  component TinyButton: Rectangle {
    id: button
    property string label: ""
    property bool on: true
    property color ink: "#cacccc"
    signal clicked()

    width: textItem.implicitWidth + 14
    height: 18
    radius: 4
    color: button.on ? Qt.rgba(button.ink.r, button.ink.g, button.ink.b, 0.07)
                     : "transparent"
    border.width: 1
    border.color: Qt.rgba(button.ink.r, button.ink.g, button.ink.b,
                          button.on ? 0.22 : 0.08)

    Text {
      id: textItem
      anchors.centerIn: parent
      text: button.label
      color: button.on ? button.ink
                       : Qt.rgba(button.ink.r, button.ink.g, button.ink.b, 0.28)
      font.pixelSize: 9
    }
    MouseArea {
      anchors.fill: parent
      enabled: button.on
      cursorShape: Qt.PointingHandCursor
      onClicked: button.clicked()
    }
  }

  // The expanded bubble: same rounded surface, same ink accent. It grows
  // from the bubble's spot rather than appearing as an unrelated panel.
  Rectangle {
    anchors.fill: parent
    radius: 10
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.97)
    border.width: 1
    border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.55)
    opacity: root.active ? 1 : 0
    scale: root.active ? 1 : 0.97
    transformOrigin: Item.Center

    Behavior on opacity {
      NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
    }
    Behavior on scale {
      NumberAnimation { duration: 220; easing.type: Easing.OutCubic }
    }

    // ---------------------------------------------------------------- header
    Item {
      id: chatHeader
      anchors.top: parent.top
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.margins: 12
      height: 30

      Text {
        anchors.left: parent.left
        anchors.right: headActions.left
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: root.sessionTitle + (root.agentName !== "" ? "  ·  " + root.agentName : "")
        color: root.foreground
        font.pixelSize: 13
        font.bold: true
        elide: Text.ElideRight
      }

      Row {
        id: headActions
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6

        IconAction {
          glyph: "new"
          hint: "New session"
          onClicked: root.resetRequested()
        }
        IconAction {
          glyph: "open"
          hint: "Open in opencode"
          on: root.canOpen
          visible: root.canOpen
          onClicked: root.openRequested()
        }
        IconAction {
          // Only when the panel cannot drive the chosen agent. The draft goes
          // to Omarchy's own launcher, which opens the system default in a
          // terminal and owns its flags.
          glyph: "terminal"
          hint: "Send the draft to a terminal"
          visible: root.terminalAvailable
          onClicked: root.terminalRequested(input.text)
        }
        IconAction {
          glyph: root.poppedOut ? "dock" : "float"
          hint: root.poppedOut ? "Dock to the panel" : "Float in its own window"
          onClicked: root.poppedOut ? root.dockRequested() : root.popoutRequested()
        }
        IconAction {
          glyph: "close"
          hint: "Close"
          onClicked: root.closeRequested()
        }
      }
    }

    // ---------------------------------------------------------------- status
    Text {
      id: status
      anchors.top: chatHeader.bottom
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.margins: 12
      height: visible ? implicitHeight : 0
      visible: root.notice !== "" || root.activity !== ""
      text: root.notice !== "" ? root.notice : root.activity
      color: root.notice !== "" ? "#f7768e" : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
      font.pixelSize: 10
      wrapMode: Text.WordWrap
    }

    // Pending permission requests: OpenCode is waiting for Allow or Deny
    // before it can continue. They sit above the transcript, so the answer
    // is always in reach.
    Column {
      id: permissionCards
      anchors.top: status.visible ? status.bottom : chatHeader.bottom
      anchors.topMargin: 6
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.leftMargin: 12
      anchors.rightMargin: 12
      spacing: 4
      height: childrenRect.height

      Repeater {
        model: root.permissions
        delegate: Rectangle {
          id: permissionCard
          required property var modelData

          width: permissionCards.width
          height: permissionColumn.implicitHeight + 12
          radius: 6
          color: Qt.rgba(0.94, 0.78, 0.45, 0.10)
          border.width: 1
          border.color: Qt.rgba(0.94, 0.78, 0.45, 0.55)

          Column {
            id: permissionColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 6
            spacing: 3

            Text {
              width: parent.width
              text: "The agent wants to: " + String(permissionCard.modelData.title || "")
              color: "#f0c674"
              font.pixelSize: 10
              font.bold: true
              wrapMode: Text.WordWrap
            }
            Text {
              width: parent.width
              visible: text !== ""
              text: String(permissionCard.modelData.detail || "")
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.65)
              font.family: "monospace"
              font.pixelSize: 9
              wrapMode: Text.WrapAnywhere
              maximumLineCount: 3
              elide: Text.ElideRight
            }
            Row {
              spacing: 4
              TinyButton {
                label: "allow once"
                ink: root.foreground
                onClicked: root.permissionRequested(
                  String(permissionCard.modelData.id), "once")
              }
              TinyButton {
                label: "always"
                ink: root.foreground
                onClicked: root.permissionRequested(
                  String(permissionCard.modelData.id), "always")
              }
              TinyButton {
                label: "deny"
                ink: root.foreground
                onClicked: root.permissionRequested(
                  String(permissionCard.modelData.id), "reject")
              }
            }
          }
        }
      }
    }

    // -------------------------------------------------------------- messages
    ListView {
      id: list
      anchors.top: permissionCards.height > 0 ? permissionCards.bottom
                 : (status.visible ? status.bottom : chatHeader.bottom)
      anchors.topMargin: 6
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.bottom: actions.top
      anchors.margins: 12
      clip: true
      spacing: 6
      boundsBehavior: Flickable.StopAtBounds
      model: root.messages
      // The transcript is the one part of the panel that can be long: a thin
      // bar says how much is below without a border around it.
      ScrollBar.vertical: ScrollBar {
        id: chatScroll
        policy: ScrollBar.AsNeeded
        width: 6
        anchors.right: parent.right
        contentItem: Rectangle {
          implicitWidth: 4
          radius: 2
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b,
                         chatScroll.pressed ? 0.6 : 0.34)
        }
        background: Item {}
      }

      delegate: Item {
        id: row
        required property var modelData
        required property int index

        width: ListView.view ? ListView.view.width : 0
        readonly property bool mine: modelData && modelData.role === "user"
        // The agent's optional controls (A2UI). Off in Settings → Agent, in
        // which case the answer is the markdown body and nothing else.
        readonly property var ui: modelData && modelData.ui ? modelData.ui : []
        readonly property bool hasUi: root.a2ui && !row.mine && ui.length > 0
        readonly property string copyText: modelData ? String(modelData.text || "") : ""
        // A pressed control is a message, so a card that a `[ui]` turn follows
        // has already been answered — also after the panel is reopened.
        readonly property bool uiUsed: {
          var next = root.messages[row.index + 1]
          if (!next || next.role !== "user") return false
          return String(next.raw !== undefined ? next.raw : next.text).indexOf("[ui] ") === 0
        }
        // The answer reads first, then its controls: the text introduces
        // them, and the buttons are the last thing under it.
        readonly property real uiHeight: row.hasUi ? surface.height + 6 : 0
        height: bubble.height + 4 + row.uiHeight

        A2uiSurface {
          id: surface
          y: row.hasUi ? bubble.height + 6 : 0
          width: row.width
          visible: row.hasUi
          used: row.uiUsed
          envelopes: row.ui
          foreground: root.foreground
          accent: root.accent
          background: root.background
          // A control click is a turn: the context is what the component's
          // action named, so a field the agent asked for is in the message.
          onAction: function (name, context) {
            // Not guarded by `busy`: the daemon refuses a second turn with a
            // notice, which is feedback. Swallowing the click is not.
            console.log("omikomorebi: a2ui action " + name + " " + JSON.stringify(context))
            root.lastAction = name
            actionTimer.restart()
            root.sendOnce("[ui] " + name + " " + JSON.stringify(context))
          }
        }

        Rectangle {
          id: bubble
          width: Math.min(row.width * 0.88, 340)
          height: label.implicitHeight + 16
          // A little air on the right for the transcript's scrollbar.
          x: row.mine ? row.width - width - 8 : 0
          radius: 8
          color: row.mine
            ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
            : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.07)
          border.width: 1
          border.color: row.mine
            ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.35)
            : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12)

          Text {
            id: label
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 8
            text: row.modelData ? String(row.modelData.text) : ""
            textFormat: row.mine ? Text.PlainText : Text.MarkdownText
            wrapMode: Text.WordWrap
            color: row.mine ? root.accent : root.foreground
            font.pixelSize: 11
            lineHeight: 1.15
          }
        }

        HoverHandler { id: rowHover }

        // Copy lives on the message it copies: one icon in the corner, shown
        // while the row is hovered (or just after a copy, showing ✓).
        Item {
          id: copyHit
          readonly property bool copied: root.copiedIndex === row.index
          width: 18
          height: 18
          // Beside the bubble, not inside it: over the text it would cover
          // the end of the first line on a long message.
          x: row.mine ? bubble.x - width - 4 : bubble.x + bubble.width + 4
          y: bubble.y + 4
          visible: (rowHover.hovered || copyHit.copied) && row.copyText !== ""
          opacity: 0.9

          Rectangle {
            anchors.fill: parent
            radius: 4
            color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.72)
            border.width: 1
            border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.18)
          }

          Canvas {
            id: copyGlyph
            anchors.centerIn: parent
            width: 12
            height: 12
            visible: !copyHit.copied
            onPaint: {
              var ctx = getContext("2d")
              ctx.clearRect(0, 0, width, height)
              ctx.strokeStyle = root.foreground
              ctx.lineWidth = 1.1
              // The back sheet first, then the front one filled with the panel
              // colour so the corner reads as two pages, not a box.
              ctx.strokeRect(4.2, 1.3, 6.2, 7.4)
              ctx.fillStyle = root.background
              ctx.fillRect(1.6, 3.6, 6.2, 7.4)
              ctx.strokeRect(1.6, 3.6, 6.2, 7.4)
            }
            Connections {
              target: root
              function onForegroundChanged() { copyGlyph.requestPaint() }
              function onBackgroundChanged() { copyGlyph.requestPaint() }
            }
          }

          Text {
            anchors.centerIn: parent
            visible: copyHit.copied
            text: "✓"
            color: root.accent
            font.pixelSize: 11
            font.bold: true
          }

          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.copyMessage(row.index, row.copyText)
          }
        }
      }

      Text {
        anchors.centerIn: parent
        visible: list.count === 0
        text: root.notice !== ""
          ? ""
          : (root.terminalAvailable
            ? "This agent runs in a terminal — use “terminal” above"
              + (root.terminalAgent !== "" ? " (" + root.terminalAgent + ")" : "")
            : "No messages yet — say hello.")
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
        font.pixelSize: 11
        width: parent.width - 24
        wrapMode: Text.WordWrap
        horizontalAlignment: Text.AlignHCenter
      }
    }

    // The answer actions: copy it, ask the last question again, or continue.
    // They sit above the input so the conversation keeps its full height.
    Row {
      id: actions
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.leftMargin: 12
      anchors.rightMargin: 12
      anchors.bottom: inputBar.top
      anchors.bottomMargin: 6
      height: 24
      spacing: 10

      IconAction {
        glyph: "again"
        hint: "Ask that again"
        on: root.lastUser !== "" && !root.sending
        onClicked: root.sendOnce(root.lastUser)
      }
      IconAction {
        glyph: "continue"
        hint: "Continue"
        on: root.lastAssistant !== "" && !root.sending
        onClicked: root.sendOnce("Go on.")
      }
      IconAction {
        glyph: "simpler"
        hint: "Explain it more simply"
        on: root.lastAssistant !== "" && !root.sending
        onClicked: root.sendOnce("Explain that more simply, in a few sentences.")
      }
    }

    // ----------------------------------------------------------------- input
    Rectangle {
      id: inputBar
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.bottom: parent.bottom
      anchors.margins: 12
      height: 34
      color: "transparent"

      TextField {
        id: input
        anchors.left: parent.left
        anchors.right: micBtn.visible ? micBtn.left
                                      : (stopBtn.visible ? stopBtn.left : sendBtn.left)
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        height: 30
        color: root.foreground
        font.pixelSize: 11
        selectByMouse: true
        padding: 8
        placeholderText: "Message " + root.sessionTitle
        placeholderTextColor: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.35)
        onAccepted: root.submit()
        background: Rectangle {
          radius: 6
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
          border.width: 1
          border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
        }
      }

      // Dictation: the same voxtype path as Omi's ear, straight into this
      // conversation. Hidden in Always listen (the ear already has the mic);
      // disabled while the agent works or listening is muted. Recording turns
      // it red and a second click ends the capture early.
      Rectangle {
        id: micBtn
        anchors.right: root.busy ? stopBtn.left : sendBtn.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        width: 34
        height: 30
        radius: 6
        visible: !root.alwaysListening
        enabled: !root.muted && (root.recording || !root.voiceBlocked)
        opacity: enabled ? 1 : 0.4
        color: root.recording
               ? Qt.rgba(0.97, 0.46, 0.56, 0.18)
               : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
        border.width: 1
        border.color: root.recording
                      ? "#f7768e"
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }

        Text {
          anchors.centerIn: parent
          text: "󰍬"
          font.family: Style.font.family
          font.pixelSize: Style.bar.iconFont
          color: root.recording ? "#f7768e" : root.foreground
        }

        // A breathing ring: the state is visible even when the activity line
        // is scrolled away.
        Rectangle {
          anchors.fill: parent
          radius: micBtn.radius
          color: "transparent"
          border.width: 2
          border.color: "#f7768e"
          visible: root.recording
          SequentialAnimation on opacity {
            running: root.recording
            loops: Animation.Infinite
            NumberAnimation { from: 0.6; to: 0.0; duration: 900 }
          }
        }

        HoverHandler { id: micHover }
        ToolTip.visible: micHover.hovered
        ToolTip.delay: 350
        ToolTip.text: root.recording
                      ? "Stop listening"
                      : root.muted ? "Listening is muted" : "Dictate a message"
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.recording ? root.voiceStopRequested()
                                    : root.voiceRequested()
        }
      }

      // Stop the running turn. OpenCode is interrupted through its own route;
      // a headless agent is killed. It only appears while the agent works.
      Rectangle {
        id: stopBtn
        anchors.right: sendBtn.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        width: 44
        height: 30
        radius: 6
        visible: root.busy
        color: Qt.rgba(0.97, 0.46, 0.56, 0.14)
        border.width: 1
        border.color: "#f7768e"
        Text {
          anchors.centerIn: parent
          text: "stop"
          color: "#f7768e"
          font.pixelSize: 10
        }
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.cancelRequested()
        }
      }

      Rectangle {
        id: sendBtn
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 56
        height: 30
        radius: 6
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
        border.width: 1
        border.color: root.accent
        Text {
          anchors.centerIn: parent
          text: "send"
          color: root.accent
          font.pixelSize: 11
        }
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.submit()
        }
      }
    }
  }
}
