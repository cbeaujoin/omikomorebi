pragma ComponentBehavior: Bound

// Omikomorebi — the desktop companion overlay.
//
// The product entry point. The Omarchy host injects `shell` and `manifest`,
// calls open(payload) when the companion is summoned, close() when it is
// hidden, and reads `opened` back. Omi is drawn right here in QML — no
// renderer process: the panel is a transparent overlay-layer surface, the
// avatar fills its bottom box, and the bridge daemon drives it over one local
// socket.
//
// Gestures on Omi (the surface's input region is Omi's own box, so the
// desktop stays click-through everywhere else):
//   left-drag        move (the gooey grab: the body stretches toward the drag)
//   ctrl+left-drag   precise move (no stretch)
//   right-drag       resize (snaps on release)
//   wheel            resize one step
//   right-click      menu
//   middle-click     mute listening
//   left-click       poke
//
// The window is one full-screen transparent layer surface and Omi is an item
// inside it, not the surface itself. That is what makes dragging 1:1: a
// Wayland client never learns the pointer's screen position, only its position
// relative to its own surface. When the surface moved under the pointer, each
// motion event's delta had already been eaten by that movement (Omi crawled
// at half speed and stuttered). With the surface pinned to the screen, mouse
// coordinates are screen coordinates, so Omi follows the pointer exactly.

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.Commons as Commons
import "vendor/avatars/kits.js" as Kits
import "qml/plugins"
import "qml/plugins/avatar"
import "qml/plugins/cards"
import "qml/plugins/PanelLayout.js" as PanelLayout
import "qml/plugins/BubbleLayout.js" as BubbleLayout
import "qml/plugins/Size.js" as Size
import "qml/plugins/avatar/Gaze.js" as Gaze

