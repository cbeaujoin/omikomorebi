pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// A dropdown that owns its popup: the delegate model cannot cross a component boundary.

Item {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
    property var options: []
    property int currentIndex: 0
    property bool openDown: true
    signal activated(int index)

    readonly property string currentText: {
      if (currentIndex < 0 || currentIndex >= options.length) return ""
      return String(options[currentIndex].text || "")
    }

    height: host.dialect.buttonHeight + 4
    width: 200
    // A disabled picker greys like Btn does; `enabled` itself already stops
    // the MouseArea and the popup's delegates from taking clicks.
    opacity: enabled ? 1 : 0.38
    onEnabledChanged: if (!enabled) popup.close()

    Rectangle {
      anchors.fill: parent
      radius: 6
      color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
      border.width: 1
      border.color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)

      Text {
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.right: arrow.left
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        text: host.currentText
        color: host.dialect.foreground
        font.pixelSize: 11
        elide: Text.ElideRight
      }
      Text {
        id: arrow
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: "v"
        color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
        font.pixelSize: 9
      }
      MouseArea {
        anchors.fill: parent
        cursorShape: host.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: popup.opened ? popup.close() : popup.open()
      }
    }

    Popup {
      id: popup
      x: 0
      y: host.openDown ? host.height + 2 : -height - 2
      width: host.width
      height: Math.min(list.contentHeight + 8, 280)
      padding: 4
      background: Rectangle {
        radius: 8
        color: Qt.rgba(host.dialect.background.r, host.dialect.background.g, host.dialect.background.b, 0.99)
        border.width: 1
        border.color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)
      }
      contentItem: ListView {
        id: list
        clip: true
        model: host.options
        currentIndex: host.currentIndex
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
              ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.18)
              : (row.index === host.currentIndex
                 ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.10)
                 : "transparent")
          }
          Text {
            anchors.left: parent.left
            anchors.leftMargin: 8
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            text: row.modelData ? String(row.modelData.text || "") : ""
            color: row.index === host.currentIndex ? host.dialect.accent : host.dialect.foreground
            font.pixelSize: 11
            elide: Text.ElideRight
          }
          HoverHandler { id: hover }
          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: {
              host.activated(row.index)
              popup.close()
            }
          }
        }
      }
    }
}
