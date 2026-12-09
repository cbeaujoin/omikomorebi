.pragma library

// The single panel-layout library.
//
// Where the chat and settings cards sit on screen is pure math on
// four inputs: Omi's box (position + size, in the screen-local frame the
// panel margins use), the screen's size, the bars' reserved zones on it, and
// which panels are open. The
// chat takes one side of Omi; the settings takes the other side when there is
// room, otherwise it stacks directly above or below the chat. `layout(ctx)`
// is the only function; it returns the margins and sizes of both cards, and
// nothing else in the plugin keeps a second copy of this math.

// Card sizes, in screen pixels.
var chatCardW = 380
var chatCardH = 500
var settingsCardW = 460
var settingsCardH = 660

// The gap between Omi (or one card) and the next card.
var panelGap = 10
// Every card keeps this far from the screen edge, or from a bar's reserved
// zone on that side (`ctx.insets`), so a card never opens under the bar.
var screenEdge = 8

// One card against Omi's side: the top edge sits at Omi's bottom, clamped to
// the screen.
function sideTop(omiY, omiSize, screenH, height) {
  return Math.max(8, Math.min(omiY + omiSize - height, screenH - height - 8))
}

// ctx: {omiX, omiY, omiSize, screenW, screenH, insets, chatOpen, settingsOpen}
//
// omiX/omiY are Omi's box in the screen-local frame the panel margins
// use (global pixels minus the screen origin). `insets` is the bars'
// reserved zones, {top, right, bottom, left} (each optional, 0 by default).
// Returns the margins and sizes of the two cards: {chatX, chatY, chatW,
// chatH, settingsX, settingsY, settingsW, settingsH}.
function layout(ctx) {
  const omiX = ctx.omiX
  const omiY = ctx.omiY
  const omiSize = ctx.omiSize
  const screenW = ctx.screenW
  const screenH = ctx.screenH
  const chatOpen = ctx.chatOpen === true
  const settingsOpen = ctx.settingsOpen === true
  const insets = ctx.insets || {}
  // The free frame every card stays inside.
  const minX = screenEdge + (insets.left || 0)
  const maxX = screenW - screenEdge - (insets.right || 0)
  const minY = screenEdge + (insets.top || 0)
  const maxY = screenH - screenEdge - (insets.bottom || 0)

  const chatFitsRight =
    omiX + omiSize + panelGap + chatCardW <= maxX
  const chatPanelX = chatFitsRight
    ? omiX + omiSize + panelGap
    : Math.max(minX, omiX - chatCardW - panelGap)

  const settingsAloneFitsRight =
    omiX + omiSize + panelGap + settingsCardW <= maxX
  const settingsOppositeFits = chatFitsRight
    ? (omiX - panelGap - settingsCardW >= minX)
    : (omiX + omiSize + panelGap + settingsCardW <= maxX)

  // Both open with no room for a side each: stack them in one column on the
  // chat's side, settings above, chat below, bottom-aligned to Omi/screen.
  const settingsStacked =
    chatOpen && settingsOpen && !settingsOppositeFits
  const stackBottom = Math.min(omiY + omiSize, maxY)
  const stackTop =
    Math.max(minY, stackBottom - (settingsCardH + panelGap + chatCardH))

  const chatPanelY = settingsStacked
    ? stackTop + settingsCardH + panelGap
    : Math.max(minY, Math.min(omiY + omiSize - chatCardH, maxY - chatCardH))

  let settingsPanelX
  if (!chatOpen) {
    settingsPanelX = settingsAloneFitsRight
      ? omiX + omiSize + panelGap
      : Math.max(minX, omiX - settingsCardW - panelGap)
  } else if (settingsOppositeFits) {
    settingsPanelX = chatFitsRight
      ? omiX - panelGap - settingsCardW
      : omiX + omiSize + panelGap
  } else {
    settingsPanelX = chatPanelX
  }
  const settingsPanelY = settingsStacked
    ? stackTop
    : Math.max(minY, Math.min(omiY + omiSize - settingsCardH, maxY - settingsCardH))

  return {
    chatX: chatPanelX, chatY: chatPanelY, chatW: chatCardW, chatH: chatCardH,
    settingsX: settingsPanelX, settingsY: settingsPanelY,
    settingsW: settingsCardW, settingsH: settingsCardH
  }
}
