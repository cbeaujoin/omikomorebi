pragma ComponentBehavior: Bound
import QtQuick


// Sleep timer from Settings → Behavior.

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
            active: Number(host.dialect.cfg("sleep_after", 0)) === 0
            onClicked: host.dialect.patch(host.dialect.nested("sleep_after", 0))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "5 min"
            active: Number(host.dialect.cfg("sleep_after", 0)) === 5
            onClicked: host.dialect.patch(host.dialect.nested("sleep_after", 5))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "15 min"
            active: Number(host.dialect.cfg("sleep_after", 0)) === 15
            onClicked: host.dialect.patch(host.dialect.nested("sleep_after", 15))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "30 min"
            active: Number(host.dialect.cfg("sleep_after", 0)) === 30
            onClicked: host.dialect.patch(host.dialect.nested("sleep_after", 30))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "60 min"
            active: Number(host.dialect.cfg("sleep_after", 0)) === 60
            onClicked: host.dialect.patch(host.dialect.nested("sleep_after", 60))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "After this long without a message or a listen, the character tucks into an empty corner, closes its ears and mouth, and stops roaming. A new message, a listen or Wake up wakes it. Off by default."
        }}
