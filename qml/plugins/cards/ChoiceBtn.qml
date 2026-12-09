pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls


// A choice, rendered the same way in Settings and in the first-run wizard.
// `tip` explains a visible-but-disabled control (or spells out a squeezed
// label); the row's help text stays the fuller explanation.

Rectangle {
  id: host
  // The host card (Settings or the setup wizard) supplies the theme and
  // the pure-view dialect; the control never writes config itself.
  property var dialect: null
  property string label: ""
  property bool active: false
  property string tip: ""
  signal clicked()
  height: host.dialect.buttonHeight
  // Sized for the bold (selected) label, so picking a chip never shifts the
  // row it sits in.
  width: Math.max(44, boldLabel.advanceWidth + 20)
  TextMetrics {
    id: boldLabel
    text: host.label
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(11)
    font.bold: true
  }
  radius: 6
  opacity: enabled ? 1 : 0.38
  color: host.active ? Qt.rgba(host.dialect.accent.r, host.dialect.accent.g, host.dialect.accent.b, 0.22)
                     : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.06)
  border.width: 1
  border.color: host.active ? host.dialect.accent : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.25)

  Text {
    id: labelText
    anchors.centerIn: parent
    // A fixed-width button (the four listening modes use a two-column grid)
    // must clip rather than spill its label over the frame.
    width: Math.min(implicitWidth, host.width - 16)
    horizontalAlignment: Text.AlignHCenter
    elide: Text.ElideRight
    text: host.label
    // The chip's fill and border carry the accent; the label stays in full
    // foreground and goes bold. An accent-coloured label read as disabled on
    // a low-chroma theme (a grey accent is darker than the foreground), so
    // "selected" and "greyed out" looked the same.
    color: host.dialect.foreground
    font.bold: host.active
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(11)
  }
  // Keyboard and screen readers: Tab reaches the control, Return/Enter/Space
  // press it (as the shell's Ui/Button does), and it announces its name.
  activeFocusOnTab: host.enabled
  Keys.onReturnPressed: host.clicked()
  Keys.onEnterPressed: host.clicked()
  Keys.onSpacePressed: host.clicked()
  Accessible.role: Accessible.Button
  Accessible.name: host.label
  Accessible.description: host.tip
  Accessible.checkable: true
  Accessible.checked: host.active
  Accessible.onPressAction: host.clicked()
  // The focus ring: drawn inside the control, so a clipping scroll area
  // cannot cut it off.
  Rectangle {
    anchors.fill: parent
    radius: host.radius
    color: "transparent"
    border.width: 2
    border.color: host.dialect.accent
    visible: host.activeFocus
  }
  HoverHandler { id: choiceHover; enabled: host.tip !== "" }
  ToolTip.visible: choiceHover.hovered && host.tip !== ""
  ToolTip.delay: 350
  ToolTip.text: host.tip
  MouseArea {
    anchors.fill: parent
    enabled: host.enabled
    cursorShape: host.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: host.clicked()
  }
}
