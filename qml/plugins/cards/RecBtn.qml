pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// The capture button: a record dot while idle, a stop square while listening.
// `tip` explains a caller's reason for greying it out; the default covers the
// common gate (no voxtype to transcribe with).

Rectangle {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    property bool recording: false
    property string tip: host.enabled ? ""
      : "voxtype is not installed: install it above to test the microphone."
    signal clicked()
    height: host.dialect.buttonHeight
    width: host.dialect.buttonHeight
    radius: 6
    opacity: enabled ? 1 : 0.38
    color: host.recording
      ? Qt.rgba(host.dialect.urgent.r, host.dialect.urgent.g, host.dialect.urgent.b, 0.18)
      : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
    border.width: 1
    border.color: host.recording
      ? host.dialect.urgent
      : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on border.color { ColorAnimation { duration: 120 } }

    Canvas {
      id: recGlyph
      anchors.centerIn: parent
      width: 14
      height: 14
      onPaint: {
        var ctx = getContext("2d")
        ctx.clearRect(0, 0, width, height)
        ctx.fillStyle = host.recording ? host.dialect.urgent : host.dialect.foreground
        if (host.recording) {
          ctx.fillRect(3, 3, 8, 8)
        } else {
          ctx.beginPath()
          ctx.arc(7, 7, 4.5, 0, Math.PI * 2)
          ctx.fill()
        }
      }
      Connections {
        target: host
        function onRecordingChanged() { recGlyph.requestPaint() }
      }
    }
    // The mic is open: the same breathing ring the chat card's dictate button
    // wears, so a glance says which window is capturing.
    Rectangle {
      anchors.fill: parent
      radius: host.radius
      color: "transparent"
      border.width: 2
      border.color: host.dialect.urgent
      visible: host.recording
      SequentialAnimation on opacity {
        running: host.recording
        loops: Animation.Infinite
        NumberAnimation { from: 0.6; to: 0.0; duration: 900 }
      }
    }
    // Keyboard and screen readers: Tab reaches the control, Return/Enter/Space
    // press it (as the shell's Ui/Button does), and it announces its name.
    activeFocusOnTab: host.enabled
    Keys.onReturnPressed: host.clicked()
    Keys.onEnterPressed: host.clicked()
    Keys.onSpacePressed: host.clicked()
    Accessible.role: Accessible.Button
    Accessible.name: host.recording ? "Stop listening" : "Test the microphone"
    Accessible.description: host.tip
    Accessible.onPressAction: host.clicked()
    // The focus ring: drawn inside the control, so a clipping scroll area
    // cannot cut it off.
    Rectangle {
      anchors.fill: parent
      radius: host.radius
      color: "transparent"
      border.width: 2
      border.color: host.dialect.accent
      visible: host.activeFocus
    }
    HoverHandler { id: recHover; enabled: host.tip !== "" }
    ToolTip.visible: recHover.hovered && host.tip !== ""
    ToolTip.delay: 350
    ToolTip.text: host.tip
    MouseArea {
      anchors.fill: parent
      enabled: host.enabled
      cursorShape: host.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
      onClicked: host.clicked()
    }
}
