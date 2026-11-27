pragma ComponentBehavior: Bound
import QtQuick


// Agent replies: the bubble is always there; speech is a voice-only option.
// With voice off the row has no speech choice at all — speech is meaningless
// until piper, Kokoro or Pocket is on, so the UI shows the only real mode: bubble.
Column {
  id: host
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap

  Row {
    spacing: 6
    ChoiceBtn {
      dialect: host.dialect
      visible: host.dialect.voiceOn
      label: "speak replies"
      active: host.dialect.cfg("reply.speak", true) === true
      onClicked: host.dialect.patch(host.dialect.nested("reply.speak", true))
    }
    ChoiceBtn {
      dialect: host.dialect
      label: "bubble only"
      active: !host.dialect.voiceOn || host.dialect.cfg("reply.speak", true) === false
      onClicked: host.dialect.patch(host.dialect.nested("reply.speak", false))
    }
  }
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.pixelSize: 10
    text: host.dialect.voiceOn
      ? "The agent's reply always shows in the bubble; this switch also speaks it when the voice is not muted."
      : "Voice is off: replies are bubble-only. Turn on piper, Kokoro or Pocket to speak them."
  }
}
