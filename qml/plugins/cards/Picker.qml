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
  property string tip: ""
  signal activated(int index)

  // Both are recomputed when the list opens: the language list is long enough
  // that a fixed down/up anchor can leave its bottom rows off the panel.
  property bool popupDown: true
  property int popupMaxHeight: 280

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

  // The picker is one control: Tab reaches it, Up/Down move the list,
  // Return/Enter picks, typing jumps by prefix, and a screen reader reads
  // it as a combo box with the current text.
  activeFocusOnTab: host.enabled
  Accessible.role: Accessible.ComboBox
  Accessible.name: host.currentText
  Accessible.description: host.tip
  Accessible.onPressAction: {
    host.forceActiveFocus()
    popup.open()
  }

  function placePopup() {
    var win = host.window
    if (!win) {
      host.popupDown = host.openDown
      host.popupMaxHeight = 280
      return
    }
    var target = win.contentItem || win
    var pos = host.mapToItem(target, 0, 0)
    var below = Math.max(0, win.height - pos.y - host.height - 12)
    var above = Math.max(0, pos.y - 12)
    var wanted = Math.min(host.options.length * 26 + 8, 280)
    // Honour the caller's preferred side when it fits; otherwise take the
    // side with room. A long language list must never hang off the panel.
    var downFits = below >= wanted
    var upFits = above >= wanted
    if (downFits && upFits) host.popupDown = host.openDown
    else if (downFits) host.popupDown = true
    else if (upFits) host.popupDown = false
    else host.popupDown = below >= above
    host.popupMaxHeight = Math.min(280, host.popupDown ? below : above)
  }

  function activate(index) {
    if (index < 0 || index >= host.options.length) return
    host.activated(index)
    popup.close()
  }

  // Type-to-select: "f" finds Français through its English key, "р" finds it
  // through the shown name, and "r" finds Русский through its code. Start
  // after the current row, then wrap once, like a combo box.
  function startsWith(value, needle) {
    return String(value || "").toLowerCase().indexOf(needle) === 0
  }

  function selectPrefix(ch) {
    var needle = String(ch).toLowerCase()
    var opts = host.options
    // Continue from the highlighted row, so a second letter jumps onward from
    // the first match instead of starting at the stored value again.
    var from = list.currentIndex
    for (var pass = 0; pass < 2; pass++) {
      var start = pass === 0 ? from + 1 : 0
      for (var i = start; i < opts.length; i++) {
        var option = opts[i] || ({})
        if (startsWith(option.key, needle) || startsWith(option.text, needle)
            || startsWith(option.code, needle)) return i
      }
      if (from < 0) break
    }
    return -1
  }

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
      font.family: host.dialect.fontFamily
      font.pixelSize: host.dialect.fontPx(11)
      elide: Text.ElideRight
    }
    Text {
      id: arrow
      anchors.right: parent.right
      anchors.rightMargin: 8
      anchors.verticalCenter: parent.verticalCenter
      text: "v"
      color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
      font.family: host.dialect.fontFamily
      font.pixelSize: host.dialect.fontPx(9)
    }
    MouseArea {
      anchors.fill: parent
      enabled: host.enabled
      cursorShape: host.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
      onClicked: {
        host.forceActiveFocus()
        popup.opened ? popup.close() : popup.open()
      }
    }
    Rectangle {
      anchors.fill: parent
      radius: 6
      color: "transparent"
      border.width: 2
      border.color: host.dialect.accent
      visible: host.activeFocus
    }
  }

  HoverHandler { id: pickerHover; enabled: host.tip !== "" }
  ToolTip.visible: pickerHover.hovered && host.tip !== ""
  ToolTip.delay: 350
  ToolTip.text: host.tip

  Keys.onPressed: function (event) {
    if (!popup.opened) return
    if (event.key === Qt.Key_Escape) {
      popup.close()
      event.accepted = true
      return
    }
    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
      // `activate` closes the popup itself.
      activate(list.currentIndex)
      event.accepted = true
      return
    }
    if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
      var step = event.key === Qt.Key_Down ? 1 : -1
      var next = Math.max(0, Math.min(list.count - 1, list.currentIndex + step))
      list.currentIndex = next
      list.positionViewAtIndex(next, ListView.Contain)
      event.accepted = true
      return
    }
    if (event.text.length === 1 && !(event.modifiers & Qt.ControlModifier)) {
      var hit = host.selectPrefix(event.text)
      if (hit >= 0) {
        list.currentIndex = hit
        list.positionViewAtIndex(hit, ListView.Contain)
        event.accepted = true
      }
    }
  }

  Popup {
    id: popup
    x: 0
    y: host.popupDown ? host.height + 2 : -height - 2
    width: host.width
    height: Math.min(list.contentHeight + 8, host.popupMaxHeight)
    padding: 4
    onOpened: {
      host.placePopup()
      list.currentIndex = host.currentIndex
      list.positionViewAtIndex(host.currentIndex, ListView.Contain)
      // The first pass can change the popup height, which is also its upward
      // anchor; re-clamp once the new geometry has been applied.
      Qt.callLater(host.placePopup)
    }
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
        Accessible.role: Accessible.MenuItem
        Accessible.name: modelData ? String(modelData.text || "") : ""
        Accessible.checked: row.index === list.currentIndex
        Rectangle {
          anchors.fill: parent
          radius: 5
          color: hover.hovered
            ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.18)
            : (row.index === list.currentIndex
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
          // The row's tint marks the current entry; the text stays readable
          // (an accent label read as disabled on a low-chroma theme).
          color: host.dialect.foreground
          font.bold: row.index === list.currentIndex
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(11)
          elide: Text.ElideRight
        }
        HoverHandler { id: hover }
        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: host.activate(row.index)
        }
      }
    }
  }

  // A popup is placed relative to the picker at open time. Both cards scroll
  // their page, so a flick would leave it at stale coordinates (and possibly
  // outside the frame). Closing it is cheaper and clearer than chasing scroll.
  Connections {
    target: host.dialect && host.dialect.pageScroll ? host.dialect.pageScroll : null
    function onMovementStarted() { popup.close() }
  }
}
