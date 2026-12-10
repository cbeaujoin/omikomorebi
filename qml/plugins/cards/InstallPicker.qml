pragma ComponentBehavior: Bound
import QtQuick


// The installers that exist in Omarchy as shell commands. The card stays a
// pure view: it emits an intent and the overlay launches the floating
// terminal. Kokoro, Pocket and the wake models have no Omarchy installer, so
// those keep their `omikomorebi-wire voice ...` terminal guidance in the rows.
Row {
  id: host
  property var dialect: null
  property string target: "voxtype"
  readonly property bool installed:
    host.target === "voxtype" ? host.dialect.voxtypeInstalled : host.dialect.piperInstalled
  // Only the missing tool needs an installer; the row is the offer, not a
  // permanent status line.
  visible: !host.installed
  width: parent ? parent.width : 0
  spacing: 6

  ChoiceBtn {
    id: installBtn
    dialect: host.dialect
    label: host.target === "voxtype" ? "install voxtype" : "install piper"
    onClicked: host.target === "voxtype" ? host.dialect.installVoxtype() : host.dialect.installPiper()
  }
  Text {
    anchors.verticalCenter: parent.verticalCenter
    // A Text in a Row only wraps with a width of its own; without one the
    // sentence ran past the card's right edge.
    width: host.width - installBtn.width - host.spacing
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: "Opens the Omarchy installer in a floating terminal."
  }
}
