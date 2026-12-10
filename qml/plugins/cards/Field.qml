pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// The text field shared by settings and the push-to-talk key capture.

TextField {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    height: host.dialect.buttonHeight
    color: host.dialect.foreground
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(11)
    selectByMouse: true
    clip: true
    padding: 6
    background: Rectangle {
      radius: 6
      color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
      border.width: 1
      border.color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)
    }
}
