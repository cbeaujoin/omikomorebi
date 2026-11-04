.pragma library

// The single panel-layout library.
//
// Where the chat, settings, and About cards sit on screen is pure math on
// three inputs: Omi's box (position + size, in the screen-local frame the
// panel margins use) and the screen's size, plus which panels are open. The
// chat takes one side of Omi; the settings takes the other side when there is
// room, otherwise it stacks directly above or below the chat; About fills the
// remaining room. `layout(ctx)` is the only function; it returns the margins
// and sizes of every card, and nothing else in the plugin keeps a second copy
// of this math.

// Card sizes, in screen pixels.
var chatCardW = 380
var chatCardH = 500
var settingsCardW = 460
var settingsCardH = 660
var aboutCardW = 420
var aboutCardH = 440

// The gap between Omi (or one card) and the next card. Every card also keeps
// a fixed 8 px from the screen edge; the literal is kept in the math below,
// the same way the overlay always wrote it.
var panelGap = 10

// One card against Omi's side: the top edge sits at Omi's bottom, clamped to
// the screen.
function sideTop(omiY, omiSize, screenH, height) {
  return Math.max(8, Math.min(omiY + omiSize - height, screenH - height - 8))
}

// One card stacked against another (About against the chat or settings):
// above when there is room, then below, then clamped over the reference.
function stackedY(height, refY, refH, screenH) {
  const above = refY - height - panelGap
  if (above >= 8) return above
  const below = refY + refH + panelGap
  if (below + height <= screenH - 8) return below
  return Math.max(8, Math.min(refY, screenH - height - 8))
}

// The side opposite a card's: its X, or -1 when there is no room there.
function oppositeX(omiX, omiSize, screenW, fitsRight, cardW) {
  if (fitsRight) {
    return omiX - panelGap - cardW >= 8 ? omiX - panelGap - cardW : -1
  }
  return omiX + omiSize + panelGap + cardW <= screenW - 8
    ? omiX + omiSize + panelGap : -1
}

// ctx: {omiX, omiY, omiSize, screenW, screenH, chatOpen, settingsOpen}
//
// omiX/omiY are Omi's box in the screen-local frame the panel margins
// use (global pixels minus the screen origin). Returns the margins and sizes
// of the three cards: {chatX, chatY, chatW, chatH, settingsX, settingsY,
// settingsW, settingsH, aboutX, aboutY, aboutW, aboutH}.
function layout(ctx) {
  const omiX = ctx.omiX
  const omiY = ctx.omiY
  const omiSize = ctx.omiSize
  const screenW = ctx.screenW
  const screenH = ctx.screenH
  const chatOpen = ctx.chatOpen === true
  const settingsOpen = ctx.settingsOpen === true

  const chatFitsRight =
    omiX + omiSize + panelGap + chatCardW <= screenW - 8
  const chatPanelX = chatFitsRight
    ? omiX + omiSize + panelGap
    : Math.max(8, omiX - chatCardW - panelGap)

  const settingsAloneFitsRight =
    omiX + omiSize + panelGap + settingsCardW <= screenW - 8
  const settingsOppositeFits = chatFitsRight
    ? (omiX - panelGap - settingsCardW >= 8)
    : (omiX + omiSize + panelGap + settingsCardW <= screenW - 8)

  // Both open with no room for a side each: stack them in one column on the
  // chat's side, settings above, chat below, bottom-aligned to Omi/screen.
  const settingsStacked =
    chatOpen && settingsOpen && !settingsOppositeFits
  const stackBottom = Math.min(omiY + omiSize, screenH - 8)
  const stackTop =
    Math.max(8, stackBottom - (settingsCardH + panelGap + chatCardH))

  const chatPanelY = settingsStacked
    ? stackTop + settingsCardH + panelGap
    : Math.max(8, Math.min(omiY + omiSize - chatCardH, screenH - chatCardH - 8))

  let settingsPanelX
  if (!chatOpen) {
    settingsPanelX = settingsAloneFitsRight
      ? omiX + omiSize + panelGap
      : Math.max(8, omiX - settingsCardW - panelGap)
  } else if (settingsOppositeFits) {
    settingsPanelX = chatFitsRight
      ? omiX - panelGap - settingsCardW
      : omiX + omiSize + panelGap
  } else {
    settingsPanelX = chatPanelX
  }
  const settingsPanelY = settingsStacked
    ? stackTop
    : Math.max(8, Math.min(omiY + omiSize - settingsCardH, screenH - settingsCardH - 8))

  function aboutOppositeChatX() {
    return oppositeX(omiX, omiSize, screenW, chatFitsRight, aboutCardW)
  }
  function aboutOppositeSettingsX() {
    return oppositeX(omiX, omiSize, screenW, settingsAloneFitsRight, aboutCardW)
  }

  let aboutPanelX
  if (!chatOpen && !settingsOpen) {
    aboutPanelX = omiX + omiSize + panelGap + aboutCardW <= screenW - 8
      ? omiX + omiSize + panelGap
      : Math.max(8, omiX - aboutCardW - panelGap)
  } else if (chatOpen && settingsOpen) {
    if (settingsOppositeFits) {
      aboutPanelX = chatPanelX
    } else if (chatFitsRight) {
      // One side: settings above the chat, about beside the chat.
      const right = chatPanelX + chatCardW + panelGap
      aboutPanelX = right + aboutCardW <= screenW - 8
        ? right
        : Math.max(8, chatPanelX - aboutCardW - panelGap)
    } else {
      const left = chatPanelX - aboutCardW - panelGap
      aboutPanelX = left >= 8
        ? left
        : Math.max(8, chatPanelX + chatCardW + panelGap)
    }
  } else if (chatOpen) {
    const opposite = aboutOppositeChatX()
    aboutPanelX = opposite >= 0 ? opposite : chatPanelX
  } else {
    const opposite = aboutOppositeSettingsX()
    aboutPanelX = opposite >= 0 ? opposite : settingsPanelX
  }

  let aboutPanelY
  if (!chatOpen && !settingsOpen) {
    aboutPanelY = sideTop(omiY, omiSize, screenH, aboutCardH)
  } else if (chatOpen && settingsOpen) {
    aboutPanelY = settingsOppositeFits
      ? stackedY(aboutCardH, chatPanelY, chatCardH, screenH)
      : chatPanelY
  } else if (chatOpen) {
    aboutPanelY = aboutOppositeChatX() >= 0
      ? sideTop(omiY, omiSize, screenH, aboutCardH)
      : stackedY(aboutCardH, chatPanelY, chatCardH, screenH)
  } else {
    aboutPanelY = aboutOppositeSettingsX() >= 0
      ? sideTop(omiY, omiSize, screenH, aboutCardH)
      : stackedY(aboutCardH, settingsPanelY, settingsCardH, screenH)
  }

  return {
    chatX: chatPanelX, chatY: chatPanelY, chatW: chatCardW, chatH: chatCardH,
    settingsX: settingsPanelX, settingsY: settingsPanelY,
    settingsW: settingsCardW, settingsH: settingsCardH,
    aboutX: aboutPanelX, aboutY: aboutPanelY, aboutW: aboutCardW, aboutH: aboutCardH
  }
}
