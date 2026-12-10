import QtQuick
import QtQuick.Controls

// One drawn action: a glyph, a soft hover well, a tooltip.
//
// Shared by the chat (follow-ups, header) and the settings card (its close
// button), so the panel speaks one icon language. The glyphs are Canvas, like
// the play and record controls, so they do not depend on a font.
Rectangle {
  id: action
  // "again" (a loop), "continue" (an arrow), "simpler" (shortening lines),
  // "new" (+), "open" (external link), "terminal" (>_), "float"/"dock" (two
  // windows / one), "close" (a cross).
  property string glyph: "again"
  property bool on: true
  property string hint: ""
  // The consuming card's colours; set them once at the usage (or in a small
  // wrapper component) instead of hard-coding a panel palette here.
  property color ink: "#cacccc"
  property color accent: "#9ece6a"
  property color background: "#101010"
  signal clicked()

  width: 24
  height: 24
  radius: 5
  opacity: action.on ? 1 : 0.35
  // No frame: these are glyphs, not buttons. The hover is a soft well.
  color: action.on && actionHover.hovered
    ? Qt.rgba(action.ink.r, action.ink.g, action.ink.b, 0.10)
    : "transparent"

  Canvas {
    id: glyphCanvas
    anchors.fill: parent
    onPaint: {
      var ctx = getContext("2d")
      var ink = action.on && actionHover.hovered ? action.accent : action.ink
      // The loop's arrow head: angles, not state, so hoist them out of the
      // branch (a `var` in a block scope is hoisted anyway, and lint says so).
      var headAngle = -0.55
      var headX = 11 + 5.2 * Math.cos(headAngle)
      var headY = 11 + 5.2 * Math.sin(headAngle)
      ctx.clearRect(0, 0, width, height)
      ctx.strokeStyle = ink
      ctx.lineWidth = 1.5
      ctx.lineCap = "round"
      ctx.lineJoin = "round"
      if (action.glyph === "again") {
        ctx.beginPath()
        ctx.arc(11, 11, 5.2, -0.55, 4.55)
        ctx.stroke()
        // The arrow head closes the loop at its gap.
        ctx.beginPath()
        ctx.moveTo(headX - 3.6, headY - 1.6)
        ctx.lineTo(headX, headY)
        ctx.lineTo(headX - 0.6, headY - 4.2)
        ctx.stroke()
      } else if (action.glyph === "continue") {
        ctx.beginPath()
        ctx.moveTo(4, 11)
        ctx.lineTo(17, 11)
        ctx.stroke()
        ctx.beginPath()
        ctx.moveTo(12.2, 6.4)
        ctx.lineTo(17, 11)
        ctx.lineTo(12.2, 15.6)
        ctx.stroke()
      } else if (action.glyph === "simpler") {
        // Shorter and shorter lines: the same answer, less of it.
        ctx.beginPath()
        ctx.moveTo(4, 7); ctx.lineTo(17, 7)
        ctx.moveTo(4, 11); ctx.lineTo(13, 11)
        ctx.moveTo(4, 15); ctx.lineTo(9, 15)
        ctx.stroke()
      } else if (action.glyph === "new") {
        ctx.beginPath()
        ctx.moveTo(12, 5.5); ctx.lineTo(12, 18.5)
        ctx.moveTo(5.5, 12); ctx.lineTo(18.5, 12)
        ctx.stroke()
      } else if (action.glyph === "open") {
        // External link: a window with the arrow leaving through its corner.
        ctx.beginPath()
        ctx.moveTo(12, 6); ctx.lineTo(6, 6); ctx.lineTo(6, 18)
        ctx.lineTo(18, 18); ctx.lineTo(18, 12)
        ctx.stroke()
        ctx.beginPath()
        ctx.moveTo(11, 13); ctx.lineTo(19.5, 4.5)
        ctx.stroke()
        ctx.beginPath()
        ctx.moveTo(13.5, 4.5); ctx.lineTo(19.5, 4.5); ctx.lineTo(19.5, 10.5)
        ctx.stroke()
      } else if (action.glyph === "terminal") {
        // The project's own face: a prompt.
        ctx.beginPath()
        ctx.moveTo(6.5, 7.5); ctx.lineTo(12, 12); ctx.lineTo(6.5, 16.5)
        ctx.stroke()
        ctx.beginPath()
        ctx.moveTo(13.5, 16.5); ctx.lineTo(18, 16.5)
        ctx.stroke()
      } else if (action.glyph === "float") {
        // Two windows: the panel in one of its own.
        ctx.strokeRect(4.5, 5.5, 10.5, 9)
        ctx.fillStyle = action.background
        ctx.fillRect(9, 9.5, 10.5, 9)
        ctx.strokeRect(9, 9.5, 10.5, 9)
      } else if (action.glyph === "dock") {
        // One window, with the panel's own strip: back in the dock.
        ctx.strokeRect(4.5, 5.5, 15, 13)
        ctx.beginPath()
        ctx.moveTo(4.5, 15); ctx.lineTo(19.5, 15)
        ctx.stroke()
      } else {
        // close
        ctx.beginPath()
        ctx.moveTo(7, 7); ctx.lineTo(17, 17)
        ctx.moveTo(17, 7); ctx.lineTo(7, 17)
        ctx.stroke()
      }
    }
    Connections {
      target: action
      function onInkChanged() { glyphCanvas.requestPaint() }
      function onAccentChanged() { glyphCanvas.requestPaint() }
      function onBackgroundChanged() { glyphCanvas.requestPaint() }
    }
    Connections {
      target: actionHover
      function onHoveredChanged() { glyphCanvas.requestPaint() }
    }
  }

  // Keyboard and screen readers: Tab reaches the control, Return/Enter/Space
  // press it (as the shell's Ui/Button does), and it announces its name.
  activeFocusOnTab: action.on
  Keys.onReturnPressed: action.clicked()
  Keys.onEnterPressed: action.clicked()
  Keys.onSpacePressed: action.clicked()
  Accessible.role: Accessible.Button
  Accessible.name: action.hint !== "" ? action.hint : action.glyph
  Accessible.onPressAction: action.clicked()
  // The focus ring: drawn inside the control, so a clipping scroll area
  // cannot cut it off.
  Rectangle {
    anchors.fill: parent
    radius: action.radius
    color: "transparent"
    border.width: 2
    border.color: action.accent
    visible: action.activeFocus
  }
  HoverHandler { id: actionHover }
  ToolTip.visible: actionHover.hovered && action.hint !== ""
  ToolTip.delay: 400
  ToolTip.text: action.hint
  MouseArea {
    anchors.fill: parent
    enabled: action.on
    cursorShape: Qt.PointingHandCursor
    onClicked: action.clicked()
  }
}
