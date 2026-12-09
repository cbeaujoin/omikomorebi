pragma ComponentBehavior: Bound
import QtQuick


// Theme / Omarchy / custom ink, with the same preset value in both cards.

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
            label: "theme"
            active: host.dialect.inkSetting === "theme"
            onClicked: host.dialect.patch(host.dialect.nested("ink", "theme"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "omarchy"
            active: host.dialect.inkSetting.toLowerCase() === "#9ece6a"
            onClicked: host.dialect.patch(host.dialect.nested("ink", "#9ece6a"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "custom…"
            active: host.dialect.inkIsHex && host.dialect.inkSetting.toLowerCase() !== "#9ece6a"
            onClicked: host.dialect.pickerOpen = true
          }
          Rectangle {
            width: 26
            height: host.dialect.buttonHeight
            radius: 6
            color: host.dialect.inkColor
            border.width: 1
            border.color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.4)
          }
        }}
