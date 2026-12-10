pragma ComponentBehavior: Bound
import "../avatar"
import QtQuick


// The character cards from Settings → Look, reused by the first-run wizard.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Flow {
          width: parent.width
          spacing: 8
          Repeater {
            model: host.dialect.avatarList
            delegate: Rectangle {
              id: avatarCard
              required property var modelData
              readonly property bool active:
                String(modelData.id) === host.dialect.activeAvatar
              width: 104
              height: 132
              radius: 8
              color: avatarCard.active
                ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.16)
                : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.05)
              border.width: 1
              border.color: avatarCard.active
                ? host.dialect.accent
                : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.22)
              function activate() {
                host.dialect.patch(host.dialect.nested("avatar", String(avatarCard.modelData.id)))
              }
              // A character card is a control: Tab reaches it, Return/Enter/
              // Space picks it, and a screen reader reads the character's
              // name with the current choice checked.
              activeFocusOnTab: true
              Keys.onReturnPressed: activate()
              Keys.onEnterPressed: activate()
              Keys.onSpacePressed: activate()
              Accessible.role: Accessible.Button
              Accessible.name: String(avatarCard.modelData.name || avatarCard.modelData.id)
              Accessible.checkable: true
              Accessible.checked: avatarCard.active
              Accessible.onPressAction: activate()

              Column {
                anchors.centerIn: parent
                spacing: 3
                // Live, like the bar icon: each character shows its own face
                // for the companion's current state, animated, in place.
                OmiAvatar {
                  anchors.horizontalCenter: parent.horizontalCenter
                  width: 64
                  height: 64
                  viewPixels: 64
                  avatar: String(avatarCard.modelData.id)
                  status: host.dialect.daemonState || "idle"
                  ink: host.dialect.inkColor
                }
                Text {
                  width: 92
                  horizontalAlignment: Text.AlignHCenter
                  text: String(avatarCard.modelData.name || avatarCard.modelData.id)
                  // The card's border carries the accent; an accent name read
                  // as disabled on a low-chroma theme (see ChoiceBtn).
                  color: host.dialect.foreground
                  font.family: host.dialect.fontFamily
                  font.pixelSize: host.dialect.fontPx(11)
                  font.bold: avatarCard.active
                }
                Text {
                  width: 92
                  horizontalAlignment: Text.AlignHCenter
                  elide: Text.ElideRight
                  text: String(avatarCard.modelData.license || "")
                  color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.42)
                  font.family: host.dialect.fontFamily
                  font.pixelSize: host.dialect.fontPx(8)
                }
              }
              MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: avatarCard.activate()
              }
              Rectangle {
                anchors.fill: parent
                radius: avatarCard.radius
                color: "transparent"
                border.width: 2
                border.color: host.dialect.accent
                visible: avatarCard.activeFocus
              }
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Omi is Taha Hossein Nejad's mascot, shipped unmodified from the official kit; "
                + "the Omi design is not covered by the MIT license. "
                + "Ghostmi is an original character under this plugin's MIT license."
        }}
