pragma ComponentBehavior: Bound

// The shell shared by the keyboard panels (settings, chat): one
// overlay-layer PanelWindow that can take keyboard focus without swallowing
// the pointer.
//
// Hyprland routes EVERY pointer event to an Exclusive surface. So the card
// primes with Exclusive for map-time keyboard focus, then settles on
// OnDemand after a short beat, so the pointer can still reach Omi and the
// windows below (Omarchy's own KeyboardPanel uses the same trick). Escape
// closes the panel through the `escaped` signal; the card's own content goes
// into the default property.

import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
  id: root

  // The overlay-layer namespace; unique per panel so the compositor keeps
  // the three windows distinct.
  property string namespace: "omikomorebi-card"
  // The panel's logical open state, and whether the overlay itself is open.
  property bool open: false
  property bool hostOpen: false
  // The daemon's vanish (video/fullscreen): every Omi surface hides by its
  // own `visible`, open states survive.
  property bool vanished: false
  // Where the card sits and how big it is, in the screen-local frame.
  property real marginX: 0
  property real marginY: 0
  property real cardW: 0
  property real cardH: 0
  // True while the backing window is mapped (and can hold the focus).
  readonly property bool focused: backingWindowVisible

  signal escaped()

  visible: root.open && root.hostOpen && !root.vanished
  // The overlay binds this to the screen Omi is on; the first screen is only
  // the default for a shell used on its own.
  screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
  color: "transparent"
  WlrLayershell.namespace: root.namespace
  WlrLayershell.layer: WlrLayer.Overlay
  WlrLayershell.keyboardFocus: (root.open && root.hostOpen)
    ? (focusPrimed ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.Exclusive)
    : WlrKeyboardFocus.None
  // The card's own cursor: the surface declares an arrow, so a card drawn
  // over a window does not inherit the last cursor the compositor set (a
  // text beam, a resize arrow). Over a window's border Hyprland's
  // resize_on_border grab wins before any layer surface (see
  // docs/troubleshooting.md); a control's own cursor still wins.
  WlrLayershell.cursorShape: Qt.ArrowCursor
  exclusionMode: ExclusionMode.Ignore
  anchors { top: true; left: true }

  margins {
    left: root.marginX
    top: root.marginY
  }
  implicitWidth: root.cardW
  implicitHeight: root.cardH

  property bool focusPrimed: false
  onBackingWindowVisibleChanged: {
    focusPrimed = false
    if (backingWindowVisible && visible) primeTimer.restart()
  }
  Timer {
    id: primeTimer
    interval: 75
    onTriggered: if (root.visible) root.focusPrimed = true
  }

  default property alias content: contentHost.data

  // The focusable host: the card's content goes inside it, and Escape
  // anywhere in the card closes the panel.
  Item {
    id: contentHost
    anchors.fill: parent
    focus: true
    Keys.onEscapePressed: root.escaped()
  }
}
