pragma ComponentBehavior: Bound
import "KeyCapture.js" as KeyCapture
import QtQuick


// While a chord is captured the card dims and every press belongs to the
// capture — that is the only way a mouse button can be recorded, since a
// button's press would otherwise land on whatever control is under it. The
// waiters in both cards own the same `capturingKey` flag and the same patch.
Rectangle {
  id: host
  property var dialect: null
  anchors.fill: parent
  z: 200
  visible: host.dialect.capturingKey
  color: Qt.rgba(host.dialect.background.r, host.dialect.background.g, host.dialect.background.b, 0.93)

  MouseArea {
    anchors.fill: parent
    acceptedButtons: Qt.AllButtons
    cursorShape: Qt.CrossCursor
    onPressed: function (mouse) {
      var chord = KeyCapture.mouseChord(mouse.button, mouse.modifiers)
      if (chord === "") return
      host.dialect.capturingKey = false
      host.dialect.setPttKey(chord)
    }
  }

  Column {
    anchors.centerIn: parent
    width: parent.width - 80
    spacing: 6

    Text {
      width: parent.width
      horizontalAlignment: Text.AlignHCenter
      wrapMode: Text.WordWrap
      color: host.dialect.foreground
      font.family: host.dialect.fontFamily
      font.pixelSize: host.dialect.fontPx(12)
      text: "Press the key or mouse button to hold"
    }
    Text {
      width: parent.width
      horizontalAlignment: Text.AlignHCenter
      wrapMode: Text.WordWrap
      color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.5)
      font.family: host.dialect.fontFamily
      font.pixelSize: host.dialect.fontPx(10)
      text: "Hold a modifier too if the chord needs one. A click on a side button is the easiest mouse choice."
    }
  }

  Text {
    anchors.horizontalCenter: parent.horizontalCenter
    anchors.bottom: parent.bottom
    anchors.bottomMargin: 48
    text: "cancel"
    color: host.dialect.accent
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(11)
    MouseArea {
      anchors.fill: parent
      anchors.margins: -8
      cursorShape: Qt.PointingHandCursor
      onClicked: host.dialect.capturingKey = false
    }
  }
}
