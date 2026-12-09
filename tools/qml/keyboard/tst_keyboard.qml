// Keyboard and screen-reader contract of the shared controls.
//
//   QT_QPA_PLATFORM=offscreen qmltestrunner -input tools/qml/keyboard
//   (mise run qml:keyboard:check; also run by `mise run check`)
//
// Tab reaches every enabled control and skips a disabled one, Return/Enter/
// Space press it, and each one carries an accessible name.
import QtQuick
import QtTest
import "../../../qml/plugins/cards"
Item {
  id: top; width: 400; height: 100
  QtObject { id: d; property int buttonHeight: 26; property color accent: "#798186"; property color foreground: "#cacccc"; property color urgent: "#de6145"
    property string fontFamily: ""; function fontPx(n) { return n } }
  property int presses: 0
  property string last: ""
  Row {
    ChoiceBtn { id: first; dialect: d; label: "theme"; active: true; onClicked: { top.presses++; top.last = "theme" } }
    ChoiceBtn { id: off; dialect: d; label: "gemini"; enabled: false; onClicked: top.last = "gemini" }
    PlayBtn { id: play; dialect: d; onClicked: { top.presses++; top.last = "play" } }
    RecBtn { id: rec; dialect: d; onClicked: { top.presses++; top.last = "rec" } }
    IconAction { id: close; glyph: "close"; hint: "Close"; onClicked: { top.presses++; top.last = "close" } }
  }
  TestCase {
    name: "keyboard"; when: windowShown
    function test_tab_order_skips_disabled_and_keys_press() {
      first.forceActiveFocus()
      compare(first.activeFocus, true)
      keyClick(Qt.Key_Space); compare(top.last, "theme")
      keyClick(Qt.Key_Tab); compare(play.activeFocus, true, "disabled chip is skipped")
      keyClick(Qt.Key_Return); compare(top.last, "play")
      keyClick(Qt.Key_Tab); compare(rec.activeFocus, true)
      keyClick(Qt.Key_Enter); compare(top.last, "rec")
      keyClick(Qt.Key_Tab); compare(close.activeFocus, true)
      keyClick(Qt.Key_Space); compare(top.last, "close")
      compare(top.presses, 4)
    }
    function test_accessible_names() {
      compare(first.Accessible.name, "theme")
      compare(first.Accessible.role, Accessible.Button)
      compare(first.Accessible.checked, true)
      compare(close.Accessible.name, "Close")
      compare(play.Accessible.name, "Play")
      compare(rec.Accessible.name, "Test the microphone")
    }
  }
}