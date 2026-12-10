import QtQuick
import "../../../vendor/avatars/lib/omi.js" as OmiPlayer
import "../../../vendor/avatars/kits.js" as Kits
import "Animations.js" as Animations
import "Face.js" as Face
import "Gaze.js" as Gaze
import "Paint.js" as Paint

// A character, drawn from an omi-kit v1 pack (vendor/avatars/<id>/kit.json,
// bundled into vendor/avatars/kits.js) with the kit's reference player
// (vendor/avatars/lib/omi.js, written for Qt's JS engine). One Canvas, one
// color: the kit's own rects, edges snapped to device pixels, exactly the way
// the kit's README asks for crisp drawing.
//
// `avatar` selects the pack; `app` carries our tables (state faces, idle
// moods, anchors, motion capabilities) so the kit stays pure design data.
// Modes are the pack's ids; `mode` morphs between them the way the reference
// player does; `mood` is for reactions the daemon asks for and returns to
// `mode` when its hold ends.
Item {
  id: root

  // Which kit pack to draw. The QML bundle (`vendor/avatars/kits.js`) is
  // generated from `vendor/avatars/<id>/kit.json` and `app.json`, so the
  // switch is synchronous: no file reload dance, and the canvas keeps its
  // own frame clock.
  property string avatar: Kits.defaultAvatar
  readonly property var kit: Kits.kits[avatar] || Kits.kits[Kits.defaultAvatar]
  readonly property var app: Kits.apps[avatar] || Kits.apps[Kits.defaultAvatar]
  readonly property string characterName:
    String((root.app && root.app.name) || root.avatar || "Omi")
  // The bar is a 22-px glyph: a 10-unit outline would fall below a device
  // pixel, so the bar asks for a thicker frame at paint time.
  property bool thickFrame: false
  // The pointer is holding Omi (a drag): no spin, no turning away.
  property bool grabbed: false
  // The output's device pixel ratio: Paint.js snaps every bar to whole
  // device pixels, so a fractional scale (1.25, 1.6) keeps them all the same
  // thickness.
  readonly property real dpr: root.Window.window ? root.Window.window.devicePixelRatio : 1
  // A full-motion character may deform its body; Omi is position-only.
  readonly property bool fullMotion:
    String(((root.app && root.app.capabilities) || {}).motion_styles
           || "full") === "full"
  // Omi draws its lip-sync bar in QML. Ghostmi's diamond is QML-drawn: on
  // hover in idle, permanently in speaking, love and success, always blinking.
  readonly property bool talkingMouth:
    ((root.app && root.app.capabilities) || {}).talking_mouth !== false
  // A knockout pack is a solid silhouette: `hole` pieces are erased from the
  // ink (destination-out), not filled. Ghostmi's face is cut out this way.
  readonly property bool knockout:
    ((root.app && root.app.capabilities) || {}).knockout === true
  // Mute and Settings replace the face, but a gallery playback of a real
  // mode is allowed to show its mouth even while the card is open.
  readonly property bool hideMouth: Face.hideMouth({
    muteVisible: root.muteVisible,
    ambient: root.ambient,
    playActive: root.playActive,
    playedMode: root.playedMode
  })
  // Hover is a look, not a face: it works even while media gives Ghostmi
  // another face. The permanent mouth is for speaking/love/success and the
  // gallery playback of those modes.
  readonly property bool idleDiamond: Face.hoverLook({
    hovered: root.hovered,
    hoverMouth: root.hoverMouth
  })
  readonly property bool showDiamondMouth: Face.showDiamond({
    talkingMouth: root.talkingMouth,
    muteVisible: root.muteVisible,
    ambient: root.ambient,
    playActive: root.playActive,
    playedMode: root.playedMode,
    hovered: root.hovered,
    hoverMouth: root.hoverMouth,
    status: root.status,
    mood: root.mood,
    shownMode: root.shownMode,
    spin: root.spinning || root.shownMode === "spin"
  })
  property real mouthHover: root.showDiamondMouth ? 1 : 0
  Behavior on mouthHover {
    NumberAnimation { duration: 260; easing.type: Easing.InOutQuad }
  }
  property real mouthBlink: 1
  SequentialAnimation {
    running: root.showDiamondMouth
    loops: Animation.Infinite
    NumberAnimation {
      target: root; property: "mouthBlink"; from: 1; to: 0.7
      duration: 220; easing.type: Easing.InOutQuad
    }
    NumberAnimation {
      target: root; property: "mouthBlink"; from: 0.7; to: 1
      duration: 220; easing.type: Easing.InOutQuad
    }
    PauseAnimation { duration: 1100 }
  }
  // An occasional full spin for characters whose pack allows it. The turn is
  // a kit mode (a horizontal squash around the vertical axis), not a 2-D
  // rotation of the item: `spinOnce()` plays one turn and returns to the face.
  property bool turnEnabled: false
  property bool spinning: false

  // The status → face vocabulary lives in Animations.js, with the rest
  // of the animation list. Speaking has no kit face; the talking mouth is an
  // extension we draw on top, so it rides idle's body.
  property string status: "idle"

  // A direct kit face, used by the settings preview. Otherwise the face is
  // derived from `status` — never from the previous `mode`, so a status change
  // applies its own face synchronously (sleeping on Sleep, not on Wake).
  property string overrideMode: ""
  // A pending permission: the agent is waiting on you, so the character wears
  // the kit's warning face — the same face the `error` state maps to — until
  // it is answered. The face comes from the active pack's table through
  // `Animations.modeFor`, never from a hardcoded name.
  property bool attention: false
  readonly property string stateMode: Animations.modeFor(root.avatar, status)
  readonly property string mode: overrideMode !== "" ? overrideMode : stateMode
  // The mode the player is actually showing (state or mood). `mode` is the
  // state face; moods are pushed straight into the player.
  property string shownMode: ""

  // Muted listening has its own face (the kit has no mute mode): the right
  // eye becomes a "<|x" mute mark (a speaker and a cross); the left eye
  // stays the face's own, so it still blinks. It is a look, not a mode: the
  // body keeps its status animation and the daemon keeps speaking `idle`.
  property bool muted: false
  // The mark is always red, whatever the theme ink: it is a warning, not an
  // accent.
  readonly property color muteInk: "#e5484d"

  // Ambient music gets a face of its own while Omi is otherwise idle; video
  // and fullscreen are handled by the overlay vanishing, not by a mode.
  property string media: ""
  property string musicMode: "party"

  // The transit style and how fast the body is moving (0..1, smoothed). The
  // matrix styles use the speed to glitch or dissolve the face while Omi
  // travels; calm/bouncy/jelly/rolling/teleport leave it at 0.
  property string motionStyle: ""
  property real travel: 0
  property real travelX: 0
  property real travelY: 0
  property real travelMs: 0
  // Teleport: the face's height scale (1 = full, 0.04 = the CRT beam line).
  property real crt: 1

  // Ambient face chosen by the open panels:
  //   "settings" → the turning cog (settings open, whatever else is open)
  //   ""         → the ordinary status face (chat alone adds nothing)
  property string ambient: ""

  readonly property string effectiveMode: currentMode()

  // Read the state directly (not through a binding): QML may deliver the
  // status change handler before dependent bindings have re-evaluated, which
  // made Sleep apply the *previous* face and play the sleep on Wake.
  function currentMode() {
    if (overrideMode !== "") return overrideMode
    // A pending permission outranks the ambient faces: the cue is the thing
    // to look at, wherever the settings cog or the music left the face.
    if (root.attention) return Animations.modeFor(root.avatar, "error")
    if (ambient === "settings") return Animations.modeFor(root.avatar, "idle")   // the cog is drawn on top
    if (status === "sleeping") return "sleeping"
    // Music is an idle face; a sleeping Omi stays asleep.
    if (media === "music" && status === "idle") return musicMode
    return Animations.modeFor(root.avatar, status)
  }

  // Reactions (kit "reaction" modes): shown for the kit's hold, then back.
  property string mood: ""
  property bool animate: true
  property bool bodyMotion: true

  // Omi is one color: the host accent (kit README, "Drawing Omi crisp").
  property color ink: "#4eff91"

  // The motion personality (calm / bouncy / jelly / rolling): how far the
  // body stretches under a drag, how hard it squashes on a landing, and how
  // the springs wobble back.
  property real gooFactor: 0.014
  property real gooMax: 0.20
  property real squashX: 0.93
  property real squashY: 1.09
  property real stretchSpring: 1.3
  property real stretchDamping: 0.22

  // How wide the kit's view is drawn, in pixels. Whole cells (view[2]/grid =
  // 22) keep every bar the same thickness; 220 is a 10-px cell.
  property int viewPixels: 220

  // The talking mouth. The kit has no mouth pieces, so this one is ours: a
  // small bar under the eyes, opened by the audio envelope while Omi speaks.
  property real mouth: 0

  // Squash and stretch, applied in the painting transform (not to the item,
  // so the pixel edges stay crisp). 1,1 is the kit's own shape; springs pull
  // it back there after a drag or a landing.
  property real stretchX: 1
  property real stretchY: 1

  // Hover breathing: a slow swell about the feet, so the face is alive while
  // the pointer is on it. Paint-only, like squash/stretch.
  property bool hovered: false
  property real breath: 0

  SequentialAnimation {
    id: breathLoop
    running: root.hovered && root.fullMotion
    loops: Animation.Infinite
    NumberAnimation {
      target: root
      property: "breath"
      from: 0
      to: 1
      duration: 1500
      easing.type: Easing.InOutSine
    }
    NumberAnimation {
      target: root
      property: "breath"
      from: 1
      to: 0
      duration: 1500
      easing.type: Easing.InOutSine
    }
  }

  onHoveredChanged: {
    if (!root.hovered) {
      breathLoop.stop();
      root.breath = 0;
    }
  }

  // Idle listening: three loops of the listening animation, then a pause,
  // repeating while listening is enabled (not muted) and Omi is otherwise
  // idle. Any real state, mood, ambient panel or About playback takes over.
  property bool pulseListening: false
  property int pulseLoopsLeft: 0

  property bool listeningMode: false
  readonly property bool pulseAllowed:
    listeningMode && status === "idle" && !muted && ambient === "" &&
    mood === "" && !playActive && media !== "music"

  function stopPulse() {
    listenPulseLoop.stop()
    pulseListening = false
    pulseLoopsLeft = 0
  }

  function beginPulse() {
    if (!root.pulseAllowed || root.pulseListening) return
    root.pulseListening = true
    root.pulseLoopsLeft = 3
    applyMode("listening")
    listenPulseLoop.interval = Animations.loopMs(root.avatar, "listening")
    listenPulseLoop.restart()
  }

  function stepPulse() {
    if (!root.pulseAllowed) {
      // A real state/mood/panel took over; leave its face alone.
      root.stopPulse()
      return
    }
    root.pulseLoopsLeft -= 1
    if (root.pulseLoopsLeft > 0) {
      listenPulseLoop.restart()
    } else {
      root.pulseListening = false
      root.pulseLoopsLeft = 0
      applyMode(root.currentMode())
    }
  }

  Timer {
    id: listenPulseStart
    interval: 3000
    running: root.pulseAllowed && !root.pulseListening
    onTriggered: root.beginPulse()
  }

  Timer {
    id: listenPulseLoop
    onTriggered: root.stepPulse()
  }

  // Where the settings cog is, in item pixels: the rendered left-eye union,
  // already carrying the body animation. Used to make the spinning wheel
  // itself close the settings window.
  function gearHit(px, py) {
    if (!root.gearVisible) return false;
    var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
    var s = L.s, ox = L.ox, oy = L.oy;
    var p = internal.player;
    if (!p) return false;
    var a = gearAnchor(p.rects());
    var gcx = a.cx * s + ox;
    var gcy = a.cy * s + oy;
    var r = 28 * s;
    var dx = px - gcx, dy = py - gcy;
    return dx * dx + dy * dy <= r * r;
  }

  // The settings cog's anchor: the union of the rendered eye pieces left of
  // the face centre. The canvas and the hit test share this.
  function gearAnchor(rects) {
    var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (var i = 0; i < rects.length; i++) {
      var r = rects[i];
      if ((r.role !== "eye" && r.role !== "hole") || r.x + r.w / 2 > 150) continue;
      x0 = Math.min(x0, r.x); x1 = Math.max(x1, r.x + r.w);
      y0 = Math.min(y0, r.y); y1 = Math.max(y1, r.y + r.h);
    }
    if (x0 === Infinity) {
      var a = (root.app && root.app.anchors && root.app.anchors.eyeLeft) || [110, 130];
      return { cx: a[0], cy: a[1] };
    }
    return { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
  }

  // Where the mute mark is, in item pixels: the same anchor the canvas
  // draws at, with a generous radius. A left click there unmutes, just as a
  // click on the settings cog closes the settings card.
  function muteHit(px, py) {
    if (!root.muteVisible) return false;
    var p = internal.player;
    if (!p) return false;
    var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
    var s = L.s, ox = L.ox, oy = L.oy;
    var a = muteAnchor(p.rects());
    var gcx = a.cx * s + ox;
    var gcy = a.cy * s + oy;
    var r = 36 * s;
    var dx = px - gcx, dy = py - gcy;
    return dx * dx + dy * dy <= r * r;
  }

  // The mute mark's anchor: the union of the rendered eye pieces right of
  // the face centre. The canvas and the hit test share this.
  function muteAnchor(rects) {
    var off = (root.app && root.app.anchors && root.app.anchors.muteOffset) || [0, 0];
    var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (var i = 0; i < rects.length; i++) {
      var r = rects[i];
      if ((r.role !== "eye" && r.role !== "hole") || r.x + r.w / 2 <= 150) continue;
      x0 = Math.min(x0, r.x); x1 = Math.max(x1, r.x + r.w);
      y0 = Math.min(y0, r.y); y1 = Math.max(y1, r.y + r.h);
    }
    if (x0 === Infinity) {
      var a = (root.app && root.app.anchors && root.app.anchors.eyeRight) || [190, 130];
      return { cx: a[0] + off[0], cy: a[1] + off[1] };
    }
    return { cx: (x0 + x1) / 2 + off[0], cy: (y0 + y1) / 2 + off[1] };
  }

  // Where the mouth is, in item pixels: the kit-space patch under the eyes
  // the talking bar lives in, mapped through the same whole-cell transform
  // the canvas uses. The anchor is where the mouth is drawn, and Omi's is a
  // thin 52x20 bar (about 18x7 px at 160 px); the click target is grown
  // around its centre to at least 60 kit units a side, Ghostmi's box, so
  // the mouth is an easy target on every pack without moving the drawing.
  function mouthHit(px, py) {
    var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
    var s = L.s, ox = L.ox, oy = L.oy;
    var m = (root.app && root.app.anchors && root.app.anchors.mouth)
      || [124, 200, 176, 220];
    var hw = Math.max(30, (m[2] - m[0]) / 2), hh = Math.max(30, (m[3] - m[1]) / 2);
    var cx = (m[0] + m[2]) / 2, cy = (m[1] + m[3]) / 2;
    return px >= (cx - hw) * s + ox && px <= (cx + hw) * s + ox &&
           py >= (cy - hh) * s + oy && py <= (cy + hh) * s + oy;
  }

  // The hem: a still click there spins the ghost once. It is an app anchor,
  // so a pack without one has no spin target and the click stays a poke.
  function spinHit(px, py) {
    var a = root.app && root.app.anchors && root.app.anchors.spin;
    if (!a || a.length !== 4) return false;
    var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
    var s = L.s, ox = L.ox, oy = L.oy;
    return px >= a[0] * s + ox && px <= a[2] * s + ox &&
           py >= a[1] * s + oy && py <= a[3] * s + oy;
  }
  Behavior on stretchX { SpringAnimation { spring: root.stretchSpring; damping: root.stretchDamping; epsilon: 0.0005 } }
  Behavior on stretchY { SpringAnimation { spring: root.stretchSpring; damping: root.stretchDamping; epsilon: 0.0005 } }

  // Rolling: a little lean in the direction of travel, then upright again.
  property real tilt: 0
  rotation: root.tilt
  Behavior on tilt { SpringAnimation { spring: 2.4; damping: 0.24; epsilon: 0.1 } }
  Timer {
    id: tiltTimer
    interval: 240
    onTriggered: root.tilt = 0
  }

  // Ghostmi's occasional turn: one kit `spin` mode, then back to the face.
  // The player morphs in (duration + stagger), then rests 0.2 s and runs the
  // 0.65 s turn; the mode's hold is the rest plus the turn, so `hold + 0.84`
  // lands exactly when the loop ends. Pack-gated (`capabilities.turn`) and
  // off for the bar and the settings previews. A click on the hem (the app's
  // `anchors.spin`) is the on-demand trigger; the daemon's idle rotation can
  // show the same mode.
  function spinOnce() {
    if (!root.turnEnabled || !root.fullMotion || !root.bodyMotion) return false
    if (root.spinning) return false
    if (root.grabbed || !root.visible) return false
    if (root.status !== "idle" || root.mood !== "" || root.playActive) return false
    if (root.ambient !== "" || root.media === "music" || root.pulseListening)
      return false
    if (!internal.player || !internal.player.modes["spin"]) return false
    root.spinning = true
    root.applyMode("spin")
    spinTimer.interval = (Animations.hold(root.avatar, "spin") + 0.84) * 1000
    spinTimer.restart()
    // `spinning` stops the turn timer for the duration; when it clears, the
    // running binding starts a fresh interval, so a hand spin also delays the
    // next autonomous one.
    return true
  }
  Timer {
    id: spinTimer
    onTriggered: {
      root.spinning = false
      // A status, mood or panel that arrived mid-turn already owns the face.
      if (root.status === "idle" && root.mood === "" && !root.playActive)
        root.applyMode(root.currentMode())
    }
  }
  Timer {
    id: turnTimer
    interval: 24000
    running: root.turnEnabled && root.fullMotion && !root.grabbed
             && root.visible && root.status === "idle" && !root.spinning
             && root.mood === "" && !root.playActive && root.ambient === ""
             && root.media !== "music"
    repeat: true
    onTriggered: root.spinOnce()
  }

  width: viewPixels
  height: viewPixels

  // Grabbed: stretch toward the drag, squash across it. The whole body leans
  // into the motion, like the water balloon it is.
  function grabMove(dx, dy) {
    if (!root.fullMotion) return;
    var ax = Math.abs(dx), ay = Math.abs(dy);
    var pull = Math.min(gooMax, gooMax * 0.7);
    if (ax >= ay) {
      stretchX = 1 + Math.min(gooMax, ax * gooFactor);
      stretchY = 1 - Math.min(pull, ax * gooFactor * 0.7);
    } else {
      stretchY = 1 + Math.min(gooMax, ay * gooFactor);
      stretchX = 1 - Math.min(pull, ay * gooFactor * 0.7);
    }
  }

  function grabRelease() {
    stretchX = 1;
    stretchY = 1;
  }

  // A landing: squash flat for a beat, then spring back up.
  function squash() {
    if (!root.fullMotion) return;
    stretchX = squashX;
    stretchY = squashY;
    squashTimer.restart();
  }

  function roll(dx) {
    if (!root.fullMotion) return;
    if (Math.abs(dx) < 2) return;
    tilt = Math.max(-12, Math.min(12, dx * 0.12));
    tiltTimer.restart();
  }

  // A click on the mouth: a slow open/close, like a breath through it.
  SequentialAnimation {
    id: mouthBreathAnim
    NumberAnimation { target: root; property: "mouth"; to: 1; duration: 240; easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "mouth"; to: 0.12; duration: 320; easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "mouth"; to: 0.8; duration: 240; easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "mouth"; to: 0; duration: 420; easing.type: Easing.InOutSine }
  }

  function mouthBreath() {
    mouthBreathAnim.restart();
  }

  // About's "play on Omi": run the selected animation here, three times in a
  // row with a short reset between shows, then return to the current face.
  property string playId: ""
  property string playedMode: ""
  property int playsLeft: 0
  property bool playResetting: false

  function playAnimation(id, times) {
    root.playId = String(id || "")
    playTimer.stop()
    playedMode = ""
    playResetting = false
    playsLeft = Math.max(1, Math.round(Number(times) || 1))
    playNext()
  }

  function stopPlayback() {
    playTimer.stop()
    playedMode = ""
    playResetting = false
    playsLeft = 0
    applyMode(currentMode())
  }

  function playNext() {
    if (playResetting) {
      playResetting = false
      if (root.playId === "settings" || root.playId === "mute") {
        // An effect is an overlay on the idle body: keep it through the gap
        // so its eye/cog does not blink out between shows.
        playedMode = root.playId
        applyMode(Animations.modeFor(root.avatar, "idle"))
      } else {
        playedMode = ""
        applyMode(currentMode())
      }
      playTimer.interval = 120
      playTimer.restart()
      return
    }
    if (playsLeft <= 0) {
      playedMode = ""
      applyMode(currentMode())
      return
    }
    playsLeft -= 1
    playResetting = true
    playedMode = root.playId
    if (playedMode === "settings" || playedMode === "mute") {
      // Omi-drawn effects; the kit body stays idle underneath.
      applyMode(Animations.modeFor(root.avatar, "idle"))
      playTimer.interval = 1500
    } else {
      if (internal.player && internal.player.modes[playedMode]) {
        internal.player.set(playedMode)
        root.shownMode = playedMode
      }
      playTimer.interval = Math.max(600, (Animations.hold(root.avatar, playedMode) + 0.8) * 1000)
    }
    playTimer.restart()
  }

  Timer {
    id: playTimer
    onTriggered: root.playNext()
  }

  // The settings cog is visible when the settings panel is open alone, or
  // while the About window plays the "Settings wheel" effect on Omi.
  readonly property bool playActive:
    playsLeft > 0 || playedMode !== "" || playResetting
  readonly property bool gearVisible:
    ((ambient === "settings" && !playActive) || playedMode === "settings")
    && root.shownMode !== "spin"

  // The mute face (a "<|x" mark in the right eye) is visible when
  // listening is muted and asleep is not: sleeping holds the listening mute
  // itself, so the muted look would otherwise steal every sleeping frame.
  // The hold is not the user's mute; it is the sleep. A real mute is a
  // state, so it is not suppressed by an About playback; the playback of the
  // mute effect itself is the `playedMode` half.
  readonly property bool muteVisible:
    ((muted && status !== "sleeping") || playedMode === "mute")
    && root.shownMode !== "spin"

  // Hovering the mouth area reveals the mouth (a closed bar that pulses a
  // little), so the click target is discoverable before the click.
  property bool hoverMouth: false
  property real hoverPulse: 0

  SequentialAnimation {
    running: root.hoverMouth
    loops: Animation.Infinite
    NumberAnimation {
      target: root
      property: "hoverPulse"
      from: 0
      to: 1
      duration: 900
      easing.type: Easing.InOutSine
    }
    NumberAnimation {
      target: root
      property: "hoverPulse"
      from: 1
      to: 0
      duration: 900
      easing.type: Easing.InOutSine
    }
  }

  onHoverMouthChanged: if (!root.hoverMouth) root.hoverPulse = 0

  // Lip-sync: the daemon's RMS envelope of the audio it is playing, spread
  // across the clip's real duration. The mouth follows the envelope, then
  // closes when it ends.
  property var ttsValues: []
  property int ttsIndex: 0
  property real ttsStep: 40

  function playTts(values, duration) {
    ttsValues = values || [];
    ttsIndex = 0;
    ttsStep = values && values.length > 0 && duration > 0
      ? Math.max(20, (duration * 1000) / values.length)
      : 40;
    mouth = ttsValues.length > 0 ? ttsValues[0] : 0;
    ttsTimer.restart();
  }

  Timer {
    id: ttsTimer
    interval: root.ttsStep
    repeat: true
    onTriggered: {
      if (root.ttsIndex < root.ttsValues.length) {
        root.mouth = root.ttsValues[root.ttsIndex++];
      } else {
        root.mouth = 0;
        running = false;
      }
    }
  }

  Timer {
    id: squashTimer
    interval: 130
    onTriggered: {
      root.stretchX = 1;
      root.stretchY = 1;
    }
  }

  readonly property string label: Animations.label(root.avatar, mode)

  QtObject {
    id: internal
    property var player: null
    property string moodBase: ""
    property real moodUntil: 0
    // What the last requested frame looked like (see `paintKey`), and the
    // rects that frame computed, handed to the paint so they are built once.
    property string paintedKey: ""
    property var frameRects: null
  }

  // Everything the canvas draws from, reduced to what reaches the pixels:
  // each kit rect as its snapped device box (the same Paint.rect mapping the
  // paint uses), plus the paint-time props. Idle, most frames move nothing
  // on screen (88% for Omi at 240 px, 98% at bar size), so the frame clock
  // repaints only when this changes. "" means "always paint": the gear turns
  // and the matrix transit styles read the clock.
  function paintKey(p, rects) {
    if (root.gearVisible) return ""
    if (root.travel > 0.03 && (root.motionStyle === "matrix-stylized"
                               || root.motionStyle === "matrix-particle")) return ""
    var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
    // The squash and stretch are applied outside this mapping (the canvas
    // scales the body as a whole), so it is not part of the key: a breath
    // frame moves nothing in these boxes.
    var mouthAlpha = root.mouthHover > 0.01
      ? root.mouthHover * root.mouthBlink * (root.idleDiamond ? 0.55 + 0.45 * root.breath : 1)
      : 0;
    var key = [width, height, root.avatar, root.ink,
               root.fullMotion ? root.crt : 1, root.hideMouth, root.muteVisible,
               root.shownMode, root.thickFrame,
               root.talkingMouth ? root.mouth.toFixed(2) : 0,
               root.hoverMouth ? root.hoverPulse.toFixed(2) : 0,
               mouthAlpha.toFixed(2)];
    for (let i = 0; i < rects.length; i++) {
      const r = rects[i];
      if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
      const grow = root.thickFrame && r.role === "frame" ? 5 : 0;
      const d = Paint.rect(r, L, { sx: root.stretchX,
                                  sy: root.stretchY * (1 + (root.fullMotion ? 0.014 * root.breath : 0)),
                                  grow: grow });
      if (d) key.push(r.role, d[0], d[1], d[2], d[3], r.o.toFixed(2));
    }
    return key.join(",");
  }

  // A paint that is not the frame clock's: drop its cached rects and key.
  function repaint() {
    internal.frameRects = null;
    internal.paintedKey = "";
    canvas.requestPaint();
  }

  function lookAt(dx, dy) {
    if (internal.player) internal.player.look(dx, dy);
  }

  // The pointer is global; the item is screen-local. `reach` is how far, in
  // pixels, gives the eyes their full tilt.
  function lookAtPoint(px, py, screenX, screenY, reach) {
    var v = Gaze.aim(px, py, screenX, screenY, x, y, width, height, reach)
    lookAt(v[0], v[1])
  }

  function lookCenter() {
    lookAt(0, 0);
  }

  // Any face that is not the spin ends a local turn; the spin timer would
  // otherwise re-apply the current face on top of a state or mood that
  // arrived mid-turn.
  function cancelSpin() {
    if (!root.spinning) return;
    spinTimer.stop();
    root.spinning = false;
  }

  function applyMode(id) {
    if (root.spinning && id !== "spin") root.cancelSpin();
    if (!internal.player || !internal.player.modes[id]) return;
    internal.player.set(id);
    root.shownMode = id;
    root.repaint();
  }

  function buildPlayer() {
    if (internal.player && internal.player.destroy) internal.player.destroy()
    internal.player = null
    var kit = Kits.kits[root.avatar] || Kits.kits[Kits.defaultAvatar]
    if (!kit) return
    internal.player = new OmiPlayer.Omi(null, kit, {
      color: null,
      speed: 1,
      rest: 1,
      animate: root.animate,
      bodyMotion: root.bodyMotion,
      mode: root.effectiveMode
    });
    internal.player.look(0, 0);
    root.shownMode = root.effectiveMode;
    root.travelX = root.x;
    root.travelY = root.y;
    root.travelMs = Date.now();
    root.repaint();
  }

  Component.onCompleted: root.buildPlayer()

  onAvatarChanged: {
    if (root.pulseListening) root.stopPulse()
    root.stopPlayback()
    internal.moodBase = ""
    internal.moodUntil = 0
    root.buildPlayer()
    root.applyMode(root.currentMode())
  }

  onStatusChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onOverrideModeChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onMutedChanged: {
    if (root.pulseListening) root.stopPulse()
    // A real mute change wins over an About playback of the mute effect:
    // stop the demo so the face follows the state at once.
    if (root.playActive && root.playId === "mute") root.stopPlayback()
    else root.applyMode(root.currentMode())
  }
  onMediaChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onMusicModeChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onAmbientChanged: {
    if (root.pulseListening) root.stopPulse()
    // A panel opening or closing outranks a running About playback.
    if (root.playsLeft > 0 || root.playedMode !== "" || root.playResetting) {
      playTimer.stop()
      root.playedMode = ""
      root.playResetting = false
      root.playsLeft = 0
    }
    applyMode(currentMode())
  }

  onAnimateChanged: {
    if (internal.player) internal.player.animate = animate;
    root.repaint();
  }

  onBodyMotionChanged: {
    if (internal.player) internal.player.bodyMotion = bodyMotion;
    root.repaint();
  }

  onMoodChanged: {
    if (!internal.player) return;
    // A pushed mood (including the rotation's own spin) owns the face; a
    // local turn must not re-apply idle on top of it later.
    if (root.spinning) root.cancelSpin();
    if (root.pulseListening) root.stopPulse();
    if (mood === "") {
      internal.moodBase = "";
      return;
    }
    // A reaction, not a state: remember what to return to and how long to
    // hold; the frame loop restores it when the hold is over.
    if (internal.moodBase === "") internal.moodBase = root.effectiveMode;
    internal.moodUntil = Date.now() + (internal.player.hold(mood) + 0.62 + 0.22) * 1000;
    applyMode(mood);
  }

  Canvas {
    id: canvas
    anchors.fill: parent
    antialiasing: false
    renderTarget: Canvas.FramebufferObject

    onPaint: {
      var ctx = getContext("2d");
      ctx.clearRect(0, 0, width, height);
      var p = internal.player;
      if (!p) return;

      var L = Paint.layout(width, height, root.kit.view, root.kit.grid, root.dpr);
      var s = L.s, ox = L.ox, oy = L.oy, px = L.px, py = L.py;
      // Squash/stretch about the feet, then snap the edges to pixels.
      var sx = root.stretchX;
      var sy = root.stretchY * (1 + (root.fullMotion ? 0.014 * root.breath : 0));
      // Teleport: collapse everything to a horizontal line at the face's
      // centre (the CRT off/on beam).
      var crtOn = root.fullMotion && root.crt < 0.999;
      if (crtOn) {
        var ccx = width / 2;
        var ccy = py + (150 * s + oy - py) * sy;
        ctx.save();
        ctx.translate(ccx, ccy);
        ctx.scale(1, Math.max(0.02, root.crt));
        ctx.translate(-ccx, -ccy);
      }

      ctx.fillStyle = root.ink;
      // The frame clock's rects when it asked for this paint; anything else
      // (a mode switch, a new pack) asks with none and reads the player.
      var rects = internal.frameRects || p.rects();
      internal.frameRects = null;
      var topFrame = null;
      for (var ti = 0; ti < rects.length; ti++) {
        var tr = rects[ti];
        if (tr.role === "frame" && (!topFrame || tr.y < topFrame.y)) topFrame = tr;
      }
      var eye = root.muteVisible ? root.muteAnchor(rects) : null;
      var gear = root.gearVisible ? gearAnchor(rects) : null;
      // Transit effects: the matrix styles read the body's speed and glitch
      // or dissolve the face while Omi travels.
      var glitch = root.motionStyle === "matrix-stylized" && root.travel > 0.03;
      var glitchPhase = Date.now() / 1000;
      var dissolve = root.motionStyle === "matrix-particle" && root.travel > 0.03;
      var dissolveSeed = Math.floor(Date.now() / 90);
      for (var i = 0; i < rects.length; i++) {
        var r = rects[i];
        if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
        // Mute and Settings replace the face: no mouth underneath.
        if (root.hideMouth && r.role === "mouth") continue;
        // The gear takes the left eye's place; skip that eye's pieces so it
        // does not peek out behind the wheel. A knockout face's eyes are
        // holes, so both roles count as the face here.
        if (gear && (r.role === "eye" || r.role === "hole") &&
            Math.abs(r.x + r.w / 2 - gear.cx) +
            Math.abs(r.y + r.h / 2 - gear.cy) < 45) continue;
        // The mute mark replaces the current face's right eye (and the brow
        // or tear sitting on it); the left eye keeps its own blink.
        if (eye) {
          var rcx = r.x + r.w / 2, rcy = r.y + r.h / 2;
          if ((r.role === "eye" || r.role === "hole") && rcx > 150) continue;
          if ((r.role === "brow" || r.role === "tear") &&
              Math.abs(rcx - eye.cx) + Math.abs(rcy - eye.cy) < 55) continue;
        }
        // At bar size a 10-unit frame is half a pixel; grow the outline only.
        var grow = root.thickFrame && r.role === "frame" ? 5 : 0;
        var d = Paint.rect(r, L, { sx: sx, sy: sy, grow: grow });
        if (!d) continue;
        var x0 = d[0], y0 = d[1], x1 = d[2], y1 = d[3];
        ctx.globalAlpha = Math.min(1, r.o);
        if (dissolve) {
          // The body scatters into dots; the face is cut out of the same ink,
          // so it dissolves with the body instead of carving clean holes in
          // the scattered dots.
          if (Paint.isHole(r.role)) continue;
          // Scatter the ink into a grid of dots; the jitter and the holes
          // close as the travel fades, so the face reassembles.
          var step = 6;
          var density = 0.30 + 0.70 * (1 - root.travel);
          for (var yy = y0; yy < y1; yy += step) {
            for (var xx = x0; xx < x1; xx += step) {
              var h1 = Math.sin(xx * 12.9898 + yy * 78.233 + dissolveSeed) * 43758.5453;
              h1 -= Math.floor(h1);
              if (h1 > density) continue;
              var h2 = Math.sin(xx * 39.3467 + yy * 11.1351 + dissolveSeed) * 24634.6345;
              h2 -= Math.floor(h2);
              var h3 = Math.sin(xx * 73.1564 + yy * 52.2351 + dissolveSeed) * 56445.2345;
              h3 -= Math.floor(h3);
              ctx.fillRect(xx + (h2 - 0.5) * root.travel * 14,
                           yy + (h3 - 0.5) * root.travel * 14,
                           Math.min(step, x1 - xx), Math.min(step, y1 - yy));
            }
          }
        } else {
          if (glitch) {
            // Ripple the face into horizontal slices while it slides: a
            // travelling sine, so the bands move as one wave.
            var band = Math.floor(y0 / 8);
            var shift = Math.round(Math.sin(band * 0.55 + glitchPhase * 9) * root.travel * 6);
            x0 += shift;
            x1 += shift;
          }
          if (Paint.isHole(r.role)) {
            // A cutout: erase what the body just filled. The face holes come
            // after the frame rows, so this leaves the silhouette intact.
            ctx.globalCompositeOperation = "destination-out";
            ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
            ctx.globalCompositeOperation = "source-over";
          } else {
            ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
          }
        }
      }
      // Peek squashes the whole body; keep the head's top line visible even
      // when the frame scale is between 55% and 100%.
      if (root.shownMode === "peek" && topFrame) {
        var tx0 = Math.round(px + (topFrame.x * s + ox - px) * sx);
        var tx1 = Math.round(px + ((topFrame.x + topFrame.w) * s + ox - px) * sx);
        var ty0 = Math.round(py + (topFrame.y * s + oy - py) * sy);
        ctx.fillStyle = root.ink;
        ctx.globalAlpha = 1;
        if (tx1 > tx0) ctx.fillRect(tx0, ty0, tx1 - tx0, Math.max(1, Math.round(2 * s)));
      }
      if (glitch) {
        // A thin scanline sweeps the face while it travels.
        var sl = px + (0 * s + ox - px) * sx;
        var sr = px + (300 * s + ox - px) * sx;
        var slY = Math.round(((glitchPhase * 120) % (height + 40)) - 20);
        ctx.globalAlpha = 0.8;
        ctx.fillRect(sl, slY, sr - sl, Math.max(1, Math.round(2 * s)));
        ctx.globalAlpha = 1;
      }
      // The mute face: a speaker in the right eye — a small driver bar and
      // a rounded cone, then a cross (mute). It follows the body animation
      // (the bob) like the face pieces. The left eye is the face's own (so
      // it still blinks), and the sockets are split so the settings cog can
      // take the left one.
      if (root.muteVisible) {
        ctx.globalAlpha = 1;
        var ea = (root.app && root.app.anchors && root.app.anchors.eyeRight) || [190, 130];
        var e = eye || { cx: ea[0], cy: ea[1] };
        var gdx = e.cx - 190, gdy = e.cy - 130;
        // In kit coordinates so it scales with Omi; the anchor is already
        // the rendered eye, so the mark follows the face's motion.
        function mkx(x) { return px + ((x + gdx) * s + ox - px) * sx; }
        function mky(y) { return py + ((y + gdy) * s + oy - py) * sy; }
        // A rounded polygon: the cone reads as a speaker, not a sharp
        // triangle, at this size.
        function mround(pts, r) {
          var n = pts.length;
          ctx.beginPath();
          for (var i = 0; i < n; i++) {
            var p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n];
            var d1 = Math.sqrt((p0[0] - p1[0]) * (p0[0] - p1[0]) + (p0[1] - p1[1]) * (p0[1] - p1[1]));
            var d2 = Math.sqrt((p2[0] - p1[0]) * (p2[0] - p1[0]) + (p2[1] - p1[1]) * (p2[1] - p1[1]));
            var rt = Math.min(r, d1 / 2, d2 / 2);
            var qx = p1[0] + (p0[0] - p1[0]) / d1 * rt, qy = p1[1] + (p0[1] - p1[1]) / d1 * rt;
            var rx = p1[0] + (p2[0] - p1[0]) / d2 * rt, ry = p1[1] + (p2[1] - p1[1]) / d2 * rt;
            if (i === 0) ctx.moveTo(qx, qy);
            else ctx.lineTo(qx, qy);
            ctx.quadraticCurveTo(p1[0], p1[1], rx, ry);
          }
          ctx.closePath();
        }
        ctx.strokeStyle = root.muteInk;
        ctx.lineWidth = Math.max(1, 5 * s);
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        // the driver bar at the cone's throat
        ctx.beginPath();
        ctx.moveTo(mkx(162), mky(122));
        ctx.lineTo(mkx(162), mky(138));
        ctx.stroke();
        // the cone: a rounded triangle opening right
        mround([[mkx(166), mky(130)], [mkx(186), mky(110)], [mkx(186), mky(150)]], 5 * s);
        ctx.stroke();
        // "x" — the mute
        ctx.beginPath();
        ctx.moveTo(mkx(196), mky(120));
        ctx.lineTo(mkx(206), mky(140));
        ctx.moveTo(mkx(206), mky(120));
        ctx.lineTo(mkx(196), mky(140));
        ctx.stroke();
      }
      // Settings open alone: a traditional cog turns where the left eye was.
      // It is drawn in item space so the rotation is real; the kit's pixel
      // look still holds because the canvas has antialiasing off. It follows
      // the face's body track (the bob) like the mute mark.
      if (root.gearVisible) {
        var ga = gear || gearAnchor(p.rects());
        var gcx = px + (ga.cx * s + ox - px) * sx;
        var gcy = py + (ga.cy * s + oy - py) * sy;
        var gr = 21 * s;
        var ang = (Date.now() % 6000) / 6000 * Math.PI * 2;
        // On a solid silhouette the cog is a cutout, like the face; on a
        // line-art pack it stays ink on the empty face.
        ctx.globalCompositeOperation =
          root.knockout ? "destination-out" : "source-over";
        ctx.save();
        ctx.translate(gcx, gcy);
        ctx.rotate(ang);
        ctx.fillStyle = root.ink;
        ctx.globalAlpha = 1;
        ctx.beginPath();
        ctx.arc(0, 0, gr * 0.72, 0, Math.PI * 2);
        ctx.arc(0, 0, gr * 0.34, 0, Math.PI * 2, true);
        ctx.fill();
        for (var t = 0; t < 8; t++) {
          ctx.save();
          ctx.rotate(t * Math.PI / 4);
          ctx.fillRect(gr * 0.62, -gr * 0.18, gr * 0.40, gr * 0.36);
          ctx.restore();
        }
        ctx.restore();
        ctx.globalCompositeOperation = "source-over";
      }

      // Our talking mouth, in kit units under the eyes: a bar that opens with
      // the envelope. The kit itself has no mouth pieces. The box comes from
      // the character's app metadata, so Omi and Ghostmi each keep their own
      // mouth place.
      var ma = (root.app && root.app.anchors && root.app.anchors.mouth)
        || [124, 200, 176, 220];
      var mouthY0 = Math.round(py + (ma[1] * s + oy - py) * sy);
      var mouthY1 = Math.round(py + (ma[3] * s + oy - py) * sy);
      var mouthSpan = Math.min(24, Math.max(0, mouthY1 - mouthY0));
      if (root.talkingMouth && root.mouth > 0.01) {
        ctx.globalAlpha = 1;
        var mx0 = Math.round(px + (ma[0] * s + ox - px) * sx);
        var mx1 = Math.round(px + (ma[2] * s + ox - px) * sx);
        // The bar hangs from the box's bottom edge and opens upward: the
        // original Omi geometry, locked to `anchors.mouth` as the kit's app
        // metadata defines it (closed at 216, fully open 200–220). The top
        // edge was tried in 0.24.3 and reverted.
        var open = 4 + (mouthSpan - 4) * root.mouth;
        var my0 = mouthY1 - open;
        if (mx1 > mx0) ctx.fillRect(mx0, my0, mx1 - mx0, mouthY1 - my0);
      } else if (root.talkingMouth && root.hoverMouth) {
        // Hovering the hidden mouth: show it closed and slowly breathing.
        ctx.globalAlpha = 0.55 + 0.25 * root.hoverPulse;
        var hx0 = Math.round(px + (ma[0] * s + ox - px) * sx);
        var hx1 = Math.round(px + (ma[2] * s + ox - px) * sx);
        var hoverOpen = 4 + 6 * root.hoverPulse;
        if (hx1 > hx0) ctx.fillRect(hx0, mouthY1 - hoverOpen, hx1 - hx0, hoverOpen);
      }
      // Ghostmi's diamond: a hover reveal in idle, permanent in speaking,
      // love and success, always with the same opacity blink.
      if (root.mouthHover > 0.01) {
        var cw = Math.max(1, Math.round((ma[2] - ma[0]) / 3));
        var ch = Math.max(1, Math.round((ma[3] - ma[1]) / 3));
        var mouthAlpha = root.mouthHover * root.mouthBlink;
        if (root.idleDiamond) mouthAlpha *= (0.55 + 0.45 * root.breath);
        ctx.globalAlpha = Math.min(1, mouthAlpha);
        // On a knockout body the diamond is a cutout, not another ink shape.
        ctx.globalCompositeOperation =
          root.knockout ? "destination-out" : "source-over";
        function mouthRect(x, y, w, h) {
          var x0 = Math.round(px + (x * s + ox - px) * sx);
          var x1 = Math.round(px + ((x + w) * s + ox - px) * sx);
          var y0 = Math.round(py + (y * s + oy - py) * sy);
          var y1 = Math.round(py + ((y + h) * s + oy - py) * sy);
          if (x1 > x0 && y1 > y0) ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
        }
        mouthRect(ma[0] + cw, ma[1], cw, ch);
        mouthRect(ma[0], ma[1] + ch, cw, ch);
        mouthRect(ma[0] + 2 * cw, ma[1] + ch, cw, ch);
        mouthRect(ma[0] + cw, ma[1] + 2 * ch, cw, ch);
        ctx.globalCompositeOperation = "source-over";
      }
      // The mute glyph says "not listening" on its own now; there is no
      // separate badge (the right eye is the glyph).
      ctx.globalAlpha = 1;
      if (crtOn) ctx.restore();
    }
  }

  // The frame clock runs only while the character can be seen: a hidden
  // overlay, a closed card's picker or an invisible bar glyph kept a JS tick
  // and a paint per vblank forever. A resumed clock paints its first frame.
  FrameAnimation {
    running: root.visible && root.Window.window !== null
             && root.Window.window.visible
    // A paint on a size or geometry change while the clock is stopped must
    // not read the previous frame's rects: cleared here, and repainted now.
    onRunningChanged: root.repaint()
    // The bar glyph (a 22 px mark) and the sleeping face are slow on
    // purpose: one tick in three, ~20 fps against 60, which is a third of
    // the JS ticks and paints and still smooth for a blink or a Z.
    property int tick: 0
    onTriggered: {
      if (root.width <= 32 || root.status === "sleeping") {
        tick = (tick + 1) % 3
        if (tick !== 0) return
      }
      var now = Date.now();
      var dt = root.travelMs > 0 ? Math.max(1, now - root.travelMs) : 16;
      root.travelMs = now;
      var vx = (root.x - root.travelX) / dt;
      var vy = (root.y - root.travelY) / dt;
      root.travelX = root.x;
      root.travelY = root.y;
      var speed = Math.sqrt(vx * vx + vy * vy) * 1000;
      var want = Math.min(1, speed / 500);
      root.travel += (want - root.travel) * Math.min(1, dt / 70);
      var p = internal.player;
      if (!p) return;
      if (internal.moodUntil > 0 && Date.now() >= internal.moodUntil) {
        internal.moodUntil = 0;
        if (internal.moodBase !== "") {
          // Return to whatever Omi is *now* (sleeping, music, …), not the
          // mode that happened to be active when the reaction started.
          p.set(root.effectiveMode);
          root.shownMode = root.effectiveMode;
          internal.moodBase = "";
        }
      }
      p.frame(Date.now());
      var rects = p.rects();
      var key = root.paintKey(p, rects);
      if (key !== "" && key === internal.paintedKey) return;
      internal.paintedKey = key;
      internal.frameRects = rects;
      canvas.requestPaint();
    }
  }
}
