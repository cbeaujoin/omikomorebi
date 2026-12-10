pragma ComponentBehavior: Bound
import QtQuick


// Agent replies: the bubble is always there; speech is a voice-only option.
// Turning speech on must stay possible while Voice is off: that is the "ready
// but silent" state from which a provider can be chosen below. The voice rows
// themselves hide until a provider is on.

Column {
  id: host
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap

  Flow {
    width: parent.width
    spacing: 6
    ChoiceBtn {
      dialect: host.dialect
      label: "speak replies"
      active: host.dialect.replySpeaks
      tip: ""
      onClicked: host.dialect.patch(host.dialect.nested("reply.speak", true))
    }
    ChoiceBtn {
      dialect: host.dialect
      label: "bubble only"
      active: !host.dialect.replySpeaks
      tip: host.dialect.replySpeaks && host.dialect.voiceOn
        ? "Bubble only also switches the voice provider off to free its worker."
        : ""
      onClicked: {
        // The bubble is always on; speech off also releases the engine now,
        // so the UI does not wait for the daemon's normalised config reply.
        var patch = host.dialect.nested("reply.speak", false)
        patch.tts = "off"
        host.dialect.patch(patch)
      }
    }
  }
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: !host.dialect.replySpeaks
      ? "Bubble only: the voice provider is off as well, so no engine stays loaded for speech."
      : (!host.dialect.voiceOn
         ? "Speech is on, but Voice is off. Choose a provider below to actually speak; replies still show in the bubble."
         : "The agent's reply always shows in the bubble; this switch also speaks it when the voice is not muted.")
  }
}
