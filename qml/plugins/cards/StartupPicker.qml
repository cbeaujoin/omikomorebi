pragma ComponentBehavior: Bound
import QtQuick


// Visible or hidden at shell start, from Settings → Behavior.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            label: "visible"
            active: host.dialect.cfg("start_hidden", false) === false
            onClicked: host.dialect.patch(host.dialect.nested("start_hidden", false))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "hidden"
            active: host.dialect.cfg("start_hidden", false) === true
            onClicked: host.dialect.patch(host.dialect.nested("start_hidden", true))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Visible: the character is on the desktop when the shell starts. Hidden: summon it from the bar widget or with omikomorebi-ctl toggle."
        }}
