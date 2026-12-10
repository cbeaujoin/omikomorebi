pragma ComponentBehavior: Bound

// Omi's right-click menu: the rows Omi knows, in a small card beside Omi's
// box.
//
// A pure view: the rows arrive through `model` (a list of {label, hint,
// action, enabled}) and a pick is reported back through the `picked` signal;
// which rows exist and what they do is decided by the overlay.
//
// An Item drawn inside the overlay's own full-screen window, not a window of
// its own. A second full-screen layer needs a whole-screen GPU buffer each
// time it maps (about 30 MB at 5120x1440); with VRAM nearly full (a local
// LLM) Qt's EGL surface allocation failed, the layer mapped without ever
// drawing, and right-click looked dead. The overlay widens its input mask to
// the whole screen while the menu is open, so the dismissal MouseArea below
// still sees every outside click. A Wayland surface has no focus-loss signal
// to watch, so "focus went elsewhere" is observed the way the shell does: any
// click the card didn't swallow closes the menu. Consequences accepted:
// clicking Omi again while the menu is open closes it (the click lands on the
// dismissal area, above Omi), and a middle-click on Omi while it is open
// closes the menu instead of toggling the listening mute.

import QtQuick

Item {
  id: root

  property bool open: false

  // The menu takes the keyboard while it is open: its rows are Tab targets,
  // Escape closes it, and the overlay's surface only takes keyboard focus
  // meanwhile. Closing gives focus back to the window that had it.
  signal dismissed()
  focus: root.open
  onOpenChanged: if (root.open) root.forceActiveFocus()
  Keys.onEscapePressed: root.dismissed()
  // Omi's box in the overlay window's coordinates; the item fills the window.
  property real omiX: 0
  property real omiY: 0
  property int omiSize: 240
  property var model: []
  // Boxes of the open cards ({x, y, w, h}, same frame). The cards are
  // overlay-layer windows above this one, so the menu must not open under
  // one.
  property var avoid: []
  property color foreground: "#cacccc"
  property color accent: "#9ece6a"
  property color background: "#1a1b26"

  // One picked row: the row's `action`.
  signal picked(string action)
  // A click anywhere outside the card.
  signal dismissRequested()

  visible: root.open

  readonly property int menuWidth: 200
  // The card must cover every row: the model decides (the voice rows come and
  // go), with the Column's 8 px top/bottom margins. A fixed height left the
  // last rows outside the background.
  readonly property int menuHeight:
    Math.max(1, root.model ? root.model.length : 0) * 30 + 16

  // The card's position: beside Omi's box, pinned near the bottom of the
  // box. The right side first, then the left; a side is skipped when it runs
  // off the screen or under an open card. When neither is clear the side
  // that stays on screen wins.
  readonly property real panelY:
    Math.max(8, root.omiY + root.omiSize - menuHeight)
  readonly property real panelX: {
    const right = root.omiX + root.omiSize + 8
    const left = root.omiX - menuWidth - 8
    const onScreen = (x) => x >= 8 && (root.width <= 0 || x + menuWidth <= root.width - 8)
    const clear = (x) => (root.avoid || []).every((b) =>
      x + menuWidth <= b.x || x >= b.x + b.w ||
      root.panelY + menuHeight <= b.y || root.panelY >= b.y + b.h)
    for (const x of [right, left])
      if (onScreen(x) && clear(x)) return x
    return onScreen(right) ? right : Math.max(8, left)
  }

  // --- outside-click dismissal --------------------------------------------

  // Catches clicks anywhere the card didn't swallow them. The item is
  // hidden while closed, so it never steals a click meant for Omi.
  MouseArea {
    id: dismissArea
    anchors.fill: parent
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
