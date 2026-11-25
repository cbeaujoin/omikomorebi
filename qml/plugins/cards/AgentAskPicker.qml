pragma ComponentBehavior: Bound
import QtQuick


// Ask-before-acting switch from Settings → Agent.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Row {
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            label: "ask before acting"
            active: host.dialect.cfg("agent_ask", true) === true
            onClicked: host.dialect.patch(host.dialect.nested("agent_ask",
              !(host.dialect.cfg("agent_ask", true) === true)))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.pixelSize: 10
          text: "OpenCode only. On, commands, edits, web access, outside folders and subagents wait for Allow or Deny in the chat panel. Off, the agent inherits your own OpenCode permissions (its default is to act). The plugin writes the workspace's opencode.json; a file you already have there is left untouched."
        }}
