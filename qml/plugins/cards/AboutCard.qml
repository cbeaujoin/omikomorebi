pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import "../omi/Animations.js" as Animations

// About Omi: its own window now, opened from the right-click menu. The live
// animation select and preview live here; the settings card is back to
// settings only.
Item {
  id: root

  property string version: ""
  property string author: ""
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"
  property string previewMode: "idle"

  signal closeRequested()
  signal playAnimation(string id, int times)
  signal stopRequested()

  readonly property int buttonHeight: 26

  readonly property var animations: {
    return Animations.sorted().map(function (m) {
      return {
        id: String(m.id),
        text: String(m.name) + (m.group ? "  ·  " + m.group : ""),
        kind: String(m.kind || "state")
      }
    })
  }

  function animationIndex(id) {
    for (var i = 0; i < animations.length; i++) {
      if (animations[i].id === id) return i
    }
    return 0
  }

  readonly property string animationLabel: Animations.label(previewMode)

  component Btn: Rectangle {
    id: btn
    property string label: ""
    property bool active: false
    signal clicked()
    height: root.buttonHeight
    width: Math.max(44, labelText.implicitWidth + 20)
    radius: 6
    color: btn.active ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
    border.width: 1
    border.color: btn.active ? root.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

    Text {
      id: labelText
      anchors.centerIn: parent
      text: btn.label
      color: btn.active ? root.accent : root.foreground
      font.pixelSize: 11
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: btn.clicked()
    }
  }

  // A dropdown that draws its own list (the ComboBox popup could not carry
  // its delegate model across this component boundary). `openDown` keeps the
  // list inside this shorter window.
  component Select: Item {
    id: sel
    property var options: []
    property int currentIndex: 0
    property bool openDown: false
    signal activated(int index)

    readonly property string currentText: {
      if (currentIndex < 0 || currentIndex >= options.length) return ""
      return String(options[currentIndex].text || "")
    }

    height: root.buttonHeight + 4
    width: 200

    Rectangle {
      anchors.fill: parent
      radius: 6
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
      border.width: 1
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)

      Text {
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.right: arrow.left
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        text: sel.currentText
        color: root.foreground
        font.pixelSize: 11
        elide: Text.ElideRight
      }
      Text {
        id: arrow
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: "v"
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
        font.pixelSize: 9
      }
      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: popup.opened ? popup.close() : popup.open()
      }
    }

    Popup {
      id: popup
      x: 0
      y: sel.openDown ? sel.height + 2 : -height - 2
      width: sel.width
      height: Math.min(list.contentHeight + 8, 300)
      padding: 4

      background: Rectangle {
        radius: 8
        color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.99)
        border.width: 1
        border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.25)
      }

      contentItem: ListView {
        id: list
        clip: true
        model: sel.options
        currentIndex: sel.currentIndex
        boundsBehavior: Flickable.StopAtBounds

        delegate: Item {
          id: row
          required property int index
          required property var modelData
          width: list.width
          height: 26

          Rectangle {
            anchors.fill: parent
            radius: 5
            color: hover.hovered
              ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.18)
              : (row.index === sel.currentIndex
                 ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.10)
                 : "transparent")
          }
          Text {
            anchors.left: parent.left
            anchors.leftMargin: 8
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            text: row.modelData ? String(row.modelData.text || "") : ""
            color: row.index === sel.currentIndex ? root.accent : root.foreground
            font.pixelSize: 11
            elide: Text.ElideRight
          }
          HoverHandler { id: hover }
          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: {
              sel.activated(row.index)
              popup.close()
            }
          }
        }
      }
    }
  }

  Rectangle {
    anchors.fill: parent
    radius: 12
    color: Qt.rgba(root.background.r, root.background.g, root.background.b, 0.96)
    border.width: 1
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.2)

    MouseArea { anchors.fill: parent; onClicked: {} }

    Column {
      anchors.fill: parent
      anchors.margins: 16
      spacing: 8

      Item {
        width: parent.width
        height: 28
        Text {
          anchors.verticalCenter: parent.verticalCenter
          text: "About Omi"
          color: root.foreground
          font.pixelSize: 18
          font.bold: true
        }
        Btn {
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          label: "close"
          onClicked: root.closeRequested()
        }
      }

      Text {
        text: "Omikomorebi" + (root.version !== "" ? "  " + root.version : "")
        color: root.foreground
        font.pixelSize: 13
        font.bold: true
      }
      Text {
        text: "Omi by " + (root.author !== "" ? root.author : "Omarchy") + "  ·  omi-kit v1"
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5)
        font.pixelSize: 10
      }

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
        font.pixelSize: 10
        text: "Pick an animation; Omi plays it on the desktop, not in this window."
      }

      Select {
        id: animation
        width: parent.width
        options: root.animations
        currentIndex: root.animationIndex(root.previewMode)
        openDown: true
        onActivated: function (index) {
          root.previewMode = String(root.animations[index].id)
          root.playAnimation(root.previewMode, 3)
        }
      }

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        text: root.animationLabel
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
        font.pixelSize: 10
      }

      Row {
        spacing: 6
        Btn {
          label: "play"
          onClicked: root.playAnimation(root.previewMode, 3)
        }
        Btn { label: "stop"; onClicked: root.stopRequested() }
      }

      Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.45)
        font.pixelSize: 10
        text: "Play runs the selected animation three times on Omi, with a short gap " +
              "between. Stop returns him to his current face. Omi is one colour: the " +
              "ink chosen in Settings."
      }
    }
  }
}
