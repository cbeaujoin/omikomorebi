pragma ComponentBehavior: Bound

// Omi's right-click menu: the rows Omi knows, in a small card beside Omi's
// box.
//
// A pure view: the rows arrive through `model` (a list of {label, hint,
// action, enabled}) and a pick is reported back through the `picked` signal;
// which rows exist and what they do is decided by the overlay.
//
// The window itself is full-screen (the proven omarchy-shell keyboard-panel
// pattern): the visible card is positioned inside it, and a dismissal
// MouseArea covers the rest of the screen. A PanelWindow has no
// keyboard-focus-loss signal to watch, so "focus went elsewhere" is
// observed the way the shell does — any click the card didn't swallow
// closes the menu. Consequences accepted: clicking Omi again while the menu
// is open closes it (the click lands on the dismissal area, above Omi's own
// surface), and a middle-click on Omi while it is open closes the menu
// instead of toggling the listening mute.
//
// Single output, like the rest of the plugin: one window on Omi's screen.

import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
  id: root

  property bool open: false
  property bool hostOpen: false
  property bool vanished: false
  // Omi's box in global screen pixels (the card is screen-relative),
  // and the screen it sits on.
  property var screenInfo: null
  property real omiX: 0
  property real omiY: 0
  property int omiSize: 240
  property var model: []
  property color foreground: "#cacccc"
  property color accent: "#9ece6a"
  property color background: "#1a1b26"

  // One picked row: the row's `action`.
  signal picked(string action)
  // A click anywhere outside the card.
  signal dismissRequested()

  visible: root.open && root.hostOpen && !root.vanished
  screen: root.screenInfo
  color: "transparent"
  WlrLayershell.namespace: "omikomorebi-menu"
  WlrLayershell.layer: WlrLayer.Overlay
  exclusionMode: ExclusionMode.Ignore
  // Full-screen layer-shell: the card below is positioned inside, and the
  // dismissal area catches everything else.
  anchors {
    top: true
    bottom: true
    left: true
    right: true
  }

  // The clickable region is the whole screen, so the dismissal area really
  // gets the click no matter where the pointer is.
  readonly property int _screenW:
    screenInfo && screenInfo.width > 0 ? screenInfo.width : 1920
  readonly property int _screenH:
    screenInfo && screenInfo.height > 0 ? screenInfo.height : 1080
  mask: Region {
    width: root._screenW
    height: root._screenH
  }

  readonly property int menuWidth: 200
  // The card must cover every row: the model decides (the voice rows come and
  // go), with the Column's 8 px top/bottom margins. A fixed height left the
  // last rows outside the background.
  readonly property int menuHeight:
    Math.max(1, root.model ? root.model.length : 0) * 30 + 16

  // The card's position: beside Omi's box, flipping to the left when it
  // would run off the right edge, pinned near the bottom of the box.
  readonly property real panelX: {
    const right = root.omiX + root.omiSize + 8
    if (root._screenW > 0 && right + menuWidth > root._screenW)
      return Math.max(8, root.omiX - menuWidth - 8)
    return right
  }
  readonly property real panelY:
    Math.max(8, root.omiY + root.omiSize - menuHeight)

  // --- outside-click dismissal --------------------------------------------

  // Catches clicks anywhere the card didn't swallow them. Disabled while
  // closed so a dying overlay never steals the click meant for what is
  // underneath.
  MouseArea {
    id: dismissArea
    anchors.fill: parent
    enabled: root.open
    acceptedButtons: Qt.AllButtons
    onClicked: root.dismissRequested()
  }

  // --- card ----------------------------------------------------------------

  Rectangle {
    id: card
    x: root.panelX
    y: root.panelY
    width: root.menuWidth
    height: root.menuHeight
    radius: 10
    color: root.background
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

    // Swallow clicks on the card so they don't bubble to the dismissal
    // MouseArea behind it.
    MouseArea {
      anchors.fill: parent
      acceptedButtons: Qt.AllButtons
    }

    Column {
      anchors.fill: parent
      anchors.margins: 8

      Repeater {
        model: root.model
        delegate: MenuRow {
          required property var modelData
          width: parent.width
          label: modelData.label
          // Rows without a tag omit the key; coerce so the Text never gets an
          // undefined QString (a QML warning).
          hint: modelData.hint || ""
          active: modelData.enabled !== false
          foreground: root.foreground
          accent: root.accent
          onPicked: root.picked(modelData.action)
        }
      }
    }
  }
}
