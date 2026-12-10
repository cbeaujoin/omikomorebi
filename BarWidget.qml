pragma ComponentBehavior: Bound

// Omikomorebi — the bar indicator: what the companion is doing, at a glance.
//
// A real third-party BarWidget: the base only injects bar/moduleName/settings,
// so the widget draws its own glyph and label and asks the bar to show its
// tooltip. The glyph is the active character — the very same avatar, drawn
// from the vendored pack (vendor/avatars/<id>/kit.json) with the official
// reference player, so the bar wears the real faces: the idle blink, the
// listening waves, the thinking gaze, and while sleeping the closed eyes and
// the Z, breathing with the sleep.
//
// It reads the daemon's mirrored state file, the single source of truth for
// what the character is doing and which pack to draw.

import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui
import "vendor/avatars/kits.js" as Kits
import "qml/plugins/avatar"

BarWidget {
  id: root
  moduleName: "io.github.cbeaujoin.omikomorebi"

  readonly property string stateFile: (Quickshell.env("XDG_STATE_HOME")
    || (Quickshell.env("HOME") + "/.local/state")) + "/omikomorebi/state.json"

  property string omiState: "offline"
  // OpenCode is waiting for an answer: the label says so and a dot pulses.
  property bool permissionPending: false
  property string avatar: "ghostmi"
  // The character's ink, mirrored with the state: the bar draws the same face,
  // so a custom ink has to reach it too (the theme accent was hard-coded here).
  property string ink: "theme"
  readonly property string characterName:
    String((((Kits.apps[root.avatar] || Kits.apps[Kits.defaultAvatar]) || {}).name)
           || root.avatar)

  readonly property bool showLabel: {
    const value = setting("showLabel", true)
    if (typeof value === "boolean") return value
    return ["true", "1", "yes"].includes(String(value).toLowerCase())
  }

  readonly property bool stacked: root.vertical
  readonly property color fg: bar ? bar.barForeground : Commons.Color.foreground
  readonly property color inkColor: /^#[0-9a-fA-F]{6}$/.test(root.ink)
    ? root.ink : Commons.Color.accent
  readonly property color badge: omiState === "error" ? Commons.Color.urgent
    : omiState === "offline" ? Qt.rgba(inkColor.r, inkColor.g, inkColor.b, 0.35)
    : inkColor

  // The face is a small Omi, sized to the bar and capped at the kit's native
  // icon size: one grid cell per pixel, a 22-px view in a 22-px box.
  readonly property int faceSize: Math.max(10, Math.min(barSize - 4, 22))

  // The tooltip target must expose `tooltipHovered` for the bar's hover test.
  readonly property bool tooltipHovered: mouse.containsMouse
  readonly property string label: root.permissionPending
    ? "needs you" : root.omiState

  implicitWidth: root.stacked ? barSize
    : Math.max(barSize, contents.implicitWidth + 12)
  implicitHeight: root.stacked
    ? Math.max(barSize, contents.implicitHeight + 8) : barSize

  Grid {
    id: contents
    anchors.centerIn: parent
    columns: root.stacked ? 1 : 2
    columnSpacing: 4
    rowSpacing: 2
    horizontalItemAlignment: Grid.AlignHCenter
    verticalItemAlignment: Grid.AlignVCenter

    OmiAvatar {
      id: face
      viewPixels: root.faceSize
      avatar: root.avatar
      thickFrame: true
      status: root.omiState
      ink: root.badge
    }

    Text {
      visible: root.showLabel
      text: root.label
      color: root.fg
      // Like the shell's own bar widgets (ActiveWindow.qml): the shell's
      // font family at the theme's base size, not a fixed 11 px default font.
      font.family: Commons.Style.fontFamily
      font.pixelSize: Commons.Style.fontPx(1.0)
    }
  }

  // The quiet cue: a dot that never settles, so a glance is enough. It is
  // drawn over the face's corner, which stays the same size either way.
  Rectangle {
    id: dot
    visible: root.permissionPending
    width: 6
    height: 6
    radius: 3
    color: root.badge
    anchors.right: parent.right
    anchors.top: parent.top
    anchors.rightMargin: 3
    anchors.topMargin: 3

    SequentialAnimation on opacity {
      running: dot.visible
      loops: Animation.Infinite
      NumberAnimation { to: 0.35; duration: 600; easing.type: Easing.InOutQuad }
      NumberAnimation { to: 1.0; duration: 600; easing.type: Easing.InOutQuad }
    }
  }

  MouseArea {
    id: mouse
    anchors.fill: parent
    hoverEnabled: true
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    cursorShape: Qt.PointingHandCursor
    onClicked: function (event) {
      if (!root.bar) return
      if (event.button === Qt.RightButton) {
        root.bar.run("\"$HOME/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/bin/omikomorebi-ctl\" settings")
      } else {
        // Quit stops the daemon to free it; the summon starts it again
        // (Overlay.open() goes through `omikomorebi-wire start`, which
        // leaves a service the user switched off alone).
        root.bar.run("omarchy-shell shell summon io.github.cbeaujoin.omikomorebi '{}'")
      }
    }
    onEntered: if (root.bar) root.bar.showTooltip(root, root.characterName + " — "
      + root.omiState + (root.permissionPending ? "\nwaiting for permission" : ""))
    onExited: if (root.bar) root.bar.hideTooltip(root)
  }

  function readState() {
    try {
      const parsed = JSON.parse(stateView.text())
      if (parsed.state) root.omiState = String(parsed.state)
      if (parsed.avatar) root.avatar = String(parsed.avatar)
      if (parsed.ink) root.ink = String(parsed.ink)
      // A state file written before this key existed reads as "no request".
      root.permissionPending = parsed.permission === true
    } catch (e) {
      // the file is being replaced atomically: read again on the next change
    }
  }

  // The daemon's state file, watched by Quickshell itself (no process per
  // widget). The daemon replaces it atomically; FileView's watcher follows the
  // rename, and reload() re-reads the new content (text() alone would return
  // the cached data from the initial load).
  FileView {
    id: stateView
    path: root.stateFile
    watchChanges: true
    onLoaded: {
      stateRetry.stop()
      root.readState()
    }
    onFileChanged: stateView.reload()
    // On a fresh install the bar loads before the daemon has created
    // ~/.local/state/omikomorebi/, and a FileView cannot watch a file in a
    // folder that does not exist yet: the first read fails and no change is
    // ever reported, so the bar stayed "offline" until the shell restarted.
    // Read again until the file is there; a successful load watches it.
    onLoadFailed: stateRetry.restart()
    // A missing file is the normal "never started" case, and the retry would
    // log it every two seconds while the service is off.
    printErrors: false
  }

  Timer {
    id: stateRetry
    interval: 2000
    onTriggered: stateView.reload()
  }
}
