pragma ComponentBehavior: Bound
import QtQuick


// The pointer-gaze switch from Settings → Look.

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
            label: "follow the pointer"
            active: host.dialect.cfg("eyes_follow", true) === true
            onClicked: host.dialect.patch(host.dialect.nested("eyes_follow",
              !(host.dialect.cfg("eyes_follow", true) === true)))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "The eyes turn toward the cursor, inside the kit\u2019s own gaze box. Off keeps them on the face\u2019s animation. A card (settings, chat, the first-run wizard), the menu, or sleep rests the gaze until it closes."
        }}
