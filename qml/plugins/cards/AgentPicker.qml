pragma ComponentBehavior: Bound
import QtQuick


// The chat-agent rows, unchanged between Settings and the wizard.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Omarchy's default: "
                + (host.dialect.defaultAgentName !== ""
                  ? host.dialect.defaultAgentName
                    + (host.dialect.defaultAgentInstalled ? "" : " (not installed)")
                  : "none chosen")
        }
        // The machine's default is a different agent from this chat's. The
        // chat keeps its own choice on purpose (changing it mid-conversation
        // would start a fresh session), so following is one explicit click.
        Row {
          spacing: 6
          visible: String(host.dialect.cfg("agent", "")) !== ""
                   && host.dialect.defaultAgentName !== ""
                   && String(host.dialect.cfg("agent", "")) !== String(host.dialect.defaultAgentRow
                     ? host.dialect.defaultAgentRow.id : "")
          ChoiceBtn { dialect: host.dialect; 
            label: "follow Omarchy's default"
            onClicked: host.dialect.patch(host.dialect.nested("agent", ""))
          }
          Text {
            anchors.verticalCenter: parent.verticalCenter
            color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
            font.family: host.dialect.fontFamily
            font.pixelSize: host.dialect.fontPx(10)
            text: "starts a fresh conversation with it"
          }
        }
        // No agent set yet (Omarchy has no default of its own): the pick
        // happens in Omarchy's menu, and Omi adopts the choice when the
        // next config fetch resolves it.
        Flow {
          width: parent.width
          spacing: 6
          visible: String(host.dialect.cfg("agent", "")) === ""
          ChoiceBtn { dialect: host.dialect; 
            label: "no agent — pick one"
            onClicked: host.dialect.pickAgent()
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          visible: host.dialect.defaultAgentName !== "" && !host.dialect.defaultAgentInstalled
          text: "That name is set in Omarchy, but its binary is not on PATH yet: "
                + "the launcher installs it on first use (omarchy default agent "
                + String(host.dialect.defaultAgentRow ? host.dialect.defaultAgentRow.id : "")
                + "). Omi leaves the setting alone until it can actually run."
        }
        Flow {
          width: parent.width
          spacing: 6
          Repeater {
            model: host.dialect.agents
            delegate: ChoiceBtn { dialect: host.dialect; 
              required property var modelData
              label: String(modelData.name || modelData.id)
              active: String(host.dialect.cfg("agent", "")) === String(modelData.id)
              enabled: modelData.drivable === true && modelData.installed === true
              tip: modelData.installed !== true
                ? "Not installed yet: Omarchy installs this agent on first use."
                : "No headless mode: Omi cannot drive this agent from chat."
              onClicked: host.dialect.patch(host.dialect.nested("agent", String(modelData.id)))
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "The character chats in its own session: OpenCode gets a dedicated session in the workspace below, other agents answer headlessly there. Voice and dictation write into this same session, and new session clears both. Until you pick an agent, it takes Omarchy\u2019s default; after that it owns the choice, and following a changed default is one click. Greyed agents have no headless mode or are not installed: when the chosen one cannot be driven, the chat\u2019s terminal button hands your draft to Omarchy\u2019s default agent in a terminal."
        }}
