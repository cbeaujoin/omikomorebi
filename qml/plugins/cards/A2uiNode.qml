import QtQuick
import QtQuick.Controls
import "A2uiEngine.js" as Engine

// One resolved A2UI component, drawn natively.
//
// Container children are created through a Loader (`source: "A2uiNode.qml"`)
// rather than by naming this component: QML refuses a component that
// instantiates itself directly ("A2uiNode is instantiated recursively"), and
// the URL indirection is the supported way to build a recursive tree.
//
// Values come from the engine's resolved bindings, so a `@path` field is live
// and a literal is a literal. Anything the adapter does not know how to draw
// (Tabs, Modal, Video, …) keeps its slot with a quiet placeholder instead of
// breaking the surface.
Item {
  id: root

  // Nodes are addressed by id: a node held in a `var` property is copied by
  // value when a delegate or inline component reads it (see A2uiEngine).
  property string nodeId: ""
  // The surface: it owns `revision`, `writeValue` and `dispatch`. Typed, not
  // `var`: a `Qt.binding` assigned to a var property is not kept live, and the
  // surface is the one property that must survive the loader hop.
  property QtObject host: null
  property int revision: 0
  property bool fillWidth: true

  readonly property var theme: ({ foreground: host ? host.foreground : "#cacccc",
                                  accent: host ? host.accent : "#9ece6a",
                                  background: host ? host.background : "#101010" })
  readonly property string kind: Engine.type(root.nodeId)
  readonly property bool ready: Engine.state(root.nodeId) === "resolved"


  implicitWidth: loader.item ? loader.item.implicitWidth : 0
  implicitHeight: loader.item ? loader.item.implicitHeight : 0
  width: root.fillWidth && parent ? parent.width : implicitWidth
  height: implicitHeight

  // A child node, loaded from this same file. `stretch` fills the container's
  // width (columns) instead of hugging the content (rows, button labels).
  component Child: Loader {
    id: childLoader
    property string childId: ""
    property var childHost: null
    property int childRevision: 0
    property bool stretch: true
    // No explicit height: a Loader with one *resizes its item* to it, which
    // would override the node's own `height: implicitHeight` and freeze the
    // wrapper at whatever height the placeholder had. Size follows the item's
    // implicit size, which is what a Loader adopts by default.
    source: "A2uiNode.qml"
    onLoaded: {
      item.nodeId = childLoader.childId
      item.host = childLoader.childHost
      item.revision = childLoader.childRevision
      item.fillWidth = childLoader.stretch
    }
    // The loader is created before its properties settle, so keep the item in
    // step afterwards. (`Qt.binding` here cannot be used for `host`; see above.)
    onChildIdChanged: if (item) item.nodeId = childId
    onChildHostChanged: if (item) item.host = childHost
    onChildRevisionChanged: if (item) item.revision = childRevision
    onStretchChanged: if (item) item.fillWidth = stretch
  }

  Loader {
    id: loader
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.top: parent.top
    // The dependencies are read at the call site (`root.ready`, `root.kind`):
    // a binding that only reads them inside a helper is not re-evaluated when
    // the node arrives a turn after the Loader was created.
    sourceComponent: root.ready ? root.componentFor(root.kind) : placeholderComp
  }

  function componentFor(kind) {
    switch (kind) {
      case "Column": return columnComp
      case "List": return listComp
      case "Row": return rowComp
      case "Card": return cardComp
      case "Text": return textComp
      case "Button": return buttonComp
      case "TextField": return textFieldComp
      case "CheckBox": return checkBoxComp
      case "Slider": return sliderComp
      case "ChoicePicker": return choicePickerComp
      case "Divider": return dividerComp
      case "Image": return imageComp
      case "Icon": return iconComp
      default: return placeholderComp
    }
  }
  // ------------------------------------------------------------ containers

  // Laid out by hand, not by a Column: children arrive through Loaders, so a
  // child's height is 0 when it is created and real a turn later. A positioner
  // keeps the positions from its first pass, and the delegates' `index` is not
  // reliable in a binding evaluated at creation — so one function positions
  // them, and it runs again whenever a child settles.
  Component {
    id: columnComp
    Item {
      id: stack
      readonly property int gap: 6
      function relayout() {
        var y = 0
        for (var i = 0; i < children.length; i++) {
          children[i].y = y
          y += children[i].height + gap
        }
        implicitHeight = y > 0 ? y - gap : 0
      }
      Component.onCompleted: Qt.callLater(relayout)
      onChildrenChanged: Qt.callLater(relayout)
      Repeater {
        model: Engine.children(root.nodeId)
        delegate: Child {
          width: stack.width
          childId: modelData
          childHost: root.host
          childRevision: root.revision
          onHeightChanged: Qt.callLater(stack.relayout)
          onWidthChanged: Qt.callLater(stack.relayout)
        }
      }
    }
  }

  Component {
    id: rowComp
    Item {
      id: rowStack
      readonly property int gap: 8
      function relayout() {
        var x = 0
        var tallest = 0
        for (var i = 0; i < children.length; i++) {
          children[i].x = x
          x += children[i].width + gap
          tallest = Math.max(tallest, children[i].height)
        }
        implicitWidth = x > 0 ? x - gap : 0
        implicitHeight = tallest
      }
      Component.onCompleted: Qt.callLater(relayout)
      onChildrenChanged: Qt.callLater(relayout)
      Repeater {
        model: Engine.children(root.nodeId)
        delegate: Child {
          stretch: false
          childId: modelData
          childHost: root.host
          childRevision: root.revision
          onHeightChanged: Qt.callLater(rowStack.relayout)
          onWidthChanged: Qt.callLater(rowStack.relayout)
        }
      }
    }
  }

  Component {
    id: listComp
    Loader {
      readonly property bool horizontal:
        String(Engine.read(root.nodeId, "direction", "")) === "horizontal"
      sourceComponent: horizontal ? rowComp : columnComp
    }
  }

  Component {
    id: cardComp
    Rectangle {
      id: card
      radius: 10
      color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                     root.theme.foreground.b, 0.05)
      border.width: 1
      border.color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                            root.theme.foreground.b, 0.14)
      implicitHeight: inner.height + 20
      Child {
        id: inner
        x: 10
        y: 10
        width: card.width - 20
        childId: Engine.child(root.nodeId)
        childHost: root.host
        childRevision: root.revision
      }
    }
  }

  // ----------------------------------------------------------------- text

  Component {
    id: textComp
    Text {
      readonly property string variant: String(Engine.read(root.nodeId, "variant", "body"))
      text: Engine.read(root.nodeId, "text")
      width: parent ? parent.width : implicitWidth
      wrapMode: Text.WordWrap
      color: variant === "caption" || variant === "hint"
        ? Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                  root.theme.foreground.b, 0.55)
        : root.theme.foreground
      font.pixelSize: variant === "h1" ? 16 : variant === "h2" ? 14
        : variant === "h3" ? 12 : variant === "caption" ? 9 : 11
      font.bold: variant === "h1" || variant === "h2" || variant === "h3"
      lineHeight: 1.2
    }
  }

  // -------------------------------------------------------------- controls

  Component {
    id: buttonComp
    Rectangle {
      id: button
      readonly property bool primary: String(Engine.read(root.nodeId, "variant", "")) === "primary"
      // The control that answered this surface keeps a solid accent, so the
      // card reads as "you chose this" rather than just fading out.
      readonly property bool chosen: !!root.host && root.host.chosenId === root.nodeId
      implicitHeight: label.height + 14
      width: parent ? parent.width : implicitWidth
      radius: 7
      color: Qt.rgba(root.theme.accent.r, root.theme.accent.g, root.theme.accent.b,
                     chosen ? 0.32 : primary ? 0.18 : 0.07)
      border.width: chosen ? 2 : 1
      border.color: Qt.rgba(root.theme.accent.r, root.theme.accent.g, root.theme.accent.b,
                            chosen ? 0.8 : primary ? 0.45 : 0.22)
      Child {
        id: label
        stretch: false
        x: (button.width - width) / 2
        y: (button.height - height) / 2
        childId: Engine.child(root.nodeId)
        childHost: root.host
        childRevision: root.revision
      }
      MouseArea {
        anchors.fill: parent
        cursorShape: root.host && root.host.inert ? Qt.ArrowCursor : Qt.PointingHandCursor
        onClicked: {
          // A click that cannot reach the surface is a bug, not a no-op: say so
          // once in the shell log instead of swallowing it.
          if (!root.host) {
            console.log("omikomorebi: a2ui click without a surface (" + root.nodeId + ")")
            return
          }
          if (!root.host.dispatch(root.nodeId)) {
            console.log("omikomorebi: a2ui click did not dispatch (" + root.nodeId + ")")
          }
        }
      }
    }
  }

  Component {
    id: textFieldComp
    Column {
      id: field
      spacing: 3
      width: parent ? parent.width : implicitWidth
      Text {
        width: parent.width
        visible: Engine.has(root.nodeId, "label")
        text: Engine.read(root.nodeId, "label")
        color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                       root.theme.foreground.b, 0.6)
        font.pixelSize: 9
      }
      Rectangle {
        width: parent.width
        height: 28
        radius: 6
        color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                       root.theme.foreground.b, 0.06)
        border.width: 1
        border.color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                              root.theme.foreground.b, 0.2)
        TextInput {
          id: input
          anchors.fill: parent
          anchors.leftMargin: 8
          anchors.rightMargin: 8
          verticalAlignment: TextInput.AlignVCenter
          color: root.theme.foreground
          selectionColor: Qt.rgba(root.theme.accent.r, root.theme.accent.g,
                                  root.theme.accent.b, 0.35)
          selectedTextColor: root.theme.foreground
          font.pixelSize: 11
          clip: true
          // A binding here would fight the cursor: set once, then the user owns
          // the text until the surface is rebuilt.
          Component.onCompleted: text = String(Engine.read(root.nodeId, "value", ""))
          Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: input.text === "" && Engine.has(root.nodeId, "placeholder")
            text: Engine.read(root.nodeId, "placeholder")
            color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                           root.theme.foreground.b, 0.35)
            font.pixelSize: 11
          }
          onTextEdited: if (root.host) root.host.writeValue(root.nodeId, "value", text)
        }
      }
    }
  }

  Component {
    id: checkBoxComp
    Item {
      id: check
      readonly property bool on: Engine.read(root.nodeId, "value", false) === true
      implicitHeight: Math.max(18, checkLabel.height)
      width: parent ? parent.width : implicitWidth
      Rectangle {
        id: box
        width: 15
        height: 15
        y: (check.height - height) / 2
        radius: 4
        color: check.on ? Qt.rgba(root.theme.accent.r, root.theme.accent.g,
                                  root.theme.accent.b, 0.3)
                        : Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                                  root.theme.foreground.b, 0.06)
        border.width: 1
        border.color: check.on ? root.theme.accent
                               : Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                                         root.theme.foreground.b, 0.25)
        Text {
          anchors.centerIn: parent
          visible: check.on
          text: "✓"
          color: root.theme.accent
          font.pixelSize: 11
          font.bold: true
        }
      }
      Text {
        id: checkLabel
        x: 22
        width: parent.width - 22
        text: Engine.read(root.nodeId, "label")
        wrapMode: Text.WordWrap
        color: root.theme.foreground
        font.pixelSize: 11
      }
      MouseArea {
        anchors.fill: parent
        cursorShape: root.host && root.host.inert ? Qt.ArrowCursor : Qt.PointingHandCursor
        onClicked: if (root.host) root.host.writeValue(root.nodeId, "value", !check.on)
      }
    }
  }

  Component {
    id: sliderComp
    Column {
      spacing: 2
      width: parent ? parent.width : implicitWidth
      Row {
        width: parent.width
        Text {
          width: parent.width - valueText.width
          text: Engine.read(root.nodeId, "label")
          color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                         root.theme.foreground.b, 0.7)
          font.pixelSize: 10
        }
        Text {
          id: valueText
          text: String(Math.round(slider.value * 100) / 100)
          color: root.theme.accent
          font.pixelSize: 10
        }
      }
      Slider {
        id: slider
        width: parent.width
        from: Number(Engine.read(root.nodeId, "min", 0))
        to: Number(Engine.read(root.nodeId, "max", 100))
        stepSize: Engine.has(root.nodeId, "steps")
          ? Math.max(0.01, (to - from) / Number(Engine.read(root.nodeId, "steps", 10))) : 0
        Component.onCompleted: value = Number(Engine.read(root.nodeId, "value", 0))
        onMoved: if (root.host) root.host.writeValue(root.nodeId, "value", value)
      }
    }
  }

  Component {
    id: choicePickerComp
    Column {
      spacing: 4
      width: parent ? parent.width : implicitWidth
      Text {
        width: parent.width
        visible: Engine.has(root.nodeId, "label")
        text: Engine.read(root.nodeId, "label")
        color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                       root.theme.foreground.b, 0.6)
        font.pixelSize: 9
      }
      Flow {
        width: parent.width
        spacing: 6
        Repeater {
          model: Engine.read(root.nodeId, "options", [])
          delegate: Rectangle {
            id: chip
            readonly property bool active:
              String(modelData.value) === String(Engine.read(root.nodeId, "value", ""))
            width: chipLabel.implicitWidth + 16
            height: 22
            radius: 11
            color: Qt.rgba(root.theme.accent.r, root.theme.accent.g, root.theme.accent.b,
                           chip.active ? 0.28 : 0.06)
            border.width: 1
            border.color: Qt.rgba(root.theme.accent.r, root.theme.accent.g, root.theme.accent.b,
                                  chip.active ? 0.6 : 0.2)
            Text {
              id: chipLabel
              anchors.centerIn: parent
              text: String(modelData.label !== undefined ? modelData.label : modelData.value)
              color: chip.active ? root.theme.accent : root.theme.foreground
              font.pixelSize: 10
            }
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: if (root.host) root.host.writeValue(root.nodeId, "value", modelData.value)
            }
          }
        }
      }
    }
  }

  // --------------------------------------------------------------- static

  Component {
    id: dividerComp
    Rectangle {
      readonly property bool vertical: String(Engine.read(root.nodeId, "axis", "")) === "vertical"
      width: parent ? parent.width : implicitWidth
      height: vertical ? 20 : 1
      color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                     root.theme.foreground.b, 0.15)
    }
  }

  Component {
    id: imageComp
    Image {
      id: picture
      width: parent ? parent.width : implicitWidth
      height: sourceSize.width > 0
        ? Math.min(220, width * sourceSize.height / sourceSize.width) : 0
      source: Engine.read(root.nodeId, "url")
      fillMode: Image.PreserveAspectFit
      asynchronous: true
      smooth: true
      Accessible.name: Engine.read(root.nodeId, "description")
    }
  }

  Component {
    id: iconComp
    Text {
      text: Engine.read(root.nodeId, "name")
      color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                     root.theme.foreground.b, 0.75)
      font.pixelSize: 12
    }
  }

  Component {
    id: placeholderComp
    Text {
      width: parent ? parent.width : implicitWidth
      text: Engine.type(root.nodeId) === "" ? "…" : "[" + Engine.type(root.nodeId) + "]"
      color: Qt.rgba(root.theme.foreground.r, root.theme.foreground.g,
                     root.theme.foreground.b, 0.3)
      font.pixelSize: 9
      font.italic: true
    }
  }
}
