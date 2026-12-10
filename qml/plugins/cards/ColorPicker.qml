pragma ComponentBehavior: Bound

import QtQuick
import qs.Commons as Commons

// A small HSV color picker for Omi's ink: three gradient sliders, a live
// preview, the two house colors, and an apply button. No text input.
Item {
  id: root

  property color startColor: "#9ece6a"
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"
  property int hue: 0      // 0..360
  property real sat: 1     // 0..1
  property real val: 1     // 0..1

  signal chosen(color value)
  signal cancelled()

  readonly property color current: Qt.hsva(hue / 360, sat, val, 1)

  implicitWidth: 420
  implicitHeight: 330

  function load(color) {
    if (color === undefined || color === null) return
    var c = Qt.color(color)
    if (!c || !c.valid) return
    var h = 0, s = 0, v = 0
    var r = c.r, g = c.g, b = c.b
    var max = Math.max(r, g, b), min = Math.min(r, g, b)
    v = max
    var d = max - min
    s = max === 0 ? 0 : d / max
    if (d === 0) h = 0
    else if (max === r) h = ((g - b) / d) % 6
    else if (max === g) h = (b - r) / d + 2
    else h = (r - g) / d + 4
    h = (h * 60 + 360) % 360
    root.hue = h
    root.sat = s
    root.val = v
  }

  function hex() {
    var c = current
    function h(v) { var s = Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16); return s.length < 2 ? "0" + s : s }
    return "#" + h(c.r) + h(c.g) + h(c.b)
  }

  Component.onCompleted: load(startColor)
  onStartColorChanged: load(startColor)

  component Channel: Item {
    id: bar
    property string kind: "hue"        // hue | sat | value
    property real value: 0
    property color sample: root.current
    signal moved(real value)

    width: parent ? parent.width : 0
    height: 24

    Canvas {
      id: paint
      anchors.fill: parent
      // A freshly opened picker used to show grey tracks until the first
      // drag: the first paint happened before layout/visibility settled.
      Component.onCompleted: requestPaint()
      onVisibleChanged: if (visible) requestPaint()
      onWidthChanged: requestPaint()
      onHeightChanged: requestPaint()
      onPaint: {
        var ctx = getContext("2d")
        ctx.clearRect(0, 0, width, height)
        var grad = ctx.createLinearGradient(0, 0, width, 0)
        if (bar.kind === "hue") {
          for (var i = 0; i <= 6; i++) grad.addColorStop(i / 6,
            Qt.hsva(i / 6, 1, 1, 1).toString())
        } else if (bar.kind === "sat") {
          grad.addColorStop(0, Qt.hsva(root.hue / 360, 0, root.val, 1).toString())
          grad.addColorStop(1, Qt.hsva(root.hue / 360, 1, root.val, 1).toString())
        } else {
          grad.addColorStop(0, "#000000")
          grad.addColorStop(1, Qt.hsva(root.hue / 360, root.sat, 1, 1).toString())
        }
        ctx.fillStyle = grad
        ctx.fillRect(0, 0, width, height)
      }
      Connections {
        target: root
        function onHueChanged() { paint.requestPaint() }
        function onSatChanged() { paint.requestPaint() }
        function onValChanged() { paint.requestPaint() }
      }
    }

    Rectangle {
      x: Math.max(0, Math.min(bar.width - width, bar.value * bar.width - width / 2))
      width: 10
      height: bar.height + 4
      anchors.verticalCenter: parent.verticalCenter
      radius: 5
      color: "transparent"
      border.width: 2
      border.color: "#ffffff"
      Rectangle {
        anchors.centerIn: parent
        width: 4
        height: parent.height - 6
        radius: 2
        color: "#101010"
      }
    }

    MouseArea {
      anchors.fill: parent
      onPressed: function (mouse) { bar.moved(Math.max(0, Math.min(1, mouse.x / bar.width))) }
      onPositionChanged: function (mouse) {
        if (pressed) bar.moved(Math.max(0, Math.min(1, mouse.x / bar.width)))
      }
    }
  }

  component Swatch: Rectangle {
    id: sw
    property color value: "#ffffff"
    signal picked()
    width: 26
    height: 26
    radius: 6
    color: sw.value
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: sw.picked()
    }
  }

  // Swallow clicks outside the panel while the picker is open.
  MouseArea { anchors.fill: parent; onClicked: {} }
  Rectangle {
    anchors.fill: parent
    color: Qt.rgba(0, 0, 0, 0.35)
  }

  Rectangle {
    anchors.centerIn: parent
    width: Math.min(parent.width - 16, 430)
    height: 336
    radius: 12
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.99)
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

    Column {
      anchors.fill: parent
      anchors.margins: 16
      spacing: 10

      Row {
        width: parent.width
        spacing: 10
        Rectangle {
          width: 34
          height: 34
          radius: 8
          color: root.current
          border.width: 1
          border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.4)
        }
        Text {
          anchors.verticalCenter: parent.verticalCenter
          text: "Custom color  " + root.hex()
          color: root.foreground
          font.family: Commons.Style.fontFamily
          font.pixelSize: Commons.Style.fontPx(13 / 12)
        }
      }

      Channel {
        kind: "hue"
        value: root.hue / 360
        onMoved: function (v) { root.hue = v * 360 }
      }
      Channel {
        kind: "sat"
        value: root.sat
        onMoved: function (v) { root.sat = v }
      }
      Channel {
        kind: "value"
        value: root.val
        onMoved: function (v) { root.val = v }
      }

      Text {
        text: "quick colors"
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.6)
        font.family: Commons.Style.fontFamily
        font.pixelSize: Commons.Style.fontPx(10 / 12)
      }
      Row {
        spacing: 8
        Swatch { value: "#9ece6a"; onPicked: root.load("#9ece6a") } // Omarchy green
        Swatch { value: root.accent; onPicked: root.load(root.accent) }
        Swatch { value: "#c0caf5"; onPicked: root.load("#c0caf5") }
        Swatch { value: "#e0af68"; onPicked: root.load("#e0af68") }
        Swatch { value: "#f7768e"; onPicked: root.load("#f7768e") }
        Swatch { value: "#bb9af7"; onPicked: root.load("#bb9af7") }
        Swatch { value: "#7dcfff"; onPicked: root.load("#7dcfff") }
        Swatch { value: "#f2f0f4"; onPicked: root.load("#f2f0f4") }
      }

      Row {
        width: parent.width
        spacing: 8
        Item { width: parent.width - 170; height: 1 }
        Rectangle {
          width: 80
          height: 30
          radius: 6
          color: "transparent"
          border.width: 1
          border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.3)
          Text {
            anchors.centerIn: parent
            text: "cancel"
            color: root.foreground
            font.family: Commons.Style.fontFamily
            font.pixelSize: Commons.Style.fontPx(12 / 12)
          }
          MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.cancelled() }
        }
        Rectangle {
          width: 80
          height: 30
          radius: 6
          color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
          border.width: 1
          border.color: root.accent
          Text {
            anchors.centerIn: parent
            text: "use"
            color: root.accent
            font.family: Commons.Style.fontFamily
            font.pixelSize: Commons.Style.fontPx(12 / 12)
          }
          MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.chosen(root.current) }
        }
      }
    }
  }
}
