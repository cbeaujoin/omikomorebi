pragma ComponentBehavior: Bound
import "../Size.js" as Size
import QtQuick
import QtQuick.Controls


// The shared 160–320 slider and the wheel/right-drag hint.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
        Row {
          width: parent.width
          spacing: 8
          Slider {
            id: sizeSlider
            width: parent.width - 56
            height: 24
            from: Size.MIN
            to: Size.MAX
            stepSize: 1
            live: true
            value: host.dialect.liveSize
            onMoved: sizeTimer.restart()
            onPressedChanged: {
              if (!pressed) {
                sizeTimer.stop()
                host.dialect.sizeRequested(Math.round(value))
              }
            }
            // The wheel over the slider uses the same step as the wheel over
            // the character, and is swallowed here so the page does not scroll.
            MouseArea {
              anchors.fill: parent
              acceptedButtons: Qt.NoButton
              hoverEnabled: true
              onWheel: function (wheel) {
                wheel.accepted = true
                var next = Size.next(sizeSlider.value, wheel.angleDelta.y)
                sizeSlider.value = next
                host.dialect.sizeRequested(next)
              }
            }
            // One command per drag frame is wasteful; 30 ms still feels live.
            Timer {
              id: sizeTimer
              interval: 30
              onTriggered: host.dialect.sizeRequested(Math.round(sizeSlider.value))
            }
            background: Rectangle {
              x: 0
              y: (sizeSlider.height - height) / 2
              width: sizeSlider.width
              height: 4
              radius: 2
              color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.15)
              Rectangle {
                width: sizeSlider.visualPosition * parent.width
                height: parent.height
                radius: 2
                color: host.dialect.accent
              }
            }
            handle: Rectangle {
              x: sizeSlider.visualPosition * (sizeSlider.width - width)
              y: (sizeSlider.height - height) / 2
              width: 14
              height: 14
              radius: 7
              color: host.dialect.accent
              border.width: 2
              border.color: host.dialect.background
            }
          }
          Text {
            width: 48
            anchors.verticalCenter: parent.verticalCenter
            horizontalAlignment: Text.AlignRight
            text: Math.round(sizeSlider.value) + " px"
            color: host.dialect.foreground
            font.family: host.dialect.fontFamily
            font.pixelSize: host.dialect.fontPx(10)
          }
        }
        Connections {
          target: host.dialect
          function onLiveSizeChanged() {
            if (!sizeSlider.pressed) sizeSlider.value = host.dialect.liveSize
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "160\u2013320 px, continuously. The wheel moves in " + Size.STEP
                + " px steps (160 \u00b7 200 \u00b7 240 \u00b7 280 \u00b7 320); right-drag resizes freely and snaps on release."
        }}