Item {
  id: root

  // Injected by the shell host on load.
  property var shell: null
  property var manifest: null

  // The host reads this back; without it `toggle` desyncs after the first open.
  property bool opened: false
  property bool settingsOpen: false
  property bool menuOpen: false
  property bool chatOpen: false
  // The chat as a normal window instead of the docked card beside Omi.
  property bool chatPopout: false
  // The way out when the selected agent has no headless mode (or is not
  // installed): hand the draft to Omarchy's launcher, which opens the system
  // default agent in a terminal. Only offered when that default can run.
  readonly property var defaultAgentRow: {
    const list = client.agents || []
    for (let i = 0; i < list.length; i++)
      if (list[i] && list[i].default === true) return list[i]
    return null
  }
  readonly property var selectedAgentRow: {
    const list = client.agents || []
    for (let i = 0; i < list.length; i++)
      if (list[i] && list[i].selected === true) return list[i]
    return null
  }
  readonly property bool terminalAvailable:
    !!root.defaultAgentRow && root.defaultAgentRow.installed === true
    && (!root.selectedAgentRow || root.selectedAgentRow.drivable !== true
        || root.selectedAgentRow.installed !== true)
  readonly property string terminalAgent:
    root.defaultAgentRow ? String(root.defaultAgentRow.name || root.defaultAgentRow.id) : ""
  property bool setupOpen: false
  // The first-run wizard is offered once per run (and only until onboarded).
  property bool setupShown: false

  // Startup visibility. On load the overlay connects once to ask the daemon
  // for config.start_hidden (replayed as `starthidden 1` on hello), then
  // shows Omi unless the user asked him to stay hidden. A daemon that does
  // not answer within the grace period means "show": visible is the default.
  property bool booting: true

  Component.onCompleted: {
    // Omarchy has no installer step: on the first load, link the CLI and the
    // user service. The helper is idempotent and respects `service-off`, so a
    // shell restart re-checks it without ever fighting the user.
    const wire = Qt.resolvedUrl("bin/omikomorebi-wire").toString().replace(/^file:\/\//, "")
    Quickshell.execDetached([wire, "auto"])
  }

  Timer {
    id: bootTimer
    interval: 2500
    running: root.booting
    onTriggered: root.finishBoot()
  }

  function finishBoot() {
    if (!root.booting) return
    root.booting = false
    if (!client.startHidden) root.open({})
  }

  // Where Omi's own box sits on screen, in global pixels. Driven by the
  // daemon's `move <x> <y>` verb, spring-eased in between. While the user
  // drags Omi the spring is off: the pointer leads, the body follows.
  property real omiX: 1100
  property real omiY: 520
  // Where Omi is headed, without the spring: the latest `move` or drag
  // position. The overlay's screen follows this, not the eased omiX/omiY, so
  // a move to another monitor switches the surface once instead of mid-flight.
  property real spotX: 1100
  property real spotY: 520
  property bool grabbed: false
  // Motion personalities: the spring that carries Omi between perches, the
  // gooey stretch under a drag, and the squash on landing.
  readonly property var motionProfiles: ({
    "calm": {
      spring: 2.2, damping: 0.26,
      goo: 0.014, gooMax: 0.20,
      squashX: 0.93, squashY: 1.09,
      stretchSpring: 1.3, stretchDamping: 0.22
    },
    "bouncy": {
      spring: 4.2, damping: 0.17,
      goo: 0.022, gooMax: 0.28,
      squashX: 0.84, squashY: 1.20,
      stretchSpring: 1.5, stretchDamping: 0.18
    },
    "jelly": {
      spring: 2.4, damping: 0.10,
      goo: 0.034, gooMax: 0.42,
      squashX: 0.78, squashY: 1.28,
      stretchSpring: 1.1, stretchDamping: 0.08
    },
    "rolling": {
      spring: 3.0, damping: 0.22,
      goo: 0.018, gooMax: 0.24,
      squashX: 0.88, squashY: 1.14,
      stretchSpring: 1.4, stretchDamping: 0.20
    },
    // No travel: the Behavior is off, the box is set directly, and the grab
    // stretch is zeroed. The demo still plays so the chosen style is testable.
    "teleport": {
      instant: true,
      spring: 30, damping: 1.0,
      goo: 0, gooMax: 0,
      squashX: 1, squashY: 1,
      stretchSpring: 3, stretchDamping: 1
    },
    // Matrix, stylized: a crisp near-critical glide, barely any stretch.
    "matrix-stylized": {
      spring: 7.0, damping: 0.9,
      goo: 0.004, gooMax: 0.05,
      squashX: 0.98, squashY: 1.02,
      stretchSpring: 2.0, stretchDamping: 0.9
    },
    // Matrix, particles: a loose underdamped shimmy, the body stretching
    // and settling like scattered points.
    "matrix-particle": {
      spring: 3.4, damping: 0.08,
      goo: 0.045, gooMax: 0.5,
      squashX: 0.72, squashY: 1.32,
      stretchSpring: 0.8, stretchDamping: 0.05
    }
  })
  readonly property string avatar: String(client.avatar || Kits.defaultAvatar)
  readonly property var avatarApp:
    Kits.apps[root.avatar] || Kits.apps[Kits.defaultAvatar] || ({})
  // A full-motion pack may squash, stretch, CRT and glitch; Omi may not.
  readonly property bool fullMotion:
    String(((avatarApp.capabilities) || {}).motion_styles || "full") === "full"
  // A pack may ask for the occasional full turn (Ghostmi does).
  readonly property bool avatarTurn:
    ((avatarApp.capabilities) || {}).turn === true
  // The eyes may follow the pointer; the daemon feeds its global position
  // because the overlay's input mask only covers the character.
  readonly property bool eyesFollow: {
    const settings = client.settings || {}
    return settings.eyes_follow !== false
  }
  // A card (settings, chat, the wizard), the menu, or sleep replaces/hides the
  // face the eyes are drawn on. The gaze rests while any of them holds instead
  // of tracking a pointer the user is not looking at.
  readonly property bool gazePaused:
    Gaze.paused(root.settingsOpen, root.chatOpen, root.menuOpen,
                root.setupOpen, client.omiState)
  // What actually moves him. A stored non-compliant style falls back to the
  // nearest position spring for Omi without rewriting the setting.
  readonly property string motionName: {
    const style = String(client.motion || "calm")
    if (root.fullMotion) return style
    if (style === "jelly" || style === "matrix-stylized" || style === "matrix-particle")
      return "bouncy"
    // The CRT jump is full-motion only too, so teleport degrades with rolling.
    if (style === "rolling" || style === "teleport") return "calm"
    return style
  }
  readonly property var motion: {
    const base = motionProfiles[root.motionName] || motionProfiles.calm
    if (root.fullMotion) return base
    // Omi is position-only: keep the spring, drop every deformation.
    return {
      spring: base.spring, damping: base.damping, instant: base.instant === true,
      goo: 0, gooMax: 0, squashX: 1, squashY: 1,
      stretchSpring: 3, stretchDamping: 1
    }
  }

  // A demo of the current motion personality: stretch like a drag, launch to
  // one side with the style's spring, and settle back. The daemon's moves are
  // ignored while it runs.
  property bool demoActive: false
  property real demoX: 0
  property real demoY: 0

  // Teleport: the CRT line. `crt` is the face's height scale (1 = full,
  // 0.04 = the beam); the target waits for the collapse, then the box jumps
  // and reopens from the line. Other styles use the spring.
  property real crt: 1
  property var crtTarget: null
  property bool crtBusy: false

  function moveOmi(x, y) {
    root.spotX = x
    root.spotY = y
    if (client.motion === "teleport" && client.motionOn && !root.grabbed
        && root.fullMotion) {
      root.crtTarget = [x, y]
      if (!root.crtBusy) {
        root.crtBusy = true
        crtJump.restart()
      }
      return
    }
    root.omiX = x
    root.omiY = y
  }

  SequentialAnimation {
    id: crtJump
    NumberAnimation {
      target: root; property: "crt"; to: 0.04; duration: 110
      easing.type: Easing.InQuad
    }
    ScriptAction {
      script: {
        if (root.crtTarget) {
          root.omiX = root.crtTarget[0]
          root.omiY = root.crtTarget[1]
        }
      }
    }
    NumberAnimation {
      target: root; property: "crt"; to: 1; duration: 170
      easing.type: Easing.OutQuad
    }
    ScriptAction { script: { root.crtBusy = false } }
  }

  function demoMotion() {
    if (root.demoActive) return
    root.demoActive = true
    root.demoX = root.omiX
    root.demoY = root.omiY
    if (!root.grabbed && !root.motion.instant) omi.grabMove(90, 18)
    demoReleaseTimer.restart()
    demoOutTimer.restart()
    demoEndTimer.restart()
  }

  Timer {
    id: demoReleaseTimer
    interval: 160
    onTriggered: omi.grabRelease()
  }
  Timer {
    id: demoOutTimer
    interval: 220
    onTriggered: {
      const right = root.screenX + root.screenW
      const room = root.demoX + 240 + root.omiSize <= right - 8
      const target = Math.max(root.screenX + 8, Math.min(right - root.omiSize - 8,
        root.demoX + (room ? 240 : -240)))
      if (client.motion === "rolling") omi.roll(target - root.omiX)
      root.moveOmi(target, root.omiY)
      if (!root.motion.instant) omi.squash()
      demoBackTimer.restart()
    }
  }
  Timer {
    id: demoBackTimer
    interval: 900
    onTriggered: root.moveOmi(root.demoX, root.demoY)
  }
  Timer {
    id: demoEndTimer
    interval: 2200
    onTriggered: {
      root.moveOmi(root.demoX, root.demoY)
      root.demoActive = false
    }
  }

  Behavior on omiX { enabled: !root.grabbed && client.motionOn && !root.motion.instant; SpringAnimation { spring: root.motion.spring; damping: root.motion.damping; epsilon: 0.5 } }
  Behavior on omiY { enabled: !root.grabbed && client.motionOn && !root.motion.instant; SpringAnimation { spring: root.motion.spring; damping: root.motion.damping; epsilon: 0.5 } }

  // Omi's box, resizable (right-drag or the wheel).
  property int omiSize: 240

  property bool earContact: false
  property bool thinking: false
  property string bubbleText: ""

  // A pending permission takes over the bubble: it says what the agent is
  // waiting for, and it does not fade. Answering it hands the surface back to
  // the ordinary reply, which fades on its own clock.
  readonly property bool permissionPending:
    client ? Boolean(client.permissionPending) : false
  readonly property string bubbleLine:
    root.permissionPending ? "Can I run that?" : root.bubbleText

  // The bubble fades after a reading pause scaled to the reply's length. It
  // stays while Omi is speaking, then fades once the audio is done. A new
  // line (even the same text) resets the clock and fades back in.
  property real bubbleOpacity: 0
  readonly property int bubbleReadMs:
    Math.min(15000, 2200 + root.bubbleLine.length * 55)
  readonly property bool bubbleShown:
    root.bubbleOpacity > 0.01 && root.bubbleLine !== ""

  function showBubble() {
    if (root.permissionPending) {
      bubbleTimer.stop()
      root.bubbleOpacity = 1
      return
    }
    bubbleTimer.stop()
    if (root.bubbleText === "") {
      root.bubbleOpacity = 0
      return
    }
    bubbleTimer.interval = root.bubbleReadMs
    root.bubbleOpacity = 1
    bubbleTimer.restart()
  }

  onPermissionPendingChanged: {
    if (root.permissionPending) {
      bubbleTimer.stop()
      root.bubbleOpacity = 1
    } else {
      root.showBubble()
    }
  }

  Timer {
    id: bubbleTimer
    interval: root.bubbleReadMs
    onTriggered: {
      if (root.permissionPending) return
      if (client.omiState === "speaking") {
        bubbleTimer.interval = 1200
        bubbleTimer.restart()
      } else {
        root.bubbleOpacity = 0
      }
    }
  }

  Behavior on bubbleOpacity {
    NumberAnimation { duration: 350; easing.type: Easing.InOutQuad }
  }

  // Nested inline components resolve these through `root`, not the singleton.
  readonly property color fg: Commons.Color.foreground
  readonly property color bg: Commons.Color.background
  readonly property color acc: Commons.Color.accent
  // The cards' error/recording colour and the shell's font, read once here.
  readonly property color urg: Commons.Color.urgent
  readonly property string fontFamily: Commons.Style.fontFamily
  readonly property real fontScale: Commons.Style.fontScale

  readonly property color inkColor: {
    const value = String(client.ink || "theme")
    return /^#[0-9a-fA-F]{6}$/.test(value) ? value : Commons.Color.accent
  }

  function maybeShowSetup() {
    if (!root.opened || root.setupShown) return
    var settings = client.settings || {}
    if (settings.onboarded === undefined) return  // config not loaded yet
    root.setupShown = true
    if (settings.onboarded === true) return
    root.setupOpen = true
    root.settingsOpen = false
    root.chatOpen = false
    root.menuOpen = false
    var character = String(((Kits.apps[root.avatar] || {}).name) || "your companion")
    root.bubbleText = "Hi! I'm " + character + " — let's set me up."
    root.showBubble()
  }

  function finishSetup(skipped) {
    // `onboarded` is read-only in `config set`; the daemon owns the flag and
    // records the plugin version with it, so setup returns only after an
    // actual update — not on every shell restart.
    client.setupDone()
    root.setupOpen = false
    if (!skipped) root.openChat()
  }

  onOpenedChanged: root.maybeShowSetup()
  // The settings card is a face the QML draws, but the daemon still pauses
  // roaming and the idle mood while it is up.
  // Every overlay panel pauses movement; the popped-out chat is a normal
  // window, so only the docked card counts. The client keeps the open set and
  // replays it after a reconnect.
  function syncPanels() {
    client.setPanel("settings", root.settingsOpen)
    client.setPanel("chat", root.chatOpen && !root.chatPopout)
    client.setPanel("menu", root.menuOpen)
    client.setPanel("setup", root.setupOpen)
  }

  onSettingsOpenChanged: root.syncPanels()
  onChatPopoutChanged: root.syncPanels()
  onMenuOpenChanged: root.syncPanels()
  onSetupOpenChanged: root.syncPanels()

  function open(payload) {
    var args = payload || {}
    if (typeof args === "string") {
      try { args = JSON.parse(args) } catch (e) { args = {} }
    }
    opened = true
    if (client) client.wanted = true
    // A previous Quit stopped the daemon to free its memory; summoning Omi
    // brings it back (the unit is a user service, so this needs no password).
    // The helper owns the rule: Settings → Daemon service → off stays off.
    const wire = Qt.resolvedUrl("bin/omikomorebi-wire").toString().replace(/^file:\/\//, "")
    Quickshell.execDetached([wire, "start"])
    if (args.settings === true) {
      setupOpen = false
      settingsOpen = true
      client.requestConfig()
      if (args.section) settingsCard.show(String(args.section))
    } else if (args.chat === true) {
      setupOpen = false
      openChat()
      if (args.popout === true) root.chatPopout = true
    } else if (args.about === true) {
      setupOpen = false
      settingsOpen = true
      settingsCard.show("about")
      client.requestConfig()
    }
    root.maybeShowSetup()
  }

  function close() {
    opened = false
    settingsOpen = false
    menuOpen = false
    chatOpen = false
    chatPopout = false
    setupOpen = false
    if (omi) omi.stopPlayback()
    root.bubbleText = ""
    root.showBubble()  // stop the bubble clock; the next open starts clean
  }

  function openChat() {
    menuOpen = false
    chatOpen = true
    // The chat is a panel, not the bubble's owner: the reply and its clock
    // stay as they are, so the bubble is still there when the panel closes.
    // The empty panel offers its starters from the skills rows, so ask for
    // them on the way in (a no-op when the daemon is still connecting).
    client.skillsGet()
  }

  function closeChat() {
    // Closing the panel leaves a live turn alone: the reply still bubbles and
    // the bar still cues it. Only Escape stops it, through the card's own
    // handler (the docked card) or the popout's shortcut, which cancel
    // before the panel closes.
    chatOpen = false
    chatPopout = false
  }

  // The chat actions, shared by the docked card and the popout window.
  function sendChat(text) {
    client.chatSend(text)
    chatPoll.restart()
  }

  function cancelChat() {
    client.chatCancel()
    chatPoll.restart()
  }

  function resetChat() {
    client.chatReset()
    chatPoll.restart()
  }

  function answerPermission(id, decision) {
    client.chatPermission(id, decision)
    chatPoll.restart()
  }

  function openSession() {
    // The same OpenCode session in its own TUI, in the workspace folder.
    // The session id was already validated by ChatCard.canOpen.
    const session = client.chat && client.chat.session
      ? String(client.chat.session.id) : ""
    const dir = String((client.settings || {}).agent_dir || "")
    if (!/^ses_[A-Za-z0-9_-]+$/.test(session) || dir === "") return
    // The daemon builds the launch and focuses the window: a second click
    // focuses the TUI instead of stacking another one on the desktop.
    client.send(JSON.stringify({cmd: "agent open", kind: "session"}))
  }

  function openTerminal(text) {
    // The hand-off for an agent the panel cannot drive: Omarchy's launcher
    // opens the terminal. `omarchy agent prompt` would seed the draft as one
    // argv element and pre-approve it whatever ask-before-acting says, and the
    // launcher takes no prompt on stdin, so the draft goes to the clipboard
    // through the daemon (stdin, never argv) and the session opens empty for
    // the user to paste it into.
    const prompt = String(text || "").trim()
    if (prompt !== "") client.chatCopy(prompt)
    client.send(JSON.stringify({cmd: "agent open", kind: "terminal"}))
    root.closeChat()
  }

  function quitOmi() {
    // Really free the resources: unmap the surface (close) and stop the
    // daemon. open() starts it again next time Omi is summoned.
    close()
    Quickshell.execDetached(["systemctl", "--user", "stop", "omikomorebi"])
  }

  function toggle() {
    if (opened) close()
    else open({})
  }

  function updateMouthHover(px, py) {
    if (root.grabbed) return
    if (root.setupOpen) {
      omi.hoverMouth = false
      return
    }
    omi.hoverMouth = omi.mouthHit(px - omi.x, py - omi.y)
  }

  // The eyes look toward the global pointer. A card, the menu or sleep rests
  // them (the face is a cog, covered, or asleep); the handler below re-aims
  // the moment the last of those releases, without waiting for the next push.
  function aimGaze(px, py) {
    if (!root.eyesFollow || root.gazePaused) {
      omi.lookCenter()
      return
    }
    omi.lookAtPoint(px, py, root.screenX, root.screenY,
                    Math.max(240, root.omiSize * 1.4))
  }

  onGazePausedChanged: {
    if (root.gazePaused) {
      omi.lookCenter()
    } else if (client.pointerX >= 0 && client.pointerY >= 0) {
      root.aimGaze(client.pointerX, client.pointerY)
    }
  }

  function applySize(px) {
    var size = Size.clamp(px)
    root.omiSize = size
    client.setSize(size)
  }

  Client {
    id: client
    // `booting` keeps the socket up long enough to learn start_hidden before
    // the first open/close decision.
    wanted: root.opened || root.booting

    onBubbleReceived: function (text) {
      root.bubbleText = text
      root.showBubble()
    }
    onOmiSizeChanged: if (!root.grabbed) root.omiSize = client.omiSize
    onOmiStateChanged: {
      root.earContact = client.omiState === "listening"
      root.thinking = client.omiState === "thinking" || client.omiState === "transcribing"
    }
    onMoved: function (x, y) {
      if (root.grabbed || root.demoActive) return
      if (client.motion === "rolling") omi.roll(x - root.omiX)
      root.moveOmi(x, y)
      if (!root.motion.instant) omi.squash()
    }
    onVanishChanged: {
      // Fullscreen/video: every Omi surface is hidden by its own `visible`
      // binding (Omi, menu, settings, About, chat). The open states survive,
      // so the panels come back when the video/fullscreen ends.
      if (client.vanish) root.menuOpen = false
    }
    onTtsPlay: function (file, envelope, duration) {
      root.thinking = false
      omi.playTts(envelope, duration)
    }
  }

  Connections {
    target: client
    // The first hello carries `starthidden`; that is the boot answer.
    function onStartupKnownChanged() { root.finishBoot() }
    // The config arrives just after hello; it carries `onboarded`.
    function onSettingsChanged() { root.maybeShowSetup() }
    // The gaze loop's global cursor, four times a second.
    function onPointerMoved(px, py) { root.aimGaze(px, py) }
  }

  // ------------------------------------------------------------------- panel

  // The screen frame, shared by Omi, the bubble and the cards: the monitor
  // Omi is on. The daemon places him on the focused monitor in global
  // coordinates, so the overlay goes where he is instead of staying on the
  // first screen (where a spot on monitor 2 was off its surface, and he
  // vanished). The screen holding his box's centre wins; between screens of
  // different sizes, the nearest. Keep this off `win.screen`: the window
  // binds its screen to this, so reading it back would be a binding loop.
  readonly property var screenInfo: {
    const screens = Quickshell.screens
    if (screens.length === 0) return null
    const cx = root.spotX + root.omiSize / 2
    const cy = root.spotY + root.omiSize / 2
    let best = screens[0]
    let bestDistance = Infinity
    for (let i = 0; i < screens.length; i++) {
      const s = screens[i]
      const dx = Math.max(s.x - cx, 0, cx - (s.x + s.width))
      const dy = Math.max(s.y - cy, 0, cy - (s.y + s.height))
      const distance = dx * dx + dy * dy
      if (distance < bestDistance) {
        best = s
        bestDistance = distance
      }
    }
    return best
  }
  readonly property int screenX: screenInfo ? screenInfo.x : 0
  readonly property int screenY: screenInfo ? screenInfo.y : 0
  readonly property int screenW: screenInfo && screenInfo.width > 0 ? screenInfo.width : 1920
  readonly property int screenH: screenInfo && screenInfo.height > 0 ? screenInfo.height : 1080

  // The bars' exclusive zones on this screen, {top, right, bottom, left} in
  // logical px: Hyprland's own monitor record (`reserved` is [left, top,
  // right, bottom]), the same numbers the daemon places Omi inside. Without
  // it, the old fixed 52 px top strip.
  readonly property var screenMonitor: screenInfo ? Hyprland.monitorFor(screenInfo) : null
  readonly property var screenInsets: {
    const ipc = root.screenMonitor ? root.screenMonitor.lastIpcObject : null
    const r = ipc ? ipc.reserved : null
    if (!r || r.length !== 4) return {top: 52, right: 0, bottom: 0, left: 0}
    return {top: r[1], right: r[2], bottom: r[3], left: r[0]}
  }
  // A bar can be moved, resized or hidden while the shell runs, and the
  // monitor record is only re-read on request: refresh it as a card opens.
  readonly property bool anyCardOpen: root.chatOpen || root.settingsOpen || root.setupOpen
  onAnyCardOpenChanged: {
    if (root.anyCardOpen) Hyprland.refreshMonitors()
  }

  // Omi on screen, in the same local frame the panel margins use.
  // Clamped to the screen frame: a spot can be outside this screen (a pushed
  // move from the monitor that was just removed), and drawing it there would
  // make Omi and his cards invisible until the daemon re-places him.
  readonly property int omiLocalX: Math.max(
    0, Math.min(root.screenW - root.omiSize, root.omiX - root.screenX))
  readonly property int omiLocalY: Math.max(
    0, Math.min(root.screenH - root.omiSize, root.omiY - root.screenY))

  // An output that leaves takes the layer surface with it, and a window whose
  // screen vanished is not recreated on the screen that now holds Omi: a
  // short hide remaps it (the window itself stays alive and connected).
  // Only a spot outside every remaining screen triggers this (the output it
  // was on is gone), so plugging a monitor in never flashes the overlay.
  property bool screenPulse: true
  function checkScreens() {
    const screens = Quickshell.screens
    if (screens.length === 0) return
    const cx = root.spotX + root.omiSize / 2
    const cy = root.spotY + root.omiSize / 2
    for (let i = 0; i < screens.length; i++) {
      const s = screens[i]
      if (cx >= s.x && cx < s.x + s.width && cy >= s.y && cy < s.y + s.height)
        return
    }
    root.screenPulse = false
    screenPulseTimer.restart()
  }
  Timer {
    id: screenPulseTimer
    interval: 150
    onTriggered: root.screenPulse = true
  }
  Connections {
    target: Quickshell
    function onScreensChanged() { root.checkScreens() }
  }

  // Panel layout. Where the chat, settings, and About cards sit relative to
  // Omi is pure math on Omi's box and the screen: it lives in
  // qml/plugins/PanelLayout.js, and this binding feeds it the live values, so
  // it re-evaluates as Omi moves or a panel opens or closes. The chat takes
  // one side of Omi; the settings takes the other side when there is room,
  // otherwise it stacks above or below the chat; About fills the remainder.
  readonly property var panelLayout: PanelLayout.layout({
    omiX: root.omiLocalX,
    omiY: root.omiLocalY,
    omiSize: root.omiSize,
    screenW: root.screenW,
    screenH: root.screenH,
    insets: root.screenInsets,
    chatOpen: root.chatOpen && !root.chatPopout,
    settingsOpen: root.settingsOpen
  })

  // Cards are sibling overlay-layer windows, so a bubble behind one cannot be
  // raised with `z`. Keep it clear of whichever panels are mapped instead; the
  // wizard reuses the settings frame. The popout is a normal window below the
  // overlay, so it needs no avoidance.
  readonly property var bubbleBlockers: {
    const boxes = []
    const add = (open, x, y, w, h) => {
      if (open) boxes.push({x: x, y: y, w: w, h: h})
    }
    add(root.settingsOpen || root.setupOpen,
        root.panelLayout.settingsX, root.panelLayout.settingsY,
        root.panelLayout.settingsW, root.panelLayout.settingsH)
    add(root.chatOpen && !root.chatPopout,
        root.panelLayout.chatX, root.panelLayout.chatY,
        root.panelLayout.chatW, root.panelLayout.chatH)
    return boxes
  }

  PanelWindow {
    id: win
    visible: root.opened && !client.vanish && root.screenPulse
    screen: root.screenInfo
    color: "transparent"

    WlrLayershell.namespace: "omikomorebi"
    WlrLayershell.layer: WlrLayer.Overlay
    // Only the menu needs keys: it takes the surface's focus while it is
    // open, and releases it (back to the window that had it) on close.
    WlrLayershell.keyboardFocus: root.menuOpen
      ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore

    // Full screen, always: the surface must not move while the pointer does.
    anchors { top: true; bottom: true; left: true; right: true }
    margins { top: 0; bottom: 0; left: 0; right: 0 }

    // Input over Omi, plus the speech bubble while it shows: a click on the
    // bubble opens the chat (`pressBubble` below), and `BubbleLayout` always
    // places it outside Omi's box, so a mask on the character alone sent that
    // click to the window underneath. The bubble sits beside the box, so
    // the mouth and the menu stay reachable. Everywhere else stays
    // click-through. While the menu is open the mask is the whole screen, so
    // its dismissal area sees every outside click.
    //
    // While a button is held on Omi (a drag, a right-drag resize) the mask is
    // the whole screen too. A drag moves the box, and the input region has to
    // reach the compositor before it follows: with continuous motion the
    // pointer crossed the edge of the region it pressed in and stopped
    // reporting motion, so Omi was left behind about half a box from where
    // the drag started. A whole-screen mask for the hold keeps every motion
    // and the release on this surface, whatever the compositor's grab rules.
    readonly property bool wholeScreenInput: root.menuOpen || pointer.pressed
    mask: Region {
      x: win.wholeScreenInput ? 0 : omi.x
      y: win.wholeScreenInput ? 0 : omi.y
      width: win.wholeScreenInput ? win.width : omi.width
      height: win.wholeScreenInput ? win.height : omi.height

      Region { item: root.bubbleShown ? bubble : null }
    }

    OmiAvatar {
      id: omi
      width: root.omiSize
      height: root.omiSize
      x: root.omiLocalX
      y: root.omiLocalY
      ink: root.inkColor
      avatar: root.avatar
      turnEnabled: root.avatarTurn
      status: client.omiState
      mood: client.mood
      muted: client.mutedListen
      attention: root.permissionPending
      media: client.media
      musicMode: client.musicMode
      motionStyle: root.fullMotion ? client.motion : ""
      crt: root.fullMotion ? root.crt : 1
      listeningMode: client.alwaysListening
      ambient: root.settingsOpen ? "settings" : ""
      hovered: pointer.containsMouse && pointer.overOmi
      grabbed: root.grabbed
      gooFactor: root.motion.goo
      gooMax: root.motion.gooMax
      squashX: root.motion.squashX
      squashY: root.motion.squashY
      stretchSpring: root.motion.stretchSpring
      stretchDamping: root.motion.stretchDamping
    }

    MouseArea {
      id: pointer
      anchors.fill: parent
      hoverEnabled: true
      acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
      cursorShape: root.grabbed ? Qt.ClosedHandCursor
                 : resizing ? Qt.SizeFDiagCursor
                 : overBubble ? Qt.PointingHandCursor
                 : overOmi ? Qt.OpenHandCursor
                 : Qt.ArrowCursor

      readonly property bool overOmi:
        mouseX >= omi.x && mouseX <= omi.x + omi.width &&
        mouseY >= omi.y && mouseY <= omi.y + omi.height
      readonly property bool overBubble:
        root.bubbleShown &&
        mouseX >= bubble.x && mouseX <= bubble.x + bubble.width &&
        mouseY >= bubble.y && mouseY <= bubble.y + bubble.height

      property int button: Qt.NoButton
      property real lastX: 0
      property real lastY: 0
      property real pressX: 0
      property real pressY: 0
      property real travelled: 0
      property bool precise: false
      property bool resizing: false
      property bool pressMouth: false
      property bool pressGear: false
      property bool pressMute: false
      property bool pressSpin: false
      property bool pressBubble: false
      property bool superHeld: false
      property int resizeStart: 240

      onPressed: function (mouse) {
        if (!overOmi) {
          if (mouse.button === Qt.LeftButton && overBubble) {
            pressBubble = true
            pressX = mouse.x
            pressY = mouse.y
          }
          return
        }
        root.updateMouthHover(mouse.x, mouse.y)
        button = mouse.button
        lastX = mouse.x
        lastY = mouse.y
        pressX = mouse.x
        pressY = mouse.y
        travelled = 0
        superHeld = (mouse.modifiers & Qt.MetaModifier) !== 0
        if (mouse.button === Qt.LeftButton) {
          root.grabbed = true
          // The first-run wizard owns the surface: its question is the next
          // turn, so the mouth must not open a chat underneath it.
          pressMouth = !root.setupOpen && omi.mouthHit(mouse.x - omi.x, mouse.y - omi.y)
          pressGear = omi.gearVisible && omi.gearHit(mouse.x - omi.x, mouse.y - omi.y)
          pressMute = omi.muteHit(mouse.x - omi.x, mouse.y - omi.y)
          pressSpin = omi.spinHit(mouse.x - omi.x, mouse.y - omi.y)
          precise = (mouse.modifiers & Qt.ControlModifier) !== 0
        } else if (mouse.button === Qt.RightButton) {
          resizeStart = root.omiSize
          resizing = false
        }
      }

      onPositionChanged: function (mouse) {
        if (pressBubble) return
        if (!pressed && !overOmi) {
          omi.hoverMouth = false
          return
        }
        root.updateMouthHover(mouse.x, mouse.y)
        if (!pressed) return
        var dx = mouse.x - lastX
        var dy = mouse.y - lastY
        if (button === Qt.LeftButton) {
          if (dx === 0 && dy === 0) return
          // mouse.x/y are screen coordinates (the surface is full screen and
          // fixed), so this is the pointer's own motion: 1:1, no feedback.
          // omiX/omiY are global: clamp to this screen's frame, not to 0.
          root.omiX = Math.max(root.screenX, Math.min(root.screenX + root.screenW - root.omiSize, root.omiX + dx))
          root.omiY = Math.max(root.screenY, Math.min(root.screenY + root.screenH - root.omiSize, root.omiY + dy))
          root.spotX = root.omiX
          root.spotY = root.omiY
          if (!precise) omi.grabMove(dx, dy)
          travelled += Math.abs(dx) + Math.abs(dy)
        } else if (button === Qt.RightButton) {
          const total = Math.abs(mouse.x - pressX) + Math.abs(mouse.y - pressY)
          if (total > 6) resizing = true
          if (resizing) {
            const grow = Math.max(mouse.x - pressX, mouse.y - pressY)
            root.omiSize = Size.clamp(resizeStart + Math.round(grow))
          }
        }
        lastX = mouse.x
        lastY = mouse.y
      }

      onReleased: function (mouse) {
        if (pressBubble) {
          const moved = Math.abs(mouse.x - pressX) + Math.abs(mouse.y - pressY)
          pressBubble = false
          if (moved < 6) root.openChat()
          return
        }
        if (mouse.button === Qt.LeftButton) {
          root.grabbed = false
          omi.grabRelease()
          if (travelled < 4 && !resizing) {
            // SUPER+left is Hyprland's window-move bind; the compositor owns
            // it, so a SUPER click on Omi is not a poke (or a chat).
            if (superHeld) {
              // nothing: the compositor gesture is not Omi's
            } else if (pressGear) {
              // The spinning settings wheel is the settings close button.
              root.settingsOpen = false
            } else if (pressMute) {
              // The red mark is the unmute button.
              client.setMuted(false, undefined)
            } else if (pressMouth) {
              omi.mouthBreath()
              if (root.chatOpen) root.closeChat()
              else root.openChat()
            } else if (pressSpin && omi.spinOnce()) {
              // The hem is the on-demand spin: it turns once instead of
              // poking. A drag from the same spot still moves the character;
              // a spin that cannot start (a mood, sleep, a panel) falls
              // through to the ordinary poke.
            } else {
              client.send("poke")
            }
          } else {
            client.place(root.omiX, root.omiY)
          }
        } else if (mouse.button === Qt.RightButton) {
          if (resizing) {
            // snap to whole steps on release
            root.applySize(Math.round(root.omiSize / 10) * 10)
          } else if (!root.setupOpen) {
            // The wizard is the only panel on screen; a menu over it would
            // offer a second way to change the same settings mid-question.
            root.menuOpen = !root.menuOpen
            // Fresh config for the rows: the voice ones follow tts/always.
            if (root.menuOpen) client.requestConfig()
          }
          resizing = false
        } else if (mouse.button === Qt.MiddleButton) {
          // The mute rows are held by the sleep itself, so a middle-click
          // while sleeping is a no-op, like the disabled rows.
          if (client.omiState !== "sleeping")
            client.setMuted(!client.mutedListen, undefined)
        }
        button = Qt.NoButton
      }

      onExited: {
        omi.hoverMouth = false
        pressBubble = false
      }
      onContainsMouseChanged: {
        if (!containsMouse) omi.hoverMouth = false
        else if (overOmi) root.updateMouthHover(mouseX, mouseY)
      }

      onCanceled: {
        root.grabbed = false
        resizing = false
        pressBubble = false
        pressSpin = false
        omi.grabRelease()
        button = Qt.NoButton
      }

      // Deltas add up to whole notches, and a touchpad swipe is one step
      // (Size.wheel); a horizontal scroll is not a resize.
      property var wheelState: ({})
      onWheel: function (wheel) {
        if (!overOmi) return
        const turn = Size.wheel(wheelState, wheel.angleDelta.y, wheel.phase)
        wheelState = turn.state
        if (turn.steps === 0) return
        let size = root.omiSize
        for (let i = 0; i < Math.abs(turn.steps); i++)
          size = Size.next(size, turn.steps)
        root.applySize(size)
      }
    }

    // The speech bubble: what the companion says on screen. It follows the
    // Omi's item position (the surface no longer moves with it).
    Rectangle {
      id: bubble
      visible: root.bubbleLine !== ""
      opacity: root.bubbleOpacity
      width: Math.min(root.omiSize - 16, Math.max(64, bubbleText.implicitWidth + 28))
      height: bubbleText.implicitHeight + 20
      // Top first, then bottom, right, left; the top clears the shell bar.
      // Open cards are overlay-layer siblings, so avoid their screen boxes
      // instead of relying on a z that cannot cross windows.
      readonly property var placement: BubbleLayout.place(
        { x: omi.x, y: omi.y, w: omi.width, h: omi.height },
        { w: root.screenW, h: root.screenH },
        { w: width, h: height },
        { gap: 10, edge: 8, topEdge: 60, avoid: root.bubbleBlockers })
      x: placement.x
      y: placement.y
      radius: 10
      color: Commons.Color.background
      border.width: 1
      border.color: Commons.Color.accent

      Text {
        id: bubbleText
        anchors.centerIn: parent
        width: Math.min(parent.width - 28, implicitWidth)
        text: root.bubbleLine
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
        color: Commons.Color.foreground
        font.family: Commons.Style.fontFamily
        font.pixelSize: Commons.Style.fontPx(12 / 12)
      }
    }

    // The right-click menu, drawn in this window (see OmiMenu.qml for why it
    // is not a window of its own). The rows and their actions are decided
    // below (the controller knows the client's state and the open/close
    // functions); OmiMenu is the pure view. Last child, so it sits above Omi,
    // the pointer area and the bubble.
    OmiMenu {
      id: menu
      anchors.fill: parent
      open: root.menuOpen
      omiX: omi.x
      omiY: omi.y
      omiSize: root.omiSize
      avoid: root.bubbleBlockers
      model: root.menuModel()
      onDismissed: root.menuOpen = false
      foreground: root.fg
      accent: root.acc
      background: root.bg
      onPicked: (action) => root.menuAction(action)
      onDismissRequested: root.menuOpen = false
    }
  }

  // -------------------------------------------------------------------- menu

  function menuModel() {
    // Order: agent turns, voice, status, then the app rows. The right-side
    // hint names the group ("agent", "voice"), as the old menu did for the
    // agent turns.
    //
    // The mute rows only exist for a path that is on: Mute voice needs a TTS
    // provider, and Mute listening needs Always listen. While Omi sleeps the
    // rows that remain are held by the sleep itself, so they are shown but not
    // clickable (the sleep's mutes win; see the daemon's voice/mutes.py).
    const sleeping = client.omiState === "sleeping"
    // Read the config the settings card renders, not a separate live flag:
    // the two must agree about which paths are on.
    const cfg = client.settings || ({})
    const voiceOn = cfg["tts"] !== "off"
    const listening = (cfg["listen"] || ({}))["always"] === true
                      || (cfg["wakeword"] || ({}))["enabled"] === true
    const rows = [
      {label: "Chat", hint: "agent", action: "chat"},
      {label: "Explain selection", hint: "agent", action: "explainSelection"},
      {label: "Summarize selection", hint: "agent", action: "summarizeSelection"}
    ]
    if (voiceOn)
      rows.push({label: client.mutedVoice ? "Unmute voice" : "Mute voice",
                 hint: "voice", action: "toggleVoice", enabled: !sleeping})
    if (listening)
      rows.push({label: client.mutedListen ? "Unmute listening" : "Mute listening",
                 hint: "voice", action: "toggleListen", enabled: !sleeping})
    rows.push({label: sleeping ? "Wake up" : "Sleep", action: "sleep"})
    rows.push({label: "Hide", action: "hide"})
    rows.push({label: "Settings…", action: "settings"})
    rows.push({label: "About", action: "about"})
    rows.push({label: "Quit", action: "quit"})
    return rows
  }

  function menuAction(action) {
    menuOpen = false
    if (action === "chat") {
      openChat()
    } else if (action === "explainSelection" || action === "summarizeSelection") {
      openChat()
      client.chatSelection(action === "explainSelection" ? "explain" : "summarize")
    } else if (action === "listen") {
      client.send(JSON.stringify({cmd: "listen"}))
    } else if (action === "toggleListen") {
      client.setMuted(!client.mutedListen, undefined)
    } else if (action === "toggleVoice") {
      client.setMuted(undefined, !client.mutedVoice)
    } else if (action === "settings") {
      settingsOpen = true
      client.requestConfig()
    } else if (action === "about") {
      settingsOpen = true
      settingsCard.show("about")
      client.requestConfig()
    } else if (action === "sleep") {
      client.send(JSON.stringify({cmd: "set",
        state: client.omiState === "sleeping" ? "idle" : "sleeping"}))
    } else if (action === "hide") {
      close()
    } else if (action === "quit") {
      quitOmi()
    }
  }

  // The daemon's identity anchor: a one-pixel, transparent, always-mapped
  // layer surface. The compositor reports which pid owns it, and the daemon
  // accepts the overlay role only from that pid — the launch identity, since
  // only the shell running this plugin paints it. It must exist while Omi is
  // hidden too, so it is always visible; the empty mask keeps every click and
  // the keyboard away from it.
  PanelWindow {
    id: anchor
    visible: true
    color: "transparent"
    WlrLayershell.namespace: "omikomorebi-anchor"
    WlrLayershell.layer: WlrLayer.Background
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    anchors { top: true; left: true }
    width: 1
    height: 1
    mask: Region {}
  }

  // ---------------------------------------------------------------- settings

  // Opening a panel (settings, chat) never wakes a sleeping Omi: the panels
  // are faces, not turns. The settings window draws its cog on top of the
  // sleeping face (OmiAvatar's `ambient`), and closing it returns to the
  // sleeping face. Only a real turn wakes him — sending a chat message
  // (ask → thinking) or a successful listen — and the sleep's mutes ride
  // along the whole time.

  CardShell {
    id: settings
    namespace: "omikomorebi-settings"
    // The cards open beside Omi, so on his screen.
    screen: root.screenInfo
    open: root.settingsOpen
    hostOpen: root.opened
    vanished: client.vanish
    marginX: root.panelLayout.settingsX
    marginY: root.panelLayout.settingsY
    cardW: root.panelLayout.settingsW
    cardH: root.panelLayout.settingsH
    onEscaped: root.settingsOpen = false

    SettingsCard {
      id: settingsCard
      anchors.fill: parent
      config: client.settings
      avatar: root.avatar
      agents: client.agents
      voices: client.voices
      voxtype: client.voxtype
      voxtypeLanguage: client.voxtypeLanguage
      ptt: client.ptt
      piperInstalled: client.piperInstalled
      voxtypeInstalled: client.voxtypeInstalled
      kokoroVoices: client.kokoroVoices
      kokoroReady: client.kokoroReady
      kokoroNote: client.kokoroNote
      pocketVoices: client.pocketVoices
      pocketReady: client.pocketReady
      pocketNote: client.pocketNote
      wake: client.wake
      wakeModels: client.wakeModels
      wakeTest: client.wakeTest
      daemonState: client.omiState
      playbackActive: omi.playActive
      liveSize: root.omiSize
      skills: client.skills
      skillsNotice: client.skillsNotice
      skillsFailed: client.skillsFailed
      version: root.manifest && root.manifest.version ? String(root.manifest.version) : ""
      author: root.manifest && root.manifest.author ? String(root.manifest.author) : ""
      omarchyVersion: client.omarchyVersion
      accent: Commons.Color.accent
      foreground: Commons.Color.foreground
      background: Commons.Color.background
      urgent: root.urg
      fontFamily: root.fontFamily
      fontScale: root.fontScale

      onCloseRequested: root.settingsOpen = false
      onPatch: function (value) { client.setConfig(value) }
      onMute: function (value) { client.setMuted(value.listen, value.voice) }
      onSizeRequested: function (px) { root.applySize(px) }
      onTestVoice: client.testVoice()
      onWakeTestRequested: client.startWakeTest()
      onWakeTestStopRequested: client.stopWakeTest()
      onTestListen: client.send(JSON.stringify({cmd: "listen"}))
      onCancelRequested: client.cancel()
      onChatReset: client.chatReset()
      onPickAgent: client.pickAgent()
      onSkillsRequested: client.skillsGet()
      onSkillsLinkRequested: function (id) { client.skillLink(String(id)) }
      onSkillsUnlinkRequested: function (id) { client.skillUnlink(String(id)) }
      onSkillsInstallRequested: client.skillsInstall()
      onVoxtypeConfig: Quickshell.execDetached(["bash", "-lc", "omarchy-voxtype-config"])
      onInstallVoxtype: Quickshell.execDetached(["bash", "-lc", "omarchy install dictation voxtype"])
      onInstallPiper: Quickshell.execDetached(["bash", "-lc", "omarchy install app 'Piper TTS' piper-tts"])
      onDemoMotion: root.demoMotion()
      onPlayAnimation: function (id, times) { omi.playAnimation(id, times) }
      onStopPlayback: omi.stopPlayback()
    }
  }

  // A pick made in Omarchy's menu runs outside the daemon and writes
  // Omarchy's own default; Omi adopts it on the next resolve. While a panel
  // is open and Omi still has no agent, poll the config so the pick lands
  // without a restart.
  Timer {
    interval: 2000
    repeat: true
    running: (root.settingsOpen || root.setupOpen)
             && String(client.settings["agent"] || "") === ""
    onTriggered: client.requestConfig()
  }

  // ------------------------------------------------------------------ setup

  CardShell {
    id: setupPanel
    namespace: "omikomorebi-setup"
    // The cards open beside Omi, so on his screen.
    screen: root.screenInfo
    open: root.setupOpen
    hostOpen: root.opened
    vanished: client.vanish
    marginX: root.panelLayout.settingsX
    marginY: root.panelLayout.settingsY
    cardW: root.panelLayout.settingsW
    cardH: root.panelLayout.settingsH
    onEscaped: root.setupOpen = false

    SetupCard {
      anchors.fill: parent
      config: client.settings
      avatar: root.avatar
      agents: client.agents
      voices: client.voices
      voxtype: client.voxtype
      voxtypeLanguage: client.voxtypeLanguage
      ptt: client.ptt
      piperInstalled: client.piperInstalled
      voxtypeInstalled: client.voxtypeInstalled
      kokoroVoices: client.kokoroVoices
      kokoroReady: client.kokoroReady
      kokoroNote: client.kokoroNote
      pocketVoices: client.pocketVoices
      pocketReady: client.pocketReady
      pocketNote: client.pocketNote
      wake: client.wake
      wakeModels: client.wakeModels
      wakeTest: client.wakeTest
      daemonState: client.omiState
      liveSize: root.omiSize
      skills: client.skills
      skillsNotice: client.skillsNotice
      skillsFailed: client.skillsFailed
      accent: Commons.Color.accent
      foreground: Commons.Color.foreground
      background: Commons.Color.background
      urgent: root.urg
      fontFamily: root.fontFamily
      fontScale: root.fontScale

      onPatch: function (value) { client.setConfig(value) }
      onSizeRequested: function (px) { root.applySize(px) }
      onTestVoice: client.testVoice()
      onWakeTestRequested: client.startWakeTest()
      onWakeTestStopRequested: client.stopWakeTest()
      onTestListen: client.send(JSON.stringify({cmd: "listen"}))
      onCancelRequested: client.cancel()
      onDemoMotion: root.demoMotion()
      onPickAgent: client.pickAgent()
      onSkillsRequested: client.skillsGet()
      onSkillsLinkRequested: function (id) { client.skillLink(String(id)) }
      onSkillsUnlinkRequested: function (id) { client.skillUnlink(String(id)) }
      onSkillsInstallRequested: client.skillsInstall()
      onInstallVoxtype: Quickshell.execDetached(["bash", "-lc", "omarchy install dictation voxtype"])
      onInstallPiper: Quickshell.execDetached(["bash", "-lc", "omarchy install app 'Piper TTS' piper-tts"])
      onFinish: root.finishSetup(false)
      onSkip: root.finishSetup(true)
    }
  }

  // -------------------------------------------------------------------- chat

  Timer {
    id: chatPoll
    // A dictated turn is sent between "transcribing" and "thinking"; poll
    // faster during the pipeline so its user message lands in the panel as
    // soon as it is sent, not when the reply is ready.
    interval: (client.omiState === "listening" || client.omiState === "transcribing"
               || client.omiState === "thinking"
               || (client.chat && client.chat.busy === true)) ? 600 : 1200
    repeat: true
    running: root.chatOpen && root.opened
    onTriggered: client.chatHistory()
  }

  onChatOpenChanged: {
    root.syncPanels()
    if (chatOpen) client.chatHistory(30, true)
  }

  CardShell {
    id: chatPanel
    namespace: "omikomorebi-chat"
    // The cards open beside Omi, so on his screen.
    screen: root.screenInfo
    open: root.chatOpen && !root.chatPopout
    hostOpen: root.opened
    vanished: client.vanish
    marginX: root.panelLayout.chatX
    marginY: root.panelLayout.chatY
    cardW: root.panelLayout.chatW
    cardH: root.panelLayout.chatH
    onEscaped: root.closeChat()

    ChatCard {
      anchors.fill: parent
      active: root.chatOpen && !root.chatPopout
      poppedOut: false
      chat: client.chat
      skills: client.skills
      notice: client.chatNotice
      daemonState: client.omiState
      muted: client.mutedListen
      alwaysListening: client.alwaysListening
      terminalAvailable: root.terminalAvailable
      terminalAgent: root.terminalAgent
      accent: Commons.Color.accent
      foreground: Commons.Color.foreground
      background: Commons.Color.background
      urgent: root.urg
      fontFamily: root.fontFamily
      fontScale: root.fontScale

      onSend: function (text) { root.sendChat(text) }
      onCancelRequested: root.cancelChat()
      onResetRequested: root.resetChat()
      onOpenRequested: root.openSession()
      onTerminalRequested: function (text) { root.openTerminal(text) }
      onCopyRequested: function (text) { client.chatCopy(text) }
      onPermissionRequested: function (id, decision) { root.answerPermission(id, decision) }
      onVoiceRequested: client.send(JSON.stringify({cmd: "listen"}))
      onVoiceStopRequested: client.send(JSON.stringify({cmd: "cancel"}))
      onCloseRequested: root.closeChat()
      onRefresh: client.chatHistory()
      onPopoutRequested: root.chatPopout = true
    }
  }

  // The same conversation as a normal window; created only while popped out,
  // so no hidden window lingers behind the shell. It does not step aside for
  // video like the overlay-layer surfaces: it is an ordinary window under any
  // fullscreen one, and unloading it destroyed the typed draft, the scroll
  // and the window's place whenever any player looked like video.
  LazyLoader {
    active: root.chatOpen && root.chatPopout && root.opened

    ChatWindow {
      chat: client.chat
      skills: client.skills
      notice: client.chatNotice
      daemonState: client.omiState
      muted: client.mutedListen
      alwaysListening: client.alwaysListening
      terminalAvailable: root.terminalAvailable
      terminalAgent: root.terminalAgent
      accent: Commons.Color.accent
      foreground: Commons.Color.foreground
      background: Commons.Color.background
      urgent: root.urg
      fontFamily: root.fontFamily
      fontScale: root.fontScale

      onSend: function (text) { root.sendChat(text) }
      onCancelRequested: root.cancelChat()
      onResetRequested: root.resetChat()
      onOpenRequested: root.openSession()
      onTerminalRequested: function (text) { root.openTerminal(text) }
      onCopyRequested: function (text) { client.chatCopy(text) }
      onPermissionRequested: function (id, decision) { root.answerPermission(id, decision) }
      onVoiceRequested: client.send(JSON.stringify({cmd: "listen"}))
      onVoiceStopRequested: client.send(JSON.stringify({cmd: "cancel"}))
      onCloseRequested: root.closeChat()
      onRefresh: client.chatHistory()
      onDockRequested: root.chatPopout = false
    }
  }
}
