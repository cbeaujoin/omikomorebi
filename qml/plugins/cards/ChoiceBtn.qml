pragma ComponentBehavior: Bound
import QtQuick


// A choice, rendered the same way in Settings and in the first-run wizard.

Rectangle {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    property string label: ""
    property bool active: false
    signal clicked()
    height: host.dialect.buttonHeight
    width: Math.max(44, labelText.implicitWidth + 20)
    radius: 6
    opacity: enabled ? 1 : 0.38
    color: host.active ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.22)
                      : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
    border.width: 1
    border.color: host.active ? host.dialect.accent : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)

    Text {
      id: labelText
      anchors.centerIn: parent
      text: host.label
      color: host.active ? host.dialect.accent : host.dialect.foreground
      font.pixelSize: 11
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: host.clicked()
    }
}
