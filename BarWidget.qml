pragma ComponentBehavior: Bound

// Omikomorebi — the bar indicator: what the companion is doing, at a glance.
//
// A real third-party BarWidget: the base only injects bar/moduleName/settings,
// so the widget draws its own glyph and label and asks the bar to show its
// tooltip. The glyph is Omi himself — the very same avatar, drawn from the
// vendored omi-kit (vendor/omi-kit/omi.json) with the kit's reference player,
// so the bar wears the kit's real faces: the idle blink, the listening waves,
// the thinking gaze, and while sleeping the closed eyes and the Z, breathing
// with the sleep.
//
// It reads the daemon's mirrored state file, the single source of truth for
// what Omi is doing.

import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui
import "qml/plugins/omi"

BarWidget {
  id: root
  moduleName: "io.github.cbeaujoin.omikomorebi"

  readonly property string stateFile: (Quickshell.env("XDG_STATE_HOME")
    || (Quickshell.env("HOME") + "/.local/state")) + "/omikomorebi/state.json"

  property string omiState: "offline"

  readonly property bool showLabel: {
    const value = setting("showLabel", true)
    if (typeof value === "boolean") return value
    return ["true", "1", "yes"].includes(String(value).toLowerCase())
  }

  readonly property color fg: bar ? bar.foreground : Color.foreground
  readonly property color badge: omiState === "error" ? Color.urgent
    : omiState === "offline" ? Qt.rgba(fg.r, fg.g, fg.b, 0.35)
    : Color.accent

  // The face is a small Omi, sized to the bar and capped at the kit's native
  // icon size: one grid cell per pixel, a 22-px view in a 22-px box.
  readonly property int faceSize: Math.max(10, Math.min(barSize - 4, 22))

  // The tooltip target must expose `tooltipHovered` for the bar's hover test.
  readonly property bool tooltipHovered: mouse.containsMouse

  implicitWidth: Math.max(barSize, contents.implicitWidth + 12)
  implicitHeight: barSize

  Row {
    id: contents
    anchors.centerIn: parent
    spacing: 4

    OmiAvatar {
      id: face
      anchors.verticalCenter: parent.verticalCenter
      viewPixels: root.faceSize
      status: root.omiState
      ink: root.badge
    }

    Text {
      anchors.verticalCenter: parent.verticalCenter
      visible: root.showLabel
      text: root.omiState
      color: root.fg
      font.pixelSize: 11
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
        // Quit stops the daemon to free it; a summon starts it again.
        root.bar.run("systemctl --user start omikomorebi; omarchy-shell shell summon io.github.cbeaujoin.omikomorebi '{}'")
      }
    }
    onEntered: if (root.bar) root.bar.showTooltip(root, "Omi — " + root.omiState)
    onExited: if (root.bar) root.bar.hideTooltip(root)
  }

  function readState() {
    try {
      const parsed = JSON.parse(stateView.text())
      if (parsed.state) root.omiState = String(parsed.state)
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
    onLoaded: root.readState()
    onFileChanged: stateView.reload()
  }
}
