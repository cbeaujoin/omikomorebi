import QtQuick
import Quickshell
import "cards"

// The chat as a normal window: movable, resizable, and independent of the
// avatar's layer surface. The overlay creates it only while it is popped out
// (a LazyLoader), and destroys it on Dock or Close.
//
// Hyprland tiles new windows by default. To float it, a window rule matching
// the title "Omikomorebi chat" is enough; the README shows the Lua form.
FloatingWindow {
  id: win

  property var chat: ({})
  property var skills: []
  property string notice: ""
  // The daemon state, named as ChatCard names it: `state` would shadow the
  // window's own QML state.
  property string daemonState: ""
  property bool muted: false
  property bool alwaysListening: false
  property bool terminalAvailable: false
  property string terminalAgent: ""
  property color accent: "#9ece6a"
  property color foreground: "#cacccc"
  property color background: "#101010"
  property color urgent: "#f7768e"
  property string fontFamily: ""
  property real fontScale: 1

  signal send(string text)
  signal closeRequested()
  signal refresh()
  signal voiceRequested()
  signal voiceStopRequested()
  signal cancelRequested()
  signal copyRequested(string text)
  signal resetRequested()
  signal openRequested()
  signal terminalRequested(string text)
  signal permissionRequested(string id, string decision)
  signal dockRequested()

  title: "Omikomorebi chat"
  color: win.background
  implicitWidth: 460
  implicitHeight: 620
  visible: true

  // The window manager's close button ends the conversation view; the
  // overlay destroys this window when the chat closes or docks.
  onVisibleChanged: if (!visible) win.closeRequested()

  Shortcut {
    sequence: "Escape"
    // Escape ends a live turn, then the window: the shortcut is handled
    // before the card sees the key, so it has to ask the card itself.
    onActivated: {
      // A live turn is stopped and the window stays; with nothing running
      // Escape closes the window as before.
      if (card.cancelIfLive()) return
      win.closeRequested()
    }
  }

  ChatCard {
    id: card
    // A tiled compositor can make this window very wide; keep the conversation
    // a readable column instead of stretching bubbles to the screen edges.
    width: Math.min(parent.width, 640)
    height: parent.height
    x: (parent.width - width) / 2

    active: true
    poppedOut: true
    chat: win.chat
    skills: win.skills
    notice: win.notice
    daemonState: win.daemonState
    muted: win.muted
    alwaysListening: win.alwaysListening
    terminalAvailable: win.terminalAvailable
    terminalAgent: win.terminalAgent
    accent: win.accent
    foreground: win.foreground
    background: win.background
    urgent: win.urgent
    fontFamily: win.fontFamily
    fontScale: win.fontScale

    onSend: function (text) { win.send(text) }
    onVoiceRequested: win.voiceRequested()
    onVoiceStopRequested: win.voiceStopRequested()
    onCloseRequested: win.closeRequested()
    onRefresh: win.refresh()
    onCancelRequested: win.cancelRequested()
    onCopyRequested: function (text) { win.copyRequested(text) }
    onResetRequested: win.resetRequested()
    onOpenRequested: win.openRequested()
    onTerminalRequested: function (text) { win.terminalRequested(text) }
    onPermissionRequested: function (id, decision) {
      win.permissionRequested(id, decision)
    }
    onDockRequested: win.dockRequested()
  }
}
