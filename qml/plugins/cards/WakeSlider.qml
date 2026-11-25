pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// Threshold/silence slider that commits on release and rebinds to config.

Slider {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    property string key: ""
    property real initial: 0
    property int decimals: 2
    height: 24
    live: true
    value: Number(host.dialect.cfg(key, initial))
    onPressedChanged: {
      if (!pressed) {
        const factor = Math.pow(10, decimals)
        host.dialect.patch(host.dialect.nested(key, Math.round(value * factor) / factor))
        value = Qt.binding(function () { return Number(host.dialect.cfg(key, initial)) })
      }
    }
    background: Rectangle {
      x: 0
      y: (host.height - height) / 2
      width: host.width
      height: 4
      radius: 2
      color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.15)
      Rectangle {
        width: host.visualPosition * parent.width
        height: parent.height
        radius: 2
        color: host.dialect.accent
      }
    }
    handle: Rectangle {
      x: host.visualPosition * (host.width - width)
      y: (host.height - height) / 2
      width: 14
      height: 14
      radius: 7
      color: host.dialect.accent
      border.width: 2
      border.color: host.dialect.background
    }
}
