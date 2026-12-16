pragma ComponentBehavior: Bound

// The socket to the bridge daemon, and the avatar verbs it pushes.
//
// The panel draws everything itself; this is one local socket and a handful
// of properties. The daemon speaks NDJSON, one verb per line:
//
//   state <name>        the shared vocabulary (idle, listening, …)
//   mood <name>         a kit reaction (success, wink, shy, …)
//   move <x> <y>        where Omi should sit, in screen pixels
//   pointer <x> <y>     the global cursor, for the eyes
//   tick                a clock nudge (the avatar keeps its own time)
//   tts:play {json}     audio playing: {file, envelope:[…]}
//   bubble:<text>       what the companion says on screen
//   starthidden <0|1>   the boot answer: stay hidden when the shell starts?
//
// Reconnection recreates the Socket rather than re-setting `connected`: a
// failed connect leaves a dead QLocalSocket, and asking it to connect again is
// a no-op (the pattern omavoice and quickshell.spotify both use).

import QtQuick
import Quickshell
import Quickshell.Io

Item {
  id: root

  property bool wanted: false
  readonly property bool connected: socketLoader.item ? socketLoader.item.connected === true : false

  property string socketPath: Quickshell.env("XDG_RUNTIME_DIR") + "/omikomorebi.sock"

  // Pushed state. `offline` until the daemon says otherwise.
  property string omiState: "offline"
  property string mood: ""
  property string bubble: ""

  // Settings the daemon pushes (or answers with): Omi's size, the two
  // mutes, and the whole config for the settings card.
  property int omiSize: 240
  property bool mutedListen: false
  property bool mutedVoice: false
  property string ink: "theme"
  property string avatar: "ghostmi"
  property var settings: ({})

  // Ambient state pushed by the daemon: music gets a face, video/fullscreen
  // makes Omi step aside, and the motion style picks the physics preset.
  property string media: "none"
  property bool vanish: false
  // OpenCode is parked on a permission request: the bubble stays up and the
  // bar pulses until it is answered.
  property bool permissionPending: false
  property string motion: "calm"
  property bool motionOn: true
  property bool alwaysListening: false
  property string musicMode: "party"

  // Startup visibility: the daemon replays config.start_hidden on hello, so
  // the overlay waits for that one line before deciding to show Omi (it shows
  // anyway when the daemon does not answer — visible is the default).
  property bool startHidden: false
  property bool startupKnown: false

  // The global cursor, pushed by the gaze loop. Only used to aim the eyes:
  // the overlay's input mask cannot see the pointer off the character.
  property real pointerX: -1
  property real pointerY: -1

  // The agent list Omarchy knows, as described by a config reply; the
  // settings card renders it (nothing here decides which agent is used).
  property var agents: []
  // The piper voices the daemon found and whether piper is installed at all:
  // the settings card's voice picker is a view of this machine.
  property var voices: []
  property bool piperInstalled: false
  // Kokoro is a worker plus downloaded assets; the reply says whether the
  // provisioner has run, which voices it recorded, and what is missing.
  // voxtype's own whisper model: the hearing language can only work if that
  // model is multilingual (a `.en` one is English-only).
  property var voxtype: ({})
  // The active voxtype engine's language key, choices and open flag, from the
  // same reply. The hearing picker shows what this engine can actually hear.
  property var voxtypeLanguage: ({})
  // Whether voxtype's binary exists: the cards offer Omarchy's dictation
  // installer while it is missing, and the language picker says why it
  // cannot transcribe a non-English phrase yet.
  property bool voxtypeInstalled: false
  property var kokoroVoices: []
  property bool kokoroReady: false
  property string kokoroNote: ""
  // Pocket's pinned catalog and install note, from the same config reply.
  property var pocketVoices: []
  property bool pocketReady: false
  property string pocketNote: ""
  // The push-to-talk key's live state ({enabled, key, bound}), only while the
  // mode is on; the key is the one actually configured on this machine.
  property var ptt: ({})
  // The wake ear's state and the models it can offer, from the same reply.
  property var wake: ({})
  property var wakeModels: []
  // The calibration window's live summary (`wake test`): samples, median,
  // max and the wakes it heard, pushed once a second while it runs.
  property var wakeTest: ({})

  // The desktop's own release (`omarchy version`), replayed on hello: the
  // About card prints it and the issue link pre-fills it. Empty when the
  // daemon cannot read it; the card then omits the row.
  property string omarchyVersion: ""

  // The skill links (~/.agents/skills), as the daemon describes them. The
  // settings card renders the rows and the shared ~/.agents directory.
  property var skills: []
  property string skillsNotice: ""
  property bool skillsFailed: false

  // The agent chat: the active opencode session's transcript, plus whatever
  // the daemon last had to say about reaching it.
  property var chat: ({})
  property string chatNotice: ""
  property string chatSignature: ""

  // Whether this connection has announced itself. `hello` is deferred: the
  // Socket's connection signal fires while the Loader has not handed out
  // `.item` yet, so sending from the handler writes into nothing.
  property bool registered: false
  // True once the deferred hello has gone out. A ctl line sent before it
  // would make the daemon treat this connection as a one-shot ctl client.
  property bool announced: false
  // The open panels, replayed after hello so a reconnect never loses them.
  property var openPanels: ({})

  signal moved(real x, real y)
  signal pointerMoved(real x, real y)
  signal bubbleReceived(string text)
  signal ttsPlay(string file, var envelope, real duration)
  signal chatUpdated(var payload)

  function send(line) {
    const socket = socketLoader.item
    if (!socket || !socket.connected) return false
    socket.write(line + "\n")
    socket.flush()
    return true
  }

  function say(text) { return send("bubble:" + text) }

  // Settings card helpers: the daemon answers JSON on this same connection.
  function requestConfig() { return send(JSON.stringify({cmd: "config"})) }
  function setConfig(patch) { return send(JSON.stringify({cmd: "config set", patch: patch})) }
  // Onboarding is companion-owned: a config patch cannot write it. The wizard
  // finishes through this verb so a restart does not reopen setup.
  function setupDone() { return send(JSON.stringify({cmd: "setup done"})) }
  // Open Omarchy's menu on the default-agent rows; the pick is made there.
  function pickAgent() { return send(JSON.stringify({cmd: "agent pick"})) }
  // The skill links: status, connect/disconnect, install Mocchi's pack.
  function skillsGet() { return send(JSON.stringify({cmd: "skills", action: "status"})) }
  function skillLink(id) { return send(JSON.stringify({cmd: "skills", action: "link", id: id})) }
  function skillUnlink(id) { return send(JSON.stringify({cmd: "skills", action: "unlink", id: id})) }
  function skillsInstall() { return send(JSON.stringify({cmd: "skills", action: "install"})) }
  function setMuted(listen, voice) {
    const payload = {cmd: "mute"}
    if (listen !== undefined) payload.listen = listen
    if (voice !== undefined) payload.voice = voice
    return send(JSON.stringify(payload))
  }
  function setSize(size) { return send(JSON.stringify({cmd: "size", size: size})) }
  function setPanel(name, open) {
    const key = String(name)
    if (open === true) root.openPanels[key] = true
    else delete root.openPanels[key]
    if (!root.announced) return false
    return send(JSON.stringify({cmd: "panel", name: key, open: open === true}))
  }
  function flushPanels() {
    for (const name in root.openPanels)
      send(JSON.stringify({cmd: "panel", name: name, open: true}))
    return true
  }
  function testVoice() { return send(JSON.stringify({cmd: "tts test"})) }
  // The stop side of the settings card's play/stop controls: `cancel` ends
  // whatever the daemon is saying or listening to, `wake stop` closes the
  // calibration window early.
  function cancel() { return send(JSON.stringify({cmd: "cancel"})) }
  // Not named `wakeTest`: that is the pushed result property above, and a
  // property shadows a function of the same name, so the call threw.
  function startWakeTest() { return send(JSON.stringify({cmd: "wake", action: "test"})) }
  function stopWakeTest() { return send(JSON.stringify({cmd: "wake", action: "stop"})) }
  function place(x, y) {
    return send(JSON.stringify({cmd: "place", x: Math.round(x), y: Math.round(y)}))
  }
  function chatHistory(limit, full) {
    return send(JSON.stringify({
      cmd: "chat", action: "history", limit: limit || 30, full: full === true
    }))
  }
  function chatSend(text) {
    return send(JSON.stringify({cmd: "chat", action: "send", text: text}))
  }
  function chatReset() { return send(JSON.stringify({cmd: "chat", action: "reset"})) }
  function chatCancel() { return send(JSON.stringify({cmd: "chat", action: "cancel"})) }
  function chatCopy(text) {
    return send(JSON.stringify({cmd: "chat", action: "copy", text: text}))
  }
  function chatSelection(mode) {
    return send(JSON.stringify({cmd: "chat", action: "selection", mode: mode}))
  }
  function chatPermission(id, decision) {
    return send(JSON.stringify({cmd: "chat", action: "permission", id: id, decision: decision}))
  }

  function handleLine(raw) {
    const line = String(raw || "").trim()
    if (line === "" || line === "tick") return
    if (line.indexOf("pointer ") === 0) {
      const parts = line.split(" ")
      const px = Number(parts[1]), py = Number(parts[2])
      if (isFinite(px) && isFinite(py)) {
        root.pointerX = px
        root.pointerY = py
        root.pointerMoved(px, py)
      }
      return
    }
    if (line.indexOf("state ") === 0) { root.omiState = line.substring(6).trim(); return }
    if (line.indexOf("permission ") === 0) {
      root.permissionPending = line.substring(11).trim() === "1"
      return
    }
    if (line.indexOf("mood ") === 0) { root.mood = line.substring(5).trim(); return }
    if (line.indexOf("bubble:") === 0) {
      root.bubble = line.substring(7)
      root.bubbleReceived(root.bubble)
      return
    }
    if (line.indexOf("move ") === 0) {
      const parts = line.split(/\s+/)
      const x = Number(parts[1]), y = Number(parts[2])
      if (isFinite(x) && isFinite(y)) root.moved(x, y)
      return
    }
    if (line.indexOf("size ") === 0) {
      const value = Number(line.substring(5))
      if (isFinite(value) && value > 0) root.omiSize = Math.round(value)
      return
    }
    if (line.indexOf("mute listen ") === 0) {
      root.mutedListen = line.substring(12).trim() === "1"
      return
    }
    if (line.indexOf("mute voice ") === 0) {
      root.mutedVoice = line.substring(11).trim() === "1"
      return
    }
    if (line.indexOf("ink ") === 0) {
      root.ink = line.substring(4).trim() || "theme"
      return
    }
    if (line.indexOf("avatar ") === 0) {
      root.avatar = line.substring(7).trim() || "ghostmi"
      return
    }
    if (line.indexOf("media ") === 0) {
      root.media = line.substring(6).trim() || "none"
      return
    }
    if (line.indexOf("vanish ") === 0) {
      root.vanish = line.substring(7).trim() === "1"
      return
    }
    if (line.indexOf("always ") === 0) {
      root.alwaysListening = line.substring(7).trim() === "1"
      return
    }
    if (line.indexOf("waketest ") === 0) {
      try {
        root.wakeTest = JSON.parse(line.substring(9))
      } catch (error) {
        console.warn("omikomorebi: bad waketest line: " + line)
      }
      return
    }
    if (line.indexOf("wake ") === 0) {
      // The armed flag changes without a config round-trip (a mute, a panel,
      // a crash); the rest of the status comes with the next config reply.
      root.wake = Object.assign({}, root.wake, {
        armed: line.substring(5).trim() === "1"
      })
      return
    }
    if (line.indexOf("motionon ") === 0) {
      root.motionOn = line.substring(9).trim() === "1"
      return
    }
    if (line.indexOf("motion ") === 0) {
      root.motion = line.substring(7).trim() || "calm"
      return
    }
    if (line.indexOf("musicmode ") === 0) {
      root.musicMode = line.substring(10).trim() || "party"
      return
    }
    if (line.indexOf("starthidden ") === 0) {
      root.startHidden = line.substring(12).trim() === "1"
      root.startupKnown = true
      return
    }
    if (line.indexOf("omarchy ") === 0) {
      root.omarchyVersion = line.substring(8).trim()
      return
    }
    if (line.charAt(0) === "{") {
      try {
        const reply = JSON.parse(line)
        if (reply && reply.chat === true) {
          if (reply.messages !== undefined) {
            const msgs = reply.messages || []
            const last = msgs.length ? msgs[msgs.length - 1] : null
            const sig = String(msgs.length) + ":" + (reply.busy === true) + ":"
              + (last ? String(last.role || "") + ":" + String(last.text || "").length + ":"
                      + String(last.text || "").slice(0, 24) : "") + ":"
              // The pending list is part of the signature: a second request
              // can arrive while the transcript is unchanged, and without it
              // the card would keep showing the old (gone) rows.
              + (reply.permissions || []).map((p) => String((p && p.id) || "")).join(",")
            root.chatNotice = reply.ok ? "" : String(reply.error || "")
            if (sig !== root.chatSignature) {
              root.chatSignature = sig
              root.chat = reply
              root.chatUpdated(reply)
            }
          } else if (reply.permissions !== undefined) {
            // A permission reply carries the pending list that remains:
            // apply it at once, so a resolved row is not clickable until the
            // next poll, and a resolved click clears any stale notice.
            root.chat = Object.assign({}, root.chat, {
              permissions: reply.permissions || [],
            })
            root.chatNotice = reply.ok ? "" : String(reply.error || "")
          } else if (!reply.ok) {
            root.chatNotice = String(reply.error || "chat failed")
          }
          return
        }
        if (reply && reply.skillsReply === true) {
          if (reply.skills) root.skills = reply.skills
          root.skillsFailed = reply.ok !== true
          root.skillsNotice = reply.ok
            ? String(reply.note || "")
            : String(reply.error || "the skill change failed")
          return
        }
        if (reply && reply.ok) {
          if (reply.config) {
            root.settings = reply.config
            if (reply.config.ink) root.ink = String(reply.config.ink)
            root.voxtype = reply.voxtype || ({})
            root.voxtypeLanguage = reply.voxtype_language || ({})
            if (reply.voxtype_installed !== undefined)
              root.voxtypeInstalled = reply.voxtype_installed === true
            if (reply.config.avatar) root.avatar = String(reply.config.avatar)
          }
          if (reply.agents) root.agents = reply.agents
          if (reply.voices) root.voices = reply.voices
          if (reply.piper_installed !== undefined)
            root.piperInstalled = reply.piper_installed === true
          if (reply.kokoro_voices) root.kokoroVoices = reply.kokoro_voices
          if (reply.kokoro_ready !== undefined)
            root.kokoroReady = reply.kokoro_ready === true
          if (reply.kokoro_health)
            root.kokoroNote = String(reply.kokoro_health.detail || "")
          if (reply.pocket_voices) root.pocketVoices = reply.pocket_voices
          if (reply.pocket_ready !== undefined)
            root.pocketReady = reply.pocket_ready === true
          if (reply.pocket_health)
            root.pocketNote = String(reply.pocket_health.detail || "")
          root.ptt = reply.ptt || ({})
          if (reply.wake) root.wake = reply.wake
          if (reply.wake_models) root.wakeModels = reply.wake_models
          // Mute state arrives only as `mute ...` pushes (the effective
          // values: baseline OR any hold); no reply sets it here.
          if (reply.size) root.omiSize = Math.round(reply.size)
        }
      } catch (e) { /* a pushed verb that looked like JSON: ignore */ }
      return
    }
    if (line.indexOf("tts:play") === 0) {
      const body = line.substring(8).trim()
      if (body === "") return
      try {
        const payload = JSON.parse(body)
        root.ttsPlay(String(payload.file || ""), payload.envelope || [],
                     Number(payload.duration) || 0)
      } catch (e) {
        console.warn("omikomorebi: bad tts:play line: " + body)
      }
    }
  }

  Component {
    id: socketComponent

    Socket {
      path: root.socketPath
      connected: true
      parser: SplitParser {
        splitMarker: "\n"
        onRead: function (line) { root.handleLine(line) }
      }
      onConnectionStateChanged: {
        if (connected) {
          root.reconnectAttempt = 0
          if (!root.registered) {
            root.registered = true
            Qt.callLater(function () {
              root.send("hello")
              // The overlay needs the config (and the onboarding flag) before
              // it can decide whether to open the first-run wizard.
              root.send(JSON.stringify({cmd: "config"}))
              // Only now is this an avatar connection; replay the panel state.
              root.announced = true
              root.flushPanels()
            })
          }
        } else {
          root.registered = false
          root.announced = false
          if (root.wanted) root.omiState = "offline"
          // A request cannot outlive the connection that asked for it: the
          // bubble and the bar clear rather than wait on a dead daemon.
          root.permissionPending = false
        }
      }
    }
  }

  property int reconnectAttempt: 0

  Loader {
    id: socketLoader
    active: false
    sourceComponent: socketComponent
  }

  Timer {
    id: reconnectTimer
    interval: Math.min(2000, 200 + root.reconnectAttempt * 250)
    repeat: true
    triggeredOnStart: true
    running: root.wanted && !root.connected
    onTriggered: {
      root.reconnectAttempt = Math.min(8, root.reconnectAttempt + 1)
      socketLoader.active = false
      socketLoader.active = true
    }
  }

  onWantedChanged: {
    if (!wanted) {
      socketLoader.active = false
      root.registered = false
      root.announced = false
      root.omiState = "offline"
      root.bubble = ""
    }
  }
}
