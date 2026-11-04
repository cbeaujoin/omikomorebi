import QtQuick
import "../../../vendor/omi-kit/omi.js" as OmiPlayer
import "../../../vendor/omi-kit/omi-kit.js" as OmiKitData
import "Animations.js" as Animations

// Omi, drawn from the official omi-kit v1 (vendor/omi-kit/omi.json) with the
// kit's reference player (omi/omi.js, written for Qt's JS engine). One Canvas,
// one color: the kit's own rects, edges snapped to device pixels, exactly the
// way the kit's README asks for crisp drawing.
//
// Modes are the kit's ids (idle, thinking, download-falling, working, peek,
// success, sleeping, listening, …). `mode` morphs between them the way the
// reference player does; `mood` is for reactions the daemon asks for
// (success, wink, shy, laughing, …) and returns to `mode` when its hold ends.
Item {
  id: root

  // The status → kit-mode vocabulary lives in Animations.js, with the rest
  // of the animation list. Speaking has no kit mode; the talking mouth is an
  // extension we draw on top, so it rides idle's body.
  property string status: "idle"

  // A direct kit mode, used by the settings preview. Otherwise the face is
  // derived from `status` — never from the previous `mode`, so a status change
  // applies its own mode synchronously (sleeping on Sleep, not on Wake).
  property string overrideMode: ""
  readonly property string stateMode: Animations.modeFor(status)
  readonly property string mode: overrideMode !== "" ? overrideMode : stateMode

  // Muted listening has its own face (the kit has no mute mode): flat
  // closed-eye bars, higher than sleep's, plus the crossed-square badge.
  // It is a look, not a mode: the body keeps its status animation and the
  // daemon keeps speaking `idle`.
  property bool muted: false

  // Ambient music gets a face of its own while Omi is otherwise idle; video
  // and fullscreen are handled by the overlay vanishing, not by a mode.
  property string media: ""
  property string musicMode: "party"

  // Ambient face chosen by the open panels, in precedence order:
  //   "settings" → the turning cog (settings open, whatever else is open)
  //   "about"    → mind-blown (about open, settings closed)
  //   ""         → the ordinary status face (chat alone adds nothing)
  property string ambient: ""

  readonly property string effectiveMode: currentMode()

  // Read the state directly (not through a binding): QML may deliver the
  // status change handler before dependent bindings have re-evaluated, which
  // made Sleep apply the *previous* face and play the sleep on Wake.
  function currentMode() {
    if (overrideMode !== "") return overrideMode
    if (ambient === "settings") return "idle"   // the cog is drawn on top
    if (ambient === "about") return "mind-blown"
    if (status === "sleeping") return "sleeping"
    // Music is an idle face; a sleeping Omi stays asleep.
    if (media === "music" && status === "idle") return musicMode
    return Animations.modeFor(status)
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
    running: root.hovered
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
    listenPulseLoop.interval = Animations.loopMs("listening")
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

  // Where the settings cog is, in item pixels: the left-eye socket. Used to
  // make the spinning wheel itself close the settings window.
  function gearHit(px, py) {
    if (!root.gearVisible) return false;
    var v = OmiKitData.kit.view, g = OmiKitData.kit.grid;
    var vw = v[2], vh = v[3];
    var cell = Math.max(1, Math.floor(Math.min(width / vw, height / vh) * g + 1e-6));
    var s = cell / g;
    var ox = (width - vw * s) / 2 - v[0] * s;
    var oy = (height - vh * s) / 2 - v[1] * s;
    var gcx = 110 * s + ox;
    var gcy = 130 * s + oy;
    var r = 28 * s;
    var dx = px - gcx, dy = py - gcy;
    return dx * dx + dy * dy <= r * r;
  }

  // Where the mouth is, in item pixels: the kit-space patch under the eyes
  // the talking bar lives in, mapped through the same whole-cell transform
  // the canvas uses. Generous enough to be an easy click target.
  function mouthHit(px, py) {
    var v = OmiKitData.kit.view, g = OmiKitData.kit.grid;
    var vw = v[2], vh = v[3];
    var cell = Math.max(1, Math.floor(Math.min(width / vw, height / vh) * g + 1e-6));
    var s = cell / g;
    var ox = (width - vw * s) / 2 - v[0] * s;
    var oy = (height - vh * s) / 2 - v[1] * s;
    return px >= 112 * s + ox && px <= 188 * s + ox &&
           py >= 180 * s + oy && py <= 238 * s + oy;
  }
  Behavior on stretchX { SpringAnimation { spring: root.stretchSpring; damping: root.stretchDamping; epsilon: 0.0005 } }
  Behavior on stretchY { SpringAnimation { spring: root.stretchSpring; damping: root.stretchDamping; epsilon: 0.0005 } }

  // Rolling: a little lean in the direction of travel, then upright again.
  property real tilt: 0
  rotation: tilt
  Behavior on tilt { SpringAnimation { spring: 2.4; damping: 0.24; epsilon: 0.1 } }
  Timer {
    id: tiltTimer
    interval: 240
    onTriggered: root.tilt = 0
  }

  width: viewPixels
  height: viewPixels

  // Grabbed: stretch toward the drag, squash across it. The whole body leans
  // into the motion, like the water balloon it is.
  function grabMove(dx, dy) {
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
    stretchX = squashX;
    stretchY = squashY;
    squashTimer.restart();
  }

  function roll(dx) {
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
      playedMode = ""
      applyMode(currentMode())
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
      applyMode(Animations.modeFor("idle"))
      playTimer.interval = 1500
    } else {
      if (internal.player && internal.player.modes[playedMode]) {
        internal.player.set(playedMode)
      }
      playTimer.interval = Math.max(600, (Animations.hold(playedMode) + 0.8) * 1000)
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
    (ambient === "settings" && !playActive) || playedMode === "settings"

  // The mute face (closed-eye bars + badge) is visible when listening is
  // muted and asleep is not: sleeping holds the listening mute itself, so
  // the muted look would otherwise steal every sleeping frame. The hold is
  // not the user's mute; it is the sleep. An About playback of any effect
  // takes over the face while it runs.
  readonly property bool muteVisible:
    (muted && status !== "sleeping" && !playActive) || playedMode === "mute"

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

  readonly property string label: Animations.label(mode)

  QtObject {
    id: internal
    property var player: null
    property string moodBase: ""
    property real moodUntil: 0
  }

  function lookAt(dx, dy) {
    if (internal.player) internal.player.look(dx, dy);
  }

  function lookCenter() {
    lookAt(0, 0);
  }

  function applyMode(id) {
    if (!internal.player || !internal.player.modes[id]) return;
    internal.player.set(id);
    canvas.requestPaint();
  }

  Component.onCompleted: {
    internal.player = new OmiPlayer.Omi(null, OmiKitData.kit, {
      color: null,
      speed: 1,
      rest: 1,
      animate: root.animate,
      bodyMotion: root.bodyMotion,
      mode: root.effectiveMode
    });
    canvas.requestPaint();
  }

  onStatusChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onOverrideModeChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
  onMutedChanged: { if (root.pulseListening) root.stopPulse(); applyMode(currentMode()) }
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
    canvas.requestPaint();
  }

  onBodyMotionChanged: {
    if (internal.player) internal.player.bodyMotion = bodyMotion;
    canvas.requestPaint();
  }

  onMoodChanged: {
    if (!internal.player) return;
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

      var v = OmiKitData.kit.view, g = OmiKitData.kit.grid;
      var vw = v[2], vh = v[3];
      // Whole-cell scale: every bar the same thickness (kit README).
      var cell = Math.max(1, Math.floor(Math.min(width / vw, height / vh) * g + 1e-6));
      var s = cell / g;
      var ox = (width - vw * s) / 2 - v[0] * s;
      var oy = (height - vh * s) / 2 - v[1] * s;
      // Squash/stretch about the feet, then snap the edges to pixels.
      var px = width / 2, py = height;
      var sx = root.stretchX;
      var sy = root.stretchY * (1 + 0.014 * root.breath);

      ctx.fillStyle = root.ink;
      var rects = p.rects();
      for (var i = 0; i < rects.length; i++) {
        var r = rects[i];
        if (r.o <= 0.001 || r.w <= 0 || r.h <= 0) continue;
        // The gear takes the left eye's place.
        if (root.gearVisible &&
            Math.abs(r.x + r.w / 2 - 110) + Math.abs(r.y + r.h / 2 - 130) < 32) continue;
        // The mute face takes both eyes' place. The L1-48 window around the
        // idle sockets covers every eye the face can wear while muted —
        // idle, listening, thinking's gaze, warning's offset, all the moods'
        // brows and tears (40 at most) — while the listening waves, the
        // warning placard and the thinking sparkles stay at least 80 clear.
        if (root.muteVisible &&
            (Math.abs(r.x + r.w / 2 - 110) + Math.abs(r.y + r.h / 2 - 130) < 48 ||
             Math.abs(r.x + r.w / 2 - 190) + Math.abs(r.y + r.h / 2 - 130) < 48)) continue;
        var x0 = Math.round(px + (r.x * s + ox - px) * sx);
        var x1 = Math.round(px + ((r.x + r.w) * s + ox - px) * sx);
        var y0 = Math.round(py + (r.y * s + oy - py) * sy);
        var y1 = Math.round(py + ((r.y + r.h) * s + oy - py) * sy);
        if (x1 <= x0 || y1 <= y0) continue;
        ctx.globalAlpha = Math.min(1, r.o);
        ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
      }
      // The mute face: flat closed-eye bars where the eyes were — 15 units
      // above sleep's, so a muted Omi reads as "off", not "asleep"; the
      // badge below says why.
      if (root.muteVisible) {
        ctx.globalAlpha = 1;
        var lx0 = Math.round(px + (95 * s + ox - px) * sx);
        var lx1 = Math.round(px + (125 * s + ox - px) * sx);
        var ly0 = Math.round(py + (125 * s + oy - py) * sy);
        var ly1 = Math.round(py + (135 * s + oy - py) * sy);
        if (lx1 > lx0 && ly1 > ly0) ctx.fillRect(lx0, ly0, lx1 - lx0, ly1 - ly0);
        var rx0 = Math.round(px + (175 * s + ox - px) * sx);
        var rx1 = Math.round(px + (205 * s + ox - px) * sx);
        var ry0 = Math.round(py + (125 * s + oy - py) * sy);
        var ry1 = Math.round(py + (135 * s + oy - py) * sy);
        if (rx1 > rx0 && ry1 > ry0) ctx.fillRect(rx0, ry0, rx1 - rx0, ry1 - ry0);
      }
      // Settings open alone: a traditional cog turns where the left eye was.
      // It is drawn in item space so the rotation is real; the kit's pixel
      // look still holds because the canvas has antialiasing off.
      if (root.gearVisible) {
        var gcx = px + (110 * s + ox - px) * sx;
        var gcy = py + (130 * s + oy - py) * sy;
        var gr = 21 * s;
        var ang = (Date.now() % 6000) / 6000 * Math.PI * 2;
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
      }

      // Our talking mouth, in kit units under the eyes: a bar that opens with
      // the envelope. The kit itself has no mouth pieces.
      if (root.mouth > 0.01) {
        ctx.globalAlpha = 1;
        var mx0 = Math.round(px + (124 * s + ox - px) * sx);
        var mx1 = Math.round(px + (176 * s + ox - px) * sx);
        var my0 = Math.round(py + (200 * s + oy - py) * sy);
        var my1 = Math.round(py + ((200 + 4 + 16 * root.mouth) * s + oy - py) * sy);
        if (mx1 > mx0 && my1 > my0) ctx.fillRect(mx0, my0, mx1 - mx0, my1 - my0);
      } else if (root.hoverMouth) {
        // Hovering the hidden mouth: show it closed and slowly breathing.
        ctx.globalAlpha = 0.55 + 0.25 * root.hoverPulse;
        var hx0 = Math.round(px + (124 * s + ox - px) * sx);
        var hx1 = Math.round(px + (176 * s + ox - px) * sx);
        var hy0 = Math.round(py + (200 * s + oy - py) * sy);
        var hy1 = Math.round(py + ((204 + 6 * root.hoverPulse) * s + oy - py) * sy);
        if (hx1 > hx0 && hy1 > hy0) ctx.fillRect(hx0, hy0, hx1 - hx0, hy1 - hy0);
      }
      // The mute badge: a small crossed square at Omi's top-right, drawn
      // in the same ink. With the mute face — and not while asleep, where
      // the sleep itself holds the mute and the face already says so.
      if (root.muteVisible) {
        ctx.globalAlpha = 0.9;
        ctx.strokeStyle = root.ink;
        ctx.lineWidth = 2;
        var bx = width - 30, by = 8, bs = 18;
        ctx.strokeRect(bx, by, bs, bs);
        ctx.beginPath();
        ctx.moveTo(bx + 3, by + bs - 3);
        ctx.lineTo(bx + bs - 3, by + 3);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
  }

  FrameAnimation {
    running: true
    onTriggered: {
      var p = internal.player;
      if (!p) return;
      if (internal.moodUntil > 0 && Date.now() >= internal.moodUntil) {
        internal.moodUntil = 0;
        if (internal.moodBase !== "") {
          // Return to whatever Omi is *now* (sleeping, music, …), not the
          // mode that happened to be active when the reaction started.
          p.set(root.effectiveMode);
          internal.moodBase = "";
        }
      }
      p.frame(Date.now());
      canvas.requestPaint();
    }
  }
}
