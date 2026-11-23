import QtQuick
import "../../../vendor/a2ui/a2ui.js" as Core
import "A2uiEngine.js" as Engine

// One agent-composed surface, drawn with the chat panel's own widgets.
//
// The protocol, validation, data binding and template expansion are the real
// A2UI core (vendor/a2ui); this file and A2uiNode are the adapter — a small
// native renderer, which is the part A2UI does not ship for Qt.
//
// The tree is resolved once, then redrawn on demand: the chat has no streaming
// updates to a surface, so only the user's own edits (a field, a checkbox, a
// slider) bump `revision`. Actions go back to the daemon as a turn.
Item {
  id: root

  // The `ui` array from the agent's answer envelope. Empty draws nothing, so
  // the markdown body stays the whole message.
  property var envelopes: []
  property color foreground: "#cacccc"
  property color accent: "#9ece6a"
  property color background: "#101010"
  // Bumped after a local edit; the nodes read their values through it.
  property int revision: 0
  // An answered surface is a record of a choice, not a control: the transcript
  // says whether it was answered before (a `[ui]` turn follows it), and a press
  // here answers it for the rest of the panel's life. Either way the controls
  // stop accepting input, and the one that was used stays highlighted.
  property bool used: false
  property bool answered: false
  property string chosenId: ""
  readonly property bool inert: used || answered
  property var model: ({ rootId: "", error: "" })

  readonly property bool hasEnvelopes: envelopes !== undefined && envelopes !== null
    && envelopes.length !== undefined && envelopes.length > 0
  readonly property bool ok: String(model.rootId || "") !== ""
  readonly property string failure: ok ? "" : String(model.error || "")

  enabled: !inert
  opacity: inert ? 0.85 : 1

  implicitWidth: layout.implicitWidth
  // The Column positions a child whose height arrives a turn later (the node
  // itself is a Loader); its cached implicitHeight can lag that change while
  // childrenRect follows it, so the surface measures the children.
  implicitHeight: layout.childrenRect.height
  height: implicitHeight
  visible: hasEnvelopes

  signal action(string name, var context)

  Component.onCompleted: {
    // The script bundle is a QML import; the engine takes it from here so the
    // rest of the adapter is ordinary, testable JavaScript.
    Engine.attach(Core.A2UI)
    build()
  }
  onEnvelopesChanged: build()

  function build() {
    // A binding can arrive before this component's onCompleted hands the engine
    // its core; that first build is simply skipped and repeated below.
    if (!Engine.attached()) return
    // Read the array itself, not the cached `hasEnvelopes` binding: a signal
    // handler can run before dependent bindings are re-evaluated.
    var list = envelopes || []
    if (list.length === 0) {
      model = { rootId: "", error: "" }
      return
    }
    var built = Engine.build(list, function (payload) {
      root.action(String((payload && payload.name) || ""),
                  (payload && payload.context) || ({}))
    })
    if (built.error !== "") {
      console.log("omikomorebi: a2ui " + built.error)
    }
    model = { rootId: built.rootId, error: built.error }
    revision++
  }

  function writeValue(nodeId, key, value) {
    if (Engine.write(nodeId, key, value)) revision++
  }

  function dispatch(nodeId) {
    // An answered card is a record, not a control: pressing again would only
    // repeat a turn the agent has already handled.
    if (inert) return false
    var ok = Engine.dispatch(nodeId)
    if (ok) {
      root.chosenId = nodeId
      root.answered = true
      revision++
    }
    return ok
  }

  Column {
    id: layout
    width: root.width
    spacing: 6

    A2uiNode {
      nodeId: root.model.rootId
      revision: root.revision
      host: root
      fillWidth: true
      width: layout.width
    }

    Text {
      width: parent.width
      visible: root.failure !== ""
      wrapMode: Text.WordWrap
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
      font.pixelSize: 9
      text: "This answer's controls could not be drawn."
    }
  }
}
