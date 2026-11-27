pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// A drawn play triangle / stop square, shared by the voice, wake and motion rows.

Rectangle {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
  property bool running: false
  property string tip: ""
  signal clicked()
  height: host.dialect.buttonHeight
  width: host.dialect.buttonHeight
  radius: 6
  opacity: enabled ? 1 : 0.38
  color: host.running
    ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.22)
    : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
  border.width: 1
  border.color: host.running
    ? host.dialect.accent
    : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)

  Canvas {
    id: glyph
    anchors.centerIn: parent
    width: 14
    height: 14
    onPaint: {
      var ctx = getContext("2d")
      ctx.clearRect(0, 0, width, height)
      ctx.fillStyle = host.running ? host.dialect.accent : host.dialect.foreground
      if (host.running) {
        ctx.fillRect(3, 3, 8, 8)
      } else {
        ctx.beginPath()
        ctx.moveTo(4, 2)
        ctx.lineTo(12, 7)
        ctx.lineTo(4, 12)
        ctx.closePath()
        ctx.fill()
      }
    }
    Connections {
      target: host
      function onRunningChanged() { glyph.requestPaint() }
    }
  }
  HoverHandler { id: playHover; enabled: host.tip !== "" }
  ToolTip.visible: playHover.hovered && host.tip !== ""
  ToolTip.delay: 350
  ToolTip.text: host.tip
  MouseArea {
    anchors.fill: parent
    enabled: host.enabled
    cursorShape: host.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: host.clicked()
  }
}
