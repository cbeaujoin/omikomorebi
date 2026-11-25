pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// Transit styles, gated by the active pack, with the drawn preview button.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Row {
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            label: "instant"
            active: host.dialect.cfg("motion_on", true) === false
            onClicked: host.dialect.patch(host.dialect.nested("motion_on", false))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "animated"
            active: host.dialect.cfg("motion_on", true) === true
            onClicked: host.dialect.patch(host.dialect.nested("motion_on", true))
          }
        }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            label: "calm"
            enabled: host.dialect.cfg("motion_on", true) === true
            active: host.dialect.motionStyleInEffect === "calm"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "calm"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "bouncy"
            enabled: host.dialect.cfg("motion_on", true) === true
            active: host.dialect.motionStyleInEffect === "bouncy"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "bouncy"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "jelly"
            enabled: host.dialect.cfg("motion_on", true) === true && host.dialect.fullMotion
            active: host.dialect.motionStyleInEffect === "jelly"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "jelly"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "rolling"
            enabled: host.dialect.cfg("motion_on", true) === true && host.dialect.fullMotion
            active: host.dialect.motionStyleInEffect === "rolling"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "rolling"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "teleport"
            enabled: host.dialect.cfg("motion_on", true) === true && host.dialect.fullMotion
            active: host.dialect.motionStyleInEffect === "teleport"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "teleport"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "matrix"
            enabled: host.dialect.cfg("motion_on", true) === true && host.dialect.fullMotion
            active: host.dialect.motionStyleInEffect === "matrix-stylized"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "matrix-stylized"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "particles"
            enabled: host.dialect.cfg("motion_on", true) === true && host.dialect.fullMotion
            active: host.dialect.motionStyleInEffect === "matrix-particle"
            onClicked: host.dialect.patch(host.dialect.nested("motion_style", "matrix-particle"))
          }
          // The transit preview is an icon like the other play controls, so
          // the row stays a set of styles rather than styles plus a word.
          Item {
            width: host.dialect.buttonHeight
            height: host.dialect.buttonHeight
            PlayBtn { dialect: host.dialect; 
              anchors.fill: parent
              enabled: host.dialect.cfg("motion_on", true) === true
              onClicked: host.dialect.demoMotion()
            }
            HoverHandler { id: demoHover }
            ToolTip.visible: demoHover.hovered
            ToolTip.delay: 350
            ToolTip.text: "Preview this transit"
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.pixelSize: 10
          text: "Transit only; it never changes where he goes."
                + (host.dialect.fullMotion ? " The chosen style is what he uses."
                   : " Omi is position-only: jelly, rolling, teleport, matrix and particles are disabled; switch to Ghostmi for the full set.")
                + (host.dialect.motionStyle === host.dialect.motionStyleInEffect ? ""
                   : " " + host.dialect.activeCharacter + " uses " + host.dialect.motionStyleName(host.dialect.motionStyleInEffect)
                     + " here; " + host.dialect.motionStyleName(host.dialect.motionStyle)
                     + " is kept for a character that can do it.")
        }}
