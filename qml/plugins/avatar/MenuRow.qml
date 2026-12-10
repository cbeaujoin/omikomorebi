pragma ComponentBehavior: Bound

import QtQuick
import qs.Commons as Commons

// One row of Omi's right-click menu.
//
// An inactive row is dimmed and ignores the pointer: while Omi sleeps the two
// mute rows are held by the sleep itself, so they are shown but not clickable.
// (`active`, not `enabled`, so it does not shadow QQuickItem's own flag.)
Item {
  id: root

  property string label: ""
  property string hint: ""
  property bool active: true
  property color foreground: "#cacccc"
  property color accent: "#9ece6a"
  signal picked()

  width: parent ? parent.width : 0
  height: 30

  Rectangle {
    anchors.fill: parent
    radius: 6
    color: root.active && hover.hovered
      ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.18)
      : "transparent"
  }

  Text {
    id: labelText
    anchors.left: parent.left
    anchors.leftMargin: 10
    anchors.verticalCenter: parent.verticalCenter
    // Keep clear of the hint: a wide label elides instead of colliding with
    // the right-side tag.
    width: parent.width - 20 - hintText.width - (hintText.text === "" ? 0 : 8)
    elide: Text.ElideRight
    text: root.label
    color: root.active ? root.foreground
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
    font.family: Commons.Style.fontFamily
    font.pixelSize: Commons.Style.fontPx(12 / 12)
  }

  Text {
    id: hintText
    anchors.right: parent.right
    anchors.rightMargin: 10
    anchors.verticalCenter: parent.verticalCenter
    text: root.hint
    color: root.active
      ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5)
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.2)
    font.family: Commons.Style.fontFamily
    font.pixelSize: Commons.Style.fontPx(10 / 12)
  }

  HoverHandler {
    id: hover
    enabled: root.active
  }

  Rectangle {
    anchors.fill: parent
    radius: 6
    color: "transparent"
    border.width: 2
    border.color: root.accent
    visible: root.activeFocus
  }

  // A menu row is a control: Tab reaches it, Return/Enter/Space picks it,
  // and a screen reader reads its label and its shortcut.
  activeFocusOnTab: root.active
  Keys.onReturnPressed: root.picked()
  Keys.onEnterPressed: root.picked()
  Keys.onSpacePressed: root.picked()
  Accessible.role: Accessible.Button
  Accessible.name: root.label
  Accessible.description: root.hint
  Accessible.onPressAction: root.picked()

  MouseArea {
    anchors.fill: parent
    enabled: root.active
    cursorShape: root.active ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: root.picked()
  }
}
