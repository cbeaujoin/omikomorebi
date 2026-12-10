pragma ComponentBehavior: Bound
import QtQuick


// Ask-before-acting switch from Settings → Agent.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  // The chosen agent's catalogue row: an agent with no approval step of
  // its own (`asks: false`) acts whatever this switch says.
  readonly property var chosen: {
    const id = String(host.dialect.cfg("agent", ""))
    const list = host.dialect.agents || []
    for (let i = 0; i < list.length; i++)
      if (String(list[i].id) === id) return list[i]
    return null
  }
  width: parent.width
  spacing: host.dialect.rowGap
        Flow {
          width: parent.width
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
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "OpenCode and Claude. On, commands, edits, web access, outside folders and subagents wait for Allow or Deny in the chat panel. Off, the agent inherits your own permissions (OpenCode's default is to act). The plugin writes the workspace's opencode.json; a file you already have there is left untouched."
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          visible: host.chosen !== null && host.chosen.asks === false
          color: host.dialect.accent
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: String(host.chosen ? (host.chosen.name || host.chosen.id) : "")
                + " cannot ask: it has no approval step, so it runs commands and edits files without asking, whether this is on or off."
        }}
