pragma ComponentBehavior: Bound
import QtQuick


// Small explanatory copy under a row, shared by both cards.

Text {
  id: host
  // The host card supplies the theme.
  property var dialect: null
    width: parent ? parent.width : 0
    wrapMode: Text.WordWrap
    color: host.dialect.muted
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
}
