pragma ComponentBehavior: Bound
import QtQuick


// Voice engine, model, Kokoro and Pocket rows, shared with the wizard.
// The engine buttons open up once "speak replies" is on; the model/voice rows
// stay hidden while Voice is off, so there is no dead picker under the switch.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap

  readonly property string speechTip: host.dialect.replySpeaks ? ""
    : "Turn on “speak replies” in Agent replies above first; a voice provider would only idle."
  readonly property string kokoroTip: !host.dialect.replySpeaks ? host.speechTip
    : (!host.dialect.kokoroReady ? "Kokoro is not installed." : "")
  readonly property string pocketTip: !host.dialect.replySpeaks ? host.speechTip
    : (!host.dialect.pocketReady ? "Pocket is not installed." : "")
  // The voice list is the whole pinned catalog; never disable it just because
  // the current embedding (or an older setup) is missing, or the user is
  // trapped in a voice they cannot change. Mark the gap, keep the choice.
  readonly property string pocketVoiceTip: !host.dialect.replySpeaks ? host.speechTip
    : (!host.dialect.pocketReady
       ? "Pocket is not installed, or this voice's pinned embedding is missing. "
         + "Run `omikomorebi-wire voice pocket setup` to fetch all voices."
       : "")
  readonly property string sampleTip: !host.dialect.replySpeaks ? host.speechTip
    : (host.dialect.engineIsKokoro ? host.kokoroTip
       : host.dialect.engineIsPocket ? host.pocketTip
       : (!host.dialect.piperInstalled ? "piper is not installed." : ""))
  // The probe speaks the localized "Hello, I am Omi." line, not a fixed
  // English sentence: reply language first, hearing language when replies
  // match the user, English otherwise.
  readonly property string sampleHelp: "Play speaks a welcome line in your chosen language."
  // The provider choice itself is always visible; the voice/model rows are
  // noise until one of those providers is actually selected.
  readonly property bool providerRows: host.dialect.voiceOn

  // Selecting a provider is also a request to speak: a provider with speech
  // off would only hold its worker and model for no reply.
  function selectEngine(id) {
    var patch = host.dialect.nested("tts", id)
    patch.reply = { speak: true }
    host.dialect.patch(patch)
  }

  Flow {
    width: parent.width
    spacing: 6
    ChoiceBtn { dialect: host.dialect;  label: "off"; active: !host.dialect.voiceOn; onClicked: host.dialect.patch(host.dialect.nested("tts", "off")) }
    ChoiceBtn { dialect: host.dialect;
      label: "piper"
      active: host.dialect.cfg("tts", "off") === "piper"
      enabled: host.dialect.replySpeaks
      tip: host.speechTip
      onClicked: host.selectEngine("piper")
    }
    ChoiceBtn { dialect: host.dialect;
      label: "kokoro"
      active: host.dialect.engineIsKokoro
      enabled: host.dialect.replySpeaks
      tip: host.speechTip
      onClicked: host.selectEngine("kokoro")
    }
    ChoiceBtn { dialect: host.dialect;
      label: "pocket"
      active: host.dialect.engineIsPocket
      enabled: host.dialect.replySpeaks
      tip: host.speechTip
      onClicked: host.selectEngine("pocket")
    }
    // Playing a provider that is off (or absent) does nothing: grey it
    // with the picker instead of leaving a dead button. While the sample
    // plays, the control is a stop square that cancels it.
    PlayBtn { dialect: host.dialect;
      running: host.dialect.voicePlaying
      visible: host.dialect.voiceOn
      enabled: host.dialect.voiceOn && host.dialect.replySpeaks
        && (host.dialect.engineIsKokoro ? host.dialect.kokoroReady
            : host.dialect.engineIsPocket ? host.dialect.pocketReady
            : host.dialect.piperInstalled)
      tip: host.sampleTip
      onClicked: host.dialect.voicePlaying ? host.dialect.cancelRequested() : host.dialect.testVoice()
    }
  }
  Text {
    width: parent.width
    visible: !host.providerRows
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: !host.dialect.replySpeaks
      ? "Voice is off. Turn on “speak replies” above, then choose a provider here."
      : "Voice is off: replies stay bubble-only. Choose piper, Kokoro or Pocket above; their settings appear once a provider is on."
  }
  Picker { dialect: host.dialect;
    width: parent.width
    visible: host.providerRows && !host.dialect.engineIsKokoro && !host.dialect.engineIsPocket
    // Only meaningful with voice on and a piper to run: the list is what
    // this machine has (nothing is installed or downloaded here).
    enabled: host.dialect.voiceOn && host.dialect.piperInstalled
             && host.dialect.replySpeaks
    tip: !host.dialect.replySpeaks ? host.speechTip
       : (!host.dialect.voiceOn ? "Voice is off: choose a provider above first."
          : (!host.dialect.piperInstalled ? "piper is not installed." : ""))
    options: host.dialect.voiceOptions()
    currentIndex: host.dialect.voiceIndex(String(host.dialect.cfg("piper.model", "")))
    onActivated: function (index) {
      var opts = host.dialect.voiceOptions()
      if (index < 0 || index >= opts.length) return
      host.dialect.patch(host.dialect.nested("piper.model", String(opts[index].id)))
    }
  }
  Text {
    width: parent.width
    visible: host.providerRows && !host.dialect.engineIsKokoro && !host.dialect.engineIsPocket
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: !host.dialect.replySpeaks
      ? "Speak replies is off in Agent replies; the provider stays off to free resources."
      : (host.dialect.piperInstalled
         ? "piper is local and CPU-only; the voice is an .onnx file in ~/.local/share/piper/voices. " + host.sampleHelp
         : "piper is not installed: use the Omarchy installer below, then reopen this card. The play icon stays disabled until then.")
  }

  Picker { dialect: host.dialect;
    width: parent.width
    visible: host.providerRows && host.dialect.engineIsKokoro
    enabled: host.dialect.kokoroReady && host.dialect.replySpeaks
    tip: !host.dialect.replySpeaks ? host.speechTip
       : (!host.dialect.kokoroReady ? "Kokoro is not installed." : "")
    options: host.dialect.kokoroVoiceOptions()
    currentIndex: host.dialect.kokoroVoiceIndex(String(host.dialect.cfg("kokoro.voice", "af_heart")))
    onActivated: function (index) {
      var opts = host.dialect.kokoroVoiceOptions()
      if (index < 0 || index >= opts.length) return
      // Picking a voice replaces a blend: the picker is the simple path.
      var patch = host.dialect.nested("kokoro.voice", String(opts[index].id))
      patch.kokoro.blend = ""
      host.dialect.patch(patch)
    }
  }
  Flow {
    width: parent.width
    spacing: 6
    visible: host.providerRows && host.dialect.engineIsKokoro
    ChoiceBtn { dialect: host.dialect;
      label: "0.8"
      enabled: host.dialect.kokoroReady && host.dialect.replySpeaks
      tip: host.kokoroTip
      active: Number(host.dialect.cfg("kokoro.speed", 1.0)) < 0.95
      onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 0.8))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "1.0"
      enabled: host.dialect.kokoroReady && host.dialect.replySpeaks
      tip: host.kokoroTip
      active: Math.abs(Number(host.dialect.cfg("kokoro.speed", 1.0)) - 1.0) < 0.05
      onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 1.0))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "1.2"
      enabled: host.dialect.kokoroReady && host.dialect.replySpeaks
      tip: host.kokoroTip
      active: Number(host.dialect.cfg("kokoro.speed", 1.0)) > 1.05
      onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 1.2))
    }
  }
  Text {
    width: parent.width
    visible: host.providerRows && host.dialect.engineIsKokoro
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: !host.dialect.replySpeaks
      ? "Speak replies is off in Agent replies; the provider stays off to free resources."
      : (host.dialect.kokoroReady
         ? "Kokoro runs in its own CPU worker (24 kHz); 0.8 is slower, 1.2 faster. " + host.sampleHelp
         : "Kokoro is not installed: run `omikomorebi-wire voice setup` in a terminal, then reopen this card."
           + (host.dialect.kokoroNote ? " (" + host.dialect.kokoroNote + ")" : ""))
  }
  Picker { dialect: host.dialect;
    width: parent.width
    visible: host.providerRows && host.dialect.engineIsPocket
    enabled: host.dialect.replySpeaks
    tip: host.pocketVoiceTip
    options: host.dialect.pocketVoiceOptions()
    currentIndex: host.dialect.pocketVoiceIndex(String(host.dialect.cfg("pocket.voice", "marius")))
    onActivated: function (index) {
      var opts = host.dialect.pocketVoiceOptions()
      if (index < 0 || index >= opts.length) return
      host.dialect.patch(host.dialect.nested("pocket.voice", String(opts[index].id)))
    }
  }
  Flow {
    width: parent.width
    spacing: 6
    visible: host.providerRows && host.dialect.engineIsPocket
    ChoiceBtn { dialect: host.dialect;
      label: "full weights"
      enabled: host.dialect.pocketReady && host.dialect.replySpeaks
      tip: host.pocketTip
      active: host.dialect.cfg("pocket.quantize", false) === false
      onClicked: host.dialect.patch(host.dialect.nested("pocket.quantize", false))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "int8 weights"
      enabled: host.dialect.pocketReady && host.dialect.replySpeaks
      tip: host.pocketTip
      active: host.dialect.cfg("pocket.quantize", false) === true
      onClicked: host.dialect.patch(host.dialect.nested("pocket.quantize", true))
    }
  }
  Text {
    width: parent.width
    visible: host.providerRows && host.dialect.engineIsPocket
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: !host.dialect.replySpeaks
      ? "Speak replies is off in Agent replies; the provider stays off to free resources."
      : (host.dialect.pocketReady
         ? "Pocket runs in a CPU worker in the shared voice venv (24 kHz). "
           + "int8 uses less memory; all pinned voices are selectable and their labels show "
           + "the source language, not a text-language switch. " + host.sampleHelp
         : "Pocket is not installed: run `omikomorebi-wire voice pocket setup` "
           + "in a terminal, then reopen this card."
           + (host.dialect.pocketNote ? " (" + host.dialect.pocketNote + ")" : ""))
  }
  InstallPicker { dialect: host.dialect; target: "piper" }
}
