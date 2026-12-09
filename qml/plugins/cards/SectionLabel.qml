pragma ComponentBehavior: Bound
import QtQuick


// Section heading for every card; objectName is set by the host for search.

Text {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.6)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    font.letterSpacing: 1
    font.capitalization: Font.AllUppercase
    topPadding: 6
}
