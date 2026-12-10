pragma ComponentBehavior: Bound
import "KeyCapture.js" as KeyCapture
import QtQuick


// Off / wake / always / push-to-talk, with the capture shared by both cards.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  // The mode, the model list and the live-score test all need a model; the
  // help text below spells out the install command.
  readonly property string noWakeModelTip: host.dialect.wakeModelOptions().length === 0
    ? "No wake model is installed: run `omikomorebi-wire voice setup` in a terminal first."
    : ""
  width: parent.width
  spacing: host.dialect.rowGap
        Grid {
          id: listeningModes
          width: parent.width
          columns: 2
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "off"
            active: !host.dialect.wakeOn && !host.dialect.alwaysOn && !host.dialect.pttOn
            onClicked: host.dialect.setListening("off")
          }
          ChoiceBtn { dialect: host.dialect; 
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "wake word"
            active: host.dialect.wakeOn
            enabled: host.dialect.wakeModelOptions().length > 0
            tip: host.noWakeModelTip
            onClicked: host.dialect.setListening("wake")
          }
          ChoiceBtn { dialect: host.dialect; 
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "always listen"
            active: host.dialect.alwaysOn
            onClicked: host.dialect.setListening("always")
          }
          ChoiceBtn { dialect: host.dialect; 
            width: (listeningModes.width - listeningModes.spacing) / 2
            label: "push to talk"
            active: host.dialect.pttOn
            onClicked: host.dialect.setListening("ptt")
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: {
            if (host.dialect.wakeModelOptions().length === 0)
              return "No wake model is installed: run `omikomorebi-wire voice setup` in a terminal, then reopen this card. Always listen and push to talk work without one."
            if (host.dialect.wakeOn)
              return "The microphone is opened only to hear the phrase; a detected phrase runs the normal voxtype transcription. While the ear cannot run (a worker restarting) Always listen covers for it. Experimental: the model is local and the threshold is fine-tuned in Settings → Voice."
            if (host.dialect.pttOn)
              return "Hold " + host.dialect.pttKeyLabel() + " to record with Omi's own ear, release to send the phrase to the agent. voxtype still transcribes, but its own dictation keys and config are untouched. The key is bound in Hyprland only while this mode is on."
            if (host.dialect.alwaysOn)
              return "The microphone stays open while the character is idle: local VAD costs ~0.4% of a core; each detected phrase runs the normal voxtype transcription. Off by default."
            return "Off: the microphone is closed while the character is idle. All three hands-free modes listen to the same microphone, so picking one replaces the other."
          }
        }
        Row {
          width: parent.width
          visible: host.dialect.pttOn
          spacing: 6

          Field { dialect: host.dialect; 
            id: keyField
            width: parent.width - captureBtn.width - parent.spacing
            readOnly: true
            // Bound, never assigned: the daemon may canonicalise what it binds
            // (or refuse a taken one), and the field must show that truth.
            text: host.dialect.pttKeyLabel()
            placeholderText: "F8"
            // The field is read-only: a click starts listening for the chord
            // instead of inviting the Hyprland syntax to be typed by hand.
            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              enabled: !host.dialect.capturingKey
              onClicked: {
                host.dialect.capturingKey = true
                keyField.forceActiveFocus()
              }
            }
            Keys.onPressed: function (event) {
              if (!host.dialect.capturingKey) return
              // Escape backs out without closing the panel: the key handler
              // accepts it before the shell sees it.
              if (event.key === Qt.Key_Escape) {
                host.dialect.capturingKey = false
                event.accepted = true
                return
              }
              if (event.isAutoRepeat) {
                event.accepted = true
                return
              }
              var chord = KeyCapture.chord(event)
              if (chord !== "") {
                host.dialect.capturingKey = false
                host.dialect.setPttKey(chord)
              }
              // Modifiers alone are part of the chord: swallow them all so a
              // stray SUPER press cannot reach a compositor binding.
              event.accepted = true
            }
          }
          ChoiceBtn { dialect: host.dialect; 
            id: captureBtn
            label: "record"
            onClicked: {
              host.dialect.capturingKey = true
              keyField.forceActiveFocus()
            }
          }
        }
        Text {
          width: parent.width
          visible: host.dialect.pttOn
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Press “record”, then press the key or mouse button you want to hold (F8, ALT + F8, side button). F9 and Right Alt stay the system's dictation keys."
        }
        Text {
          width: parent.width
          visible: host.dialect.pttOn && host.dialect.ptt.enabled === true
                && host.dialect.ptt.bound === false
          wrapMode: Text.WordWrap
          color: host.dialect.accent
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Another binding already owns " + String(host.dialect.ptt.key || host.dialect.pttKeyLabel())
                + ", so Omi left it alone. Pick a free key."
        }
        Column {
          width: parent.width
          spacing: host.dialect.rowGap
          visible: host.dialect.wakeOn

          Row {
            width: parent.width
            spacing: 6
            Picker { dialect: host.dialect; 
              width: parent.width - wakeTestBtn.width - 6
              enabled: host.dialect.wakeModelOptions().length > 0
              tip: host.noWakeModelTip
              options: host.dialect.wakeModelOptions()
              currentIndex: host.dialect.wakeModelIndex(String(host.dialect.cfg("wakeword.model", "")))
              onActivated: function (index) {
                var opts = host.dialect.wakeModelOptions()
                if (index < 0 || index >= opts.length) return
                host.dialect.patch(host.dialect.nested("wakeword.model", String(opts[index].id)))
              }
            }
            // An action, not a mode: play streams the ear's live scores to the
            // journal for 30 s (the summary appears under the sliders); the
            // same control shows a stop square while the window is open.
            // Without a model there are no live scores to stream, so the
            // test greys out alongside the picker instead of failing later.
            PlayBtn { dialect: host.dialect; 
              id: wakeTestBtn
              running: host.dialect.wakeTesting
              enabled: host.dialect.wakeModelOptions().length > 0
              tip: host.noWakeModelTip
              onClicked: host.dialect.wakeTesting
                ? host.dialect.wakeTestStopRequested()
                : host.dialect.wakeTestRequested()
            }
          }
          Row {
            width: parent.width
            spacing: 8
            WakeSlider { dialect: host.dialect; 
              id: wakeThreshold
              width: parent.width - 56
              key: "wakeword.threshold"
              initial: 0.55
              decimals: 2
              from: 0.05
              to: 0.99
              stepSize: 0.05
            }
            Text {
              width: 48
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              text: Number(wakeThreshold.value).toFixed(2)
              color: host.dialect.foreground
              font.family: host.dialect.fontFamily
              font.pixelSize: host.dialect.fontPx(10)
            }
          }
          Row {
            width: parent.width
            spacing: 8
            WakeSlider { dialect: host.dialect; 
              id: wakeSilence
              width: parent.width - 56
              key: "wakeword.vad.min_silence_ms"
              initial: 1800
              decimals: 0
              from: 400
              to: 5000
              stepSize: 100
            }
            Text {
              width: 48
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              text: Math.round(wakeSilence.value) + " ms"
              color: host.dialect.foreground
              font.family: host.dialect.fontFamily
              font.pixelSize: host.dialect.fontPx(10)
            }
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
            font.family: host.dialect.fontFamily
            font.pixelSize: host.dialect.fontPx(10)
            text: "Threshold is the score a phrase must reach; silence is how long a pause ends the command."
          }
          Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
            font.family: host.dialect.fontFamily
            font.pixelSize: host.dialect.fontPx(10)
            text: {
              var info = host.dialect.wake || ({})
              if (info.detail)
                return "Unavailable: " + info.detail + " — run `omikomorebi-wire voice setup` in a terminal, then reopen this card."
              if (info.last_error)
                return "Last error: " + info.last_error
              if (info.armed)
                return "Armed: say the phrase. " + (info.wakes || 0) + " wake(s) so far. Play logs the live scores for 30 s."
              return "Starting the ear…"
            }
          }
          Text {
            width: parent.width
            visible: host.dialect.wakeTest
                     && host.dialect.wakeTest.samples !== undefined
            wrapMode: Text.WordWrap
            color: Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.75)
            font.family: host.dialect.fontFamily
            font.pixelSize: host.dialect.fontPx(10)
            text: {
              var t = host.dialect.wakeTest || ({})
              var base = (t.samples || 0) + " samples · median "
                         + Number(t.median || 0).toFixed(2)
                         + " · max " + Number(t.max || 0).toFixed(2)
                         + " · " + (t.wakes || 0) + " wake(s)"
              if (t.active)
                return "Listening… " + (t.seconds_left || 0) + " s left · " + base
              return "Test: " + base
            }
          }
        }}
