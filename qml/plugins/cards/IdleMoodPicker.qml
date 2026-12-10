pragma ComponentBehavior: Bound
import QtQuick


// Idle mood choice from Settings → Behavior.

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
            label: "off"
            active: String(host.dialect.cfg("idle_activity", "balanced")) === "off"
            onClicked: host.dialect.patch(host.dialect.nested("idle_activity", "off"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "calm"
            active: String(host.dialect.cfg("idle_activity", "balanced")) === "calm"
            onClicked: host.dialect.patch(host.dialect.nested("idle_activity", "calm"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "balanced"
            active: String(host.dialect.cfg("idle_activity", "balanced")) === "balanced"
            onClicked: host.dialect.patch(host.dialect.nested("idle_activity", "balanced"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "lively"
            active: String(host.dialect.cfg("idle_activity", "balanced")) === "lively"
            onClicked: host.dialect.patch(host.dialect.nested("idle_activity", "lively"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: host.dialect.activityHelp
        }}
