pragma ComponentBehavior: Bound
import QtQuick


// One line in the About credit list: only the arrow opens a link.

Text {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    property string who: ""
    property string detail: ""
    property string url: ""
    width: parent.width
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    textFormat: Text.RichText
    linkColor: host.dialect.accent
    text: "<b>" + who + "</b>"
          + (detail !== "" ? " — " + detail : "")
          + (url !== "" ? " <a href=\"" + url + "\">↗</a>" : "")
    onLinkActivated: function (target) { Qt.openUrlExternally(target) }
}
