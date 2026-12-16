pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import qs.Commons as Commons
import "ChatText.js" as ChatText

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
  // The daemon's state and listening mute: they drive the dictation button
  // and the activity line (listening / transcribing / agent working).
  property string daemonState: ""
  property bool muted: false
  // Always listen owns the microphone already, so the dictation button has
  // nothing to add there; it stays for "off" and for the wake word (talking
  // without saying the name).
  property bool alwaysListening: false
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

  // Omarchy's native make-* skills, once Omarchy has linked them. The starters
  // are a read-only view of those links: no link, no offer. The text names the
  // skill instead of copying its prompt, so it cannot drift from Omarchy's.
  property var skills: []
  readonly property var starterWanted: [
    { id: "omarchy-make-theme", label: "Make a theme",
      text: "Use the omarchy-make-theme skill: make me a new theme." },
    { id: "omarchy-make-plugin", label: "Make a plugin",
      text: "Use the omarchy-make-plugin skill: make me a new plugin." },
    { id: "omarchy-make-app", label: "Make an app",
      text: "Use the omarchy-make-app skill: make me a new app." },
    { id: "omarchy-make-game", label: "Make a game",
      text: "Use the omarchy-make-game skill: make me a new game." }
  ]
  readonly property var starters: {
    const linked = {}
    for (let i = 0; i < root.skills.length; i++) {
      const row = root.skills[i]
      if (row && row.linked) linked[row.id] = true
    }
    return root.starterWanted.filter((s) => linked[s.id] === true)
  }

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
      if (text === "") continue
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
  // The last text a send took, so a refused turn can put it back.
  property string lastDraft: ""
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
    // Your own question always brings the end back.
    root.followEnd = true
    sendGuard.restart()
    root.send(text)
  }
  readonly property bool recording: root.active && root.daemonState === "listening"
  // Listening itself is not a blocked state: the microphone button doubles as
  // "stop", so it stays live while its own capture runs.
  readonly property bool voiceBlocked:
    root.busy || root.daemonState === "transcribing" ||
    root.daemonState === "thinking" || root.daemonState === "speaking"
  readonly property string activity: {
    if (root.notice !== "") return ""
    if (root.daemonState === "listening") return "listening…"
    if (root.daemonState === "transcribing") return "transcribing…"
    if (root.daemonState === "thinking" || root.busy) return "the agent is working…"
    return ""
  }

  function submit() {
    const text = input.text.trim()
    if (text === "" || root.sending) return
    root.lastDraft = text
    input.text = ""
    root.sendOnce(text)
  }

  function scrollToEnd() {
    if (root.messages.length > 0) list.positionViewAtEnd()
  }

  // Follow the newest message only while the reader is at the end. The model
  // is a fresh array on every poll (a reset), and the delegates size
  // themselves after they are laid out (Markdown wraps once the width is
  // known), so one positionViewAtEnd() landed short of the end: the chat
  // opened with the last reply cut. Scrolling up to read back was undone by
  // the next poll. Now the view re-pins while it follows, and a reader who
  // scrolled up keeps the message they were on.
  property bool followEnd: true
  property int readIndex: -1

  function noteReadPosition() {
    root.followEnd = list.atYEnd
      || list.contentY + list.height >= list.originY + list.contentHeight - 24
    if (root.followEnd) {
      root.readIndex = -1
      return
    }
    // The message at the top of the view (the spacing between rows is not
    // a row, so look a few pixels lower too).
    let index = list.indexAt(12, list.contentY + 1)
    if (index < 0) index = list.indexAt(12, list.contentY + 8)
    root.readIndex = index
  }

  function keepPlace() {
    if (root.followEnd) root.scrollToEnd()
    else if (root.readIndex >= 0)
      list.positionViewAtIndex(Math.min(root.readIndex, list.count - 1),
                               ListView.Beginning)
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
    Qt.callLater(root.keepPlace)
  }
  onNoticeChanged: {
    // A refused send (the agent is already working, no agent at all)
    // answers with a notice and no chat change: without this the guard
    // stays on for 30 s, Enter and Send do nothing, and the draft is lost.
    if (root.notice === "" || !root.sending) return
    root.sending = false
    if (input.text === "") input.text = root.lastDraft
  }
  // Esc stops a live turn and leaves the chat open; with nothing running it
  // keeps its old meaning and the card's host closes the panel (the event
  // is not accepted then).
  Keys.onEscapePressed: function (event) {
    if (root.cancelIfLive()) {
      event.accepted = true
      return
    }
    // Nothing is running: a key handler accepts its event by default, so
    // this has to be handed back for the card's host to close the panel.
    event.accepted = false
  }
  // Stop the turn from the stop button, Escape or Omi's mouth. The daemon's
  // `busy` can lag the interrupt, so the send guard is dropped here: the
  // next message is not blocked by the card's own 30 s timer. Returns
  // whether a turn was live.
  function cancelIfLive() {
    if (!(root.sending || root.busy)) return false
    root.sending = false
    root.cancelRequested()
    return true
  }
  onActiveChanged: {
    if (!active) return
    // Opening the chat shows the newest message, wherever it was left.
    root.followEnd = true
    Qt.callLater(root.scrollToEnd)
    Qt.callLater(function () { input.forceActiveFocus() })
  }
  onMessagesChanged: Qt.callLater(root.keepPlace)

  // The shared glyph control, themed for this panel once. `IconAction.qml`
  // carries the drawing; every usage here just names a glyph.
  component Action: IconAction {
    ink: root.foreground
    accent: root.accent
    background: root.background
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
    // A small action is a control too: Tab reaches it, Return/Enter/Space
    // presses it, and a screen reader reads its label.
    activeFocusOnTab: button.on
    Keys.onReturnPressed: button.clicked()
    Keys.onEnterPressed: button.clicked()
    Keys.onSpacePressed: button.clicked()
    Accessible.role: Accessible.Button
    Accessible.name: button.label
    Accessible.onPressAction: button.clicked()

    Text {
      id: textItem
      anchors.centerIn: parent
      text: button.label
      color: button.on ? button.ink
                       : Qt.rgba(button.ink.r, button.ink.g, button.ink.b, 0.28)
      font.family: root.fontFamily
      font.pixelSize: root.fontPx(9)
    }
    MouseArea {
      anchors.fill: parent
      enabled: button.on
      cursorShape: Qt.PointingHandCursor
      onClicked: button.clicked()
    }
    Rectangle {
      anchors.fill: parent
      radius: button.radius
      color: "transparent"
      border.width: 2
      border.color: root.accent
      visible: button.activeFocus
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
        // The title comes from the agent (OpenCode names its sessions):
        // AutoText would render an <img> in it, and fetch it.
        textFormat: Text.PlainText
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(13)
        font.bold: true
        elide: Text.ElideRight
      }

      Row {
        id: headActions
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6

        Action {
          glyph: "new"
          hint: "New session"
          onClicked: root.resetRequested()
        }
        Action {
          glyph: "open"
          hint: "Open in opencode"
          on: root.canOpen
          visible: root.canOpen
          onClicked: root.openRequested()
        }
        Action {
          // Only when the panel cannot drive the chosen agent. Omarchy's
          // launcher takes no prompt on stdin and pre-approves whatever it is
          // given, so the draft goes to the clipboard (the daemon writes it
          // through stdin) and the session opens empty for the user to paste
          // it into. The hint says so before the clipboard changes.
          glyph: "terminal"
          hint: String(input.text || "").trim() === ""
            ? "Open a terminal"
            : "Copy draft and open terminal"
          visible: root.terminalAvailable
          onClicked: root.terminalRequested(input.text)
        }
        Action {
          glyph: root.poppedOut ? "dock" : "float"
          hint: root.poppedOut ? "Dock to the panel" : "Float in its own window"
          onClicked: root.poppedOut ? root.dockRequested() : root.popoutRequested()
        }
        Action {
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
      textFormat: Text.PlainText
      color: root.notice !== "" ? root.urgent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
      font.family: root.fontFamily
      font.pixelSize: root.fontPx(10)
      wrapMode: Text.WordWrap
    }

    // Pending permission requests: OpenCode (or a headless Claude turn) is
    // waiting for Allow or Deny before it can continue. They sit above the transcript, so the answer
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
          color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.10)
          border.width: 1
          border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.55)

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
              // The agent writes these: AutoText would fetch an <img> in a
              // command line before the user has said allow or deny.
              textFormat: Text.PlainText
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(10)
              font.bold: true
              wrapMode: Text.WordWrap
            }
            Text {
              width: parent.width
              visible: text !== ""
              text: String(permissionCard.modelData.detail || "")
              textFormat: Text.PlainText
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.65)
              // A command line stays monospace, whatever the shell font.
              font.family: "monospace"
              font.pixelSize: root.fontPx(9)
              wrapMode: Text.WrapAnywhere
              // Every argument is in the detail; the card shows as much of it
              // as fits, and the daemon names what it had to leave out.
              maximumLineCount: 5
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

            // "always" is not a switch on the ask-before-acting setting: the
            // agent stores the rule in its own workspace, so it lasts for this
            // conversation's folder and nowhere else. It pins the tool's
            // target (a command, a file, a page), never the whole tool.
            Text {
              width: parent.width
              text: permissionCard.modelData.scope
                ? "always allows " + String(permissionCard.modelData.scope)
                  + ", saved for this workspace"
                : "always saves this rule for this workspace"
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
              font.family: root.fontFamily
              font.pixelSize: root.fontPx(9)
              wrapMode: Text.WordWrap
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
      // A drag, a flick or the wheel decides whether we follow the end; the
      // content settling (or the window resizing) re-pins while we do.
      onMovementEnded: root.noteReadPosition()
      onContentHeightChanged: if (root.followEnd && !list.moving) Qt.callLater(root.scrollToEnd)
      onHeightChanged: if (root.followEnd && !list.moving) Qt.callLater(root.scrollToEnd)
      // The transcript is the one part of the panel that can be long: a thin
      // bar says how much is below without a border around it.
      ScrollBar.vertical: ScrollBar {
        id: chatScroll
        policy: ScrollBar.AsNeeded
        width: 6
        onPressedChanged: if (!pressed) root.noteReadPosition()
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
        readonly property string copyText: modelData ? String(modelData.text || "") : ""
        height: bubble.height + 4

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
            // The user's own words and an agent's error (the daemon marks it
            // `plain`) are shown as written. The agent's Markdown is turned
            // into themed rich text by ChatText.js (code, tables, links in the
            // accent; nothing it writes is ever fetched or run as markup).
            readonly property bool plain: row.mine || !!(row.modelData && row.modelData.plain)
            text: !row.modelData ? ""
              : (label.plain ? String(row.modelData.text)
                             : ChatText.toRichText(row.modelData.text, {
                                 foreground: root.foreground.toString(),
                                 background: root.background.toString(),
                                 accent: root.accent.toString()
                               }))
            textFormat: label.plain ? Text.PlainText : Text.RichText
            wrapMode: Text.WordWrap
            color: row.mine ? root.accent : root.foreground
            font.family: root.fontFamily
            font.pixelSize: root.fontPx(11)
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
            font.family: root.fontFamily
            font.pixelSize: root.fontPx(11)
            font.bold: true
          }

          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.copyMessage(row.index, row.copyText)
          }
        }
      }

      Column {
        anchors.centerIn: parent
        visible: list.count === 0
        spacing: 10
        width: parent.width - 24

        Text {
          width: parent.width
          text: root.notice !== ""
            ? ""
            : (root.terminalAvailable
              ? "This agent runs in a terminal — use “terminal” above"
                + (root.terminalAgent !== "" ? " (" + root.terminalAgent + ")" : "")
              : "No messages yet — say hello.")
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(11)
          wrapMode: Text.WordWrap
          horizontalAlignment: Text.AlignHCenter
        }

        Flow {
          width: parent.width
          spacing: 6
          layoutDirection: Qt.LeftToRight
          visible: root.notice === "" && !root.terminalAvailable
          Repeater {
            model: root.starters
            delegate: Rectangle {
              id: chipRow
              required property var modelData
              width: chip.implicitWidth + 18
              height: 24
              radius: 6
              color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b,
                             chipArea.containsMouse ? 0.22 : 0.1)
              Text {
                id: chip
                anchors.centerIn: parent
                text: chipRow.modelData.label
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: root.fontPx(10)
              }
              MouseArea {
                id: chipArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.send(chipRow.modelData.text)
              }
            }
          }
        }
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

      Action {
        glyph: "again"
        hint: "Ask that again"
        on: root.lastUser !== "" && !root.sending
        onClicked: root.sendOnce(root.lastUser)
      }
      Action {
        glyph: "continue"
        hint: "Continue"
        on: root.lastAssistant !== "" && !root.sending
        onClicked: root.sendOnce("Go on.")
      }
      Action {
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
        font.family: root.fontFamily
        font.pixelSize: root.fontPx(11)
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
        function click() {
          root.recording ? root.voiceStopRequested() : root.voiceRequested()
        }
        activeFocusOnTab: enabled
        Keys.onReturnPressed: click()
        Keys.onEnterPressed: click()
        Keys.onSpacePressed: click()
        Accessible.role: Accessible.Button
        Accessible.name: root.recording ? "Stop listening"
          : (root.muted ? "Listening is muted" : "Dictate a message")
        Accessible.onPressAction: click()
        color: root.recording
               ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.18)
               : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
        border.width: 1
        border.color: root.recording
                      ? root.urgent
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }

        Text {
          anchors.centerIn: parent
          text: "󰍬"
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.bar.iconFont
          color: root.recording ? root.urgent : root.foreground
        }

        // A breathing ring: the state is visible even when the activity line
        // is scrolled away.
        Rectangle {
          anchors.fill: parent
          radius: micBtn.radius
          color: "transparent"
          border.width: 2
          border.color: root.urgent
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
          onClicked: micBtn.click()
        }
        Rectangle {
          anchors.fill: parent
          radius: micBtn.radius
          color: "transparent"
          border.width: 2
          border.color: root.accent
          visible: micBtn.activeFocus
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
        activeFocusOnTab: root.busy
        Keys.onReturnPressed: root.cancelIfLive()
        Keys.onEnterPressed: root.cancelIfLive()
        Keys.onSpacePressed: root.cancelIfLive()
        Accessible.role: Accessible.Button
        Accessible.name: "Stop the turn"
        Accessible.onPressAction: root.cancelIfLive()
        color: Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.14)
        border.width: 1
        border.color: root.urgent
        Text {
          anchors.centerIn: parent
          text: "stop"
          color: root.urgent
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(10)
        }
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.cancelIfLive()
        }
        Rectangle {
          anchors.fill: parent
          radius: stopBtn.radius
          color: "transparent"
          border.width: 2
          border.color: root.accent
          visible: stopBtn.activeFocus
        }
      }

      Rectangle {
        id: sendBtn
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 56
        height: 30
        radius: 6
        activeFocusOnTab: true
        Keys.onReturnPressed: root.submit()
        Keys.onEnterPressed: root.submit()
        Keys.onSpacePressed: root.submit()
        Accessible.role: Accessible.Button
        Accessible.name: "Send"
        Accessible.onPressAction: root.submit()
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
        border.width: 1
        border.color: root.accent
        Text {
          anchors.centerIn: parent
          text: "send"
          color: root.accent
          font.family: root.fontFamily
          font.pixelSize: root.fontPx(11)
        }
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.submit()
        }
        Rectangle {
          anchors.fill: parent
          radius: sendBtn.radius
          color: "transparent"
          border.width: 2
          border.color: root.accent
          visible: sendBtn.activeFocus
        }
      }
    }
  }
}
