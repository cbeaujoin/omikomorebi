pragma ComponentBehavior: Bound
import QtQuick


// Voice engine, model, Kokoro and Pocket rows, shared with the wizard.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Row {
          spacing: 6
          ChoiceBtn { dialect: host.dialect;  label: "off"; active: !host.dialect.voiceOn; onClicked: host.dialect.patch(host.dialect.nested("tts", "off")) }
          ChoiceBtn { dialect: host.dialect;  label: "piper"; active: host.dialect.cfg("tts", "off") === "piper"; onClicked: host.dialect.patch(host.dialect.nested("tts", "piper")) }
          ChoiceBtn { dialect: host.dialect; 
            label: "kokoro"
            active: host.dialect.engineIsKokoro
            onClicked: host.dialect.patch(host.dialect.nested("tts", "kokoro"))
          }
          ChoiceBtn { dialect: host.dialect;
            label: "pocket"
            active: host.dialect.engineIsPocket
            onClicked: host.dialect.patch(host.dialect.nested("tts", "pocket"))
          }
          // Playing a provider that is off (or absent) does nothing: grey it
          // with the picker instead of leaving a dead button. While the sample
          // plays, the control is a stop square that cancels it.
          PlayBtn { dialect: host.dialect; 
            running: host.dialect.voicePlaying
            visible: host.dialect.voiceOn
            enabled: host.dialect.voiceOn
              && (host.dialect.engineIsKokoro ? host.dialect.kokoroReady
                  : host.dialect.engineIsPocket ? host.dialect.pocketReady
                  : host.dialect.piperInstalled)
            onClicked: host.dialect.voicePlaying ? host.dialect.cancelRequested() : host.dialect.testVoice()
          }
        }
        Picker { dialect: host.dialect; 
          width: parent.width
          visible: !host.dialect.engineIsKokoro && !host.dialect.engineIsPocket
          // Only meaningful with voice on and a piper to run: the list is what
          // this machine has (nothing is installed or downloaded here).
          enabled: host.dialect.voiceOn && host.dialect.piperInstalled
          options: host.dialect.voiceOptions()
          currentIndex: host.dialect.voiceIndex(String(host.dialect.cfg("piper.model", "")))
          openDown: false
          onActivated: function (index) {
            var opts = host.dialect.voiceOptions()
            if (index < 0 || index >= opts.length) return
            host.dialect.patch(host.dialect.nested("piper.model", String(opts[index].id)))
          }
        }
        Text {
          width: parent.width
          visible: !host.dialect.engineIsKokoro && !host.dialect.engineIsPocket
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.pixelSize: 10
          text: !host.dialect.voiceOn
            ? "Turn Voice on (piper) to pick the voice model."
            : (host.dialect.piperInstalled
               ? "piper is local and CPU-only; the voice is an .onnx file in ~/.local/share/piper/voices. Play speaks a sample through it."
               : "piper is not installed: use the Omarchy installer below, then reopen this card. The play icon stays disabled until then.")
        }

        Picker { dialect: host.dialect; 
          width: parent.width
          visible: host.dialect.engineIsKokoro
          enabled: host.dialect.kokoroReady
          options: host.dialect.kokoroVoiceOptions()
          currentIndex: host.dialect.kokoroVoiceIndex(String(host.dialect.cfg("kokoro.voice", "af_heart")))
          openDown: false
          onActivated: function (index) {
            var opts = host.dialect.kokoroVoiceOptions()
            if (index < 0 || index >= opts.length) return
            // Picking a voice replaces a blend: the picker is the simple path.
            var patch = host.dialect.nested("kokoro.voice", String(opts[index].id))
            patch.kokoro.blend = ""
            host.dialect.patch(patch)
          }
        }
        Row {
          spacing: 6
          visible: host.dialect.engineIsKokoro
          ChoiceBtn { dialect: host.dialect; 
            label: "0.8"
            enabled: host.dialect.kokoroReady
            active: Number(host.dialect.cfg("kokoro.speed", 1.0)) < 0.95
            onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 0.8))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "1.0"
            enabled: host.dialect.kokoroReady
            active: Math.abs(Number(host.dialect.cfg("kokoro.speed", 1.0)) - 1.0) < 0.05
            onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 1.0))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "1.2"
            enabled: host.dialect.kokoroReady
            active: Number(host.dialect.cfg("kokoro.speed", 1.0)) > 1.05
            onClicked: host.dialect.patch(host.dialect.nested("kokoro.speed", 1.2))
          }
        }
        Text {
          width: parent.width
          visible: host.dialect.engineIsKokoro
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.pixelSize: 10
          text: !host.dialect.voiceOn
            ? "Turn Voice on (kokoro) to pick the voice."
            : (host.dialect.kokoroReady
               ? "Kokoro runs in its own CPU worker (24 kHz); 0.8 is slower, 1.2 faster. Play speaks a sample."
               : "Kokoro is not installed: run `omikomorebi-wire voice setup` in a terminal, then reopen this card."
                 + (host.dialect.kokoroNote ? " (" + host.dialect.kokoroNote + ")" : ""))
        }
        Picker { dialect: host.dialect;
          width: parent.width
          visible: host.dialect.engineIsPocket
          enabled: host.dialect.pocketReady
          options: host.dialect.pocketVoiceOptions()
          currentIndex: host.dialect.pocketVoiceIndex(String(host.dialect.cfg("pocket.voice", "marius")))
          openDown: false
          onActivated: function (index) {
            var opts = host.dialect.pocketVoiceOptions()
            if (index < 0 || index >= opts.length) return
            host.dialect.patch(host.dialect.nested("pocket.voice", String(opts[index].id)))
          }
        }
        Row {
          spacing: 6
          visible: host.dialect.engineIsPocket
          ChoiceBtn { dialect: host.dialect;
            label: "full weights"
            enabled: host.dialect.pocketReady
            active: host.dialect.cfg("pocket.quantize", false) === false
            onClicked: host.dialect.patch(host.dialect.nested("pocket.quantize", false))
          }
          ChoiceBtn { dialect: host.dialect;
            label: "int8 weights"
            enabled: host.dialect.pocketReady
            active: host.dialect.cfg("pocket.quantize", false) === true
            onClicked: host.dialect.patch(host.dialect.nested("pocket.quantize", true))
          }
        }
        Text {
          width: parent.width
          visible: host.dialect.engineIsPocket
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.pixelSize: 10
          text: !host.dialect.voiceOn
            ? "Turn Voice on (pocket) to pick a voice."
            : (host.dialect.pocketReady
               ? "Pocket runs in a CPU worker in the shared voice venv (24 kHz). "
                 + "int8 uses less memory; the voice list is pinned and license-checked. Play speaks a sample."
               : "Pocket is not installed: run `omikomorebi-wire voice pocket setup` "
                 + "in a terminal, then reopen this card."
                 + (host.dialect.pocketNote ? " (" + host.dialect.pocketNote + ")" : ""))
        }
        InstallPicker { dialect: host.dialect; target: "piper" }
}
