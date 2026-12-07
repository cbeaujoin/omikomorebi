# Where it sits, when it moves, how it gets there

Movement has four layers, and **Idle mood is not one of them**.

**Where it sits** (`position_mode`) — the spots, in order:

| Place | Behaviour |
| --- | --- |
| Smart follow | The active window's **outer frame** (TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle), split into a **3×3 grid** of three vertical columns and three horizontal rows. The pointer's cell **asks for** a frame position, and **the character never covers the active window**: a position with no room outside it (a perch clamped onto the window at a screen edge) is replaced by the **nearest position that is outside** — ML falls back to MR, TL to TR — so the cell is intent, not a guarantee. At a corner the two outside choices (side-aligned or edge-aligned) are scored by **less overlap and more free gap**, with the pointer distance as the tie-break. The centre cell is a dead zone: from a diagonal corner it steps to that side's middle (BL/TL → ML, BR/TR → MR), otherwise it keeps the spot it has. When no position is outside (a full-screen or maximised window) he is forced to the **top middle** — the strip above an app's content is the most unused space on screen — wherever he was. A window/monitor change still re-anchors. Follows window switches; no autonomous roaming — the pointer is the clock. |
| Window corners | The active window's four corners, clockwise **TL → TR → BR → BL**. Each corner has two outside choices (side-aligned or edge-aligned); **outside the active window is a hard rule**, then the one with **less overlap and more free gap** wins. A spot clamped inside the window is only used when both choices are inside (a full-height window at the screen edge). A window switch follows to **TL**, then roaming steps through the four corners of the current active window — even while **Follow window switches** is on. |
| Window perimeter | The active window's eight frame stops, clockwise **TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle**. Each stop is used outside the window when it fits on the screen and clamped inside at the screen edge otherwise. A window switch follows to **TL**, then roaming walks the frame of the current active window — even while **Follow window switches** is on. |
| Screen corners | The screen's four corners, clockwise **TL → TR → BR → BL**. Screen-based: window switches never move it; a monitor change or first placement lands on **TL**. Roaming walks all four corners in order, including a corner a window covers. |
| Screen perimeter | The screen's eight rim stops: **TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle**. Screen-based: a monitor change or first placement lands on **TL**; roaming walks all eight in order, including a stop a window covers. |
| Whitespace | The empty space between windows. Follows re-park when the gaps change; roaming moves between gaps. When no gap fits, it behaves as **screen corners**: a follow lands on **TL**, then the roam walks the four-corner ring. |
| Manual | Only you move him. |

**Follow window switches** (`follow_active`) — whether a window change
re-anchors the window placements. Screen placements and Manual ignore it. The
pointer crossing from one window to another never triggers a move. For smart
follow, the pointer steers only while it is inside the active window; click
safety keeps the mouth and the menu reachable while it is on the character.

**Roaming** (`motion_profile`) — the minimum gap between autonomous moves:

| Profile | Dwell between autonomous moves |
| --- | --- |
| off | None; follows still work. |
| calm | 60 s |
| normal | 20 s |
| energetic | 8 s |

Roaming takes the **next** spot in the place's order. **Window corners** and
the **window perimeter** roam the current active window even while **Follow
window switches** is on: a window switch follows to TL, and the next dwell
steps to the next corner or frame stop. Smart follow is **cursor-steered**: the
pointer moves it between the frame stops while it is inside the active window,
with no clock. Manual never roams.

**How it moves** (`motion_on` + `motion_style`) — the visual transit only:

| `motion_on` | Behaviour |
| --- | --- |
| instant | The box jumps; no spring, CRT, roll or squash. |
| animated | `motion_style`: calm, bouncy, jelly, rolling, teleport, matrix or particles. |

Transit never changes where the character goes. Omi is position-only: the
styles that would deform it are disabled, and the stored style is kept for
the next character.

**Idle mood** (`idle_activity`) — the face, not the body:

| Level | Rotation |
| --- | --- |
| off | No idle moods; he keeps his state face. Agent reactions still show. |
| calm | 4 moods |
| balanced | 13 moods |
| lively | 23 moods |

The rotation never repeats the current mood and never uses a state face. An
agent's explicit reaction outside the level is skipped.

**What pauses.** Settings, the docked chat, the menu and the first-run wizard
are panels: movement and the idle rotation pause while one is up. The chat in
its own window does not pause, because it is a normal window rather than a
card beside the character. Panels never wake a sleeping character.

**The bubble.** It sits above by default. If the screen edge (or the bar) is in
the way it moves **below**, then **right**, then **left**; a bubble that fits
nowhere is clamped to the side with the most room. This is why the top perches
no longer reserve space for it.

