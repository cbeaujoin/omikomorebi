# Placement: where the character can sit

Seven places, one module each, and one dispatcher. A place says **where the
spots are**; `../roaming.py` says **whether and when** to take one.
`../hyprland.py` supplies the snapshot (the `hyprctl` state).

```
roaming.decide()  ──>  placement.follow(snap, box, mode, current, cursor, reanchor)
                  ──>  placement.next(snap, box, mode, current)
loops.desktop_loop ──>  "move x y" over the socket
```

## The dispatcher

```python
candidates(snap, box, mode, current=None) -> list[Spot]
follow(snap, box, mode, current, cursor=None, reanchor=False) -> Spot | None
next(snap, box, mode, current) -> Spot | None
```

`candidates` resolves the focused monitor, calls the place's `candidates`, and
keeps only on-screen spots. `follow` picks the place's follow decision; `next`
takes the next roam candidate. If a place has no candidate, the floor is the
fallback (except Manual, which has no spots).

There is no `tick()` in a place. The roaming policy owns every move decision.

## The place contract

```python
FOLLOWS_WINDOWS = True   # active-window changes are a reactive trigger
FOLLOWS_CURSOR = False   # the pointer chooses the spot (smart follow only)
ROAMS = True             # the motion profile may step to the next candidate

def candidates(active, box, mx, my, mw, mh, others, current=None) -> list[Spot]:
    ...
```

- `active` — the active window's dict (may be `{}`); `at`/`size` in pixels.
- `mx, my, mw, mh` — the monitor rectangle.
- `others` — the mapped windows on the monitor's shown workspaces (active and
  special) plus pinned ones; the active one is in there.
- `current` — the character's current top-left, or `None` on first placement.

The dispatcher keeps overlap with the active window possible. The
clear-of-other-windows filter now governs **whitespace** only (the default
`nearest` policy). The window places and the screen places take their ring as it
stands — corners and perimeters walk it in order and visit a covered stop — and
smart follow works over a neighbouring window when its frame position is there.

## The places and their orders

| Place | `FOLLOWS_WINDOWS` | `FOLLOWS_CURSOR` | `ROAMS` | Order |
|---|---|---|---|---|
| Smart follow | yes | **yes** (inside the active window) | no | 3×3 cells + weighted corner pair |
| Window corners | yes | no | **yes** (follow goes to TL) | TL → TR → BR → BL, one weighted spot each |
| Window perimeter | yes | no | **yes** (follow goes to TL) | TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle |
| Screen corners | no | no | yes (follow goes to TL) | TL → TR → BR → BL |
| Screen perimeter | no | no | yes (follow goes to TL) | TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle |
| Whitespace | yes | no | yes | gaps by distance, then size; screen corners when no gap fits |
| Manual | no | no | no | — |

- **Window perimeter** walks the active window's frame (see below). A follow
  always goes to **TL**; roaming steps the eight stops clockwise on the current
  active window **even while `follow_active` is on**.
- **Window corners** is the frame's four-corner subset but chooses one weighted
  spot per corner. A follow always goes to **TL**; roaming steps
  TL → TR → BR → BL on the current active window, also while following.
- **Screen corners** and the **screen perimeter** are screen-anchored: a window
  switch can never move them, and a monitor change or first placement follows
  to **TL**. Their roams walk every stop in order, without the "avoid other
  windows" clear filter, so a window-covered stop is still visited.
- **Whitespace** returns one anchor per empty rectangle, ordered by distance to
  the current spot (or the active window's centre on first placement), then by
  size. When no gap fits the box it returns the **screen corners** instead, so
  the follow lands on TL and the roam walks the four-corner ring; it never
  reaches the floor.
- **Manual** returns no candidates; the sleep tuck and the user's drags are the
  only moves.

## Smart follow in detail

Smart follow is the only cursor-steered place, and its hard rule is that the
character **never covers the active window**. It anchors on the window's outer
frame; `clamped_window_frame` turns the eight perches into screen positions,
and `smart_follow.outside()` keeps only those whose box does not overlap the
active window. No empty-gap or neighbour priority is applied.

The active window is split into a **3×3 grid**:

```
        left      centre     right
top     LT / TL     T        RT / TR
middle     L                  R
bottom  LB / BL     B        RB / BR
```

- The pointer's cell **asks for** a position; it does not guarantee one.
- If that position is outside the window, it is used.
- If it is not (its perch was clamped onto the window at a screen edge), the
  follow takes the **nearest position that is outside** to it, ignoring the
  cell: ML falls back to MR, TL to TR, and so on. `_nearest()` does this,
  with `HYSTERESIS` keeping the current spot when it is (almost) as close to
  what the cell asked for as the winner.
- The four **corner cells have two outside choices**: side-aligned
  (`Left-Bottom`) or edge-aligned (`Bottom-Left`). The pair is clamped to the
  screen; members that cover the active window are dropped, and the rest is
  scored. If both members are inside, the weighted choice is only the
  *wanted* point for the nearest-outside fallback.
- The **centre cell** has no frame stop of its own: from a diagonal corner it
  steps to that side's middle (BL/TL → ML, BR/TR → MR); otherwise it keeps the
  spot it has. A middle that would be inside the window is replaced the same
  way. A window/monitor change re-anchors (`reanchor=True`).
- When the window leaves **no** position outside (full-screen or maximised),
  the follow is forced to the **top middle** (`_top_middle`): the strip above
  an app's content is the most unused space on screen. It overrides whatever
  spot another placement left behind, and the pointer cannot move it.

### Corner weight

For the two corner positions:

```
overlap% = area(box ∩ every mapped window) / box²
free%    = area of the free-screen gap containing the box / monitor area
score    = overlap% * CORNER_OVERLAP_WEIGHT
         - free%    * CORNER_FREE_WEIGHT
```

The lower score wins, then the position outside the active window, then the
pointer distance. Smart follow scores only the pair members that already sit
outside the active window, so the weight decides between real choices; the
`inside` key only matters for the wanted point of a fully blocked corner.
Window corners hoists the outside preference to the first key
(`outside_first=True`), so the weight only decides within the same side. In
`common.py`:

```python
CORNER_OVERLAP_WEIGHT = 1.0
CORNER_FREE_WEIGHT = 1.0
```

This is why a corner occupied by a neighbouring window picks the free side,
and why a corner with one blocked choice uses the other.

- The pointer steering applies only while it is **inside the active window**.
- While the pointer is on the character, `roaming.py` waits (click safety).
- No autonomous roam: the pointer is the clock. Smart follow never uses the
  motion profile.

## Window corners in detail

Window corners is the active window's four corners, clockwise from TL. Each
corner has two outside choices, the same pair smart follow scores:

| Corner | Pair |
|---|---|
| TL | Left-Top (beside the left edge) / Top-Left (above the top edge) |
| TR | Right-Top / Top-Right |
| BR | Right-Bottom / Bottom-Right |
| BL | Left-Bottom / Bottom-Left |

`common.corner_pair` builds the pair for a corner and clamps both members to
the screen; `corner.choose` picks one. Window corners passes `outside_first`:
a spot **outside the active window** is a **hard rule**, ahead of the weight.
The weight (`overlap% * CORNER_OVERLAP_WEIGHT - free% * CORNER_FREE_WEIGHT`,
lower wins) only decides when both members are on the same side — both outside
(a normal window) or both inside (the edge of a full-height window, where the
pair has no outside option). This keeps the character off the followed
window's content even when a clamped-inside spot would overlap less. The choice
**depends on the snapshot only**, never on the current spot: on a fully tiled
desktop every position is covered and the score ties, so letting the current
spot decide made TL flip to the inside position mid-roam. The chosen spot keeps
the corner's slot, so the order stays TL → TR → BR → BL.

- **Follow** (`follow_policy == "ordered"`): always the first spot, **TL**. A
  window switch therefore lands on TL no matter where the character was.
- **Roam** (`placement.next`): `pick_next_any` steps to the next chosen corner
  in order, wrapping, without the "avoid other windows" clear filter — the
  corner weight already decided the spot. Unlike the perimeter, this happens
  while `follow_active` is on, on the current active window.
- The dispatcher keeps only on-screen spots, so every chosen corner is
  reachable.

## Window perimeter in detail

The eight stops are the active window's frame, clockwise from TL: TL,
top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. They come from
`common.clamped_window_frame`, so each stop is used **outside** the window when
it fits on the screen and **clamped inside** at the screen edge when it does
not. The corners stay the plain frame corners here (no weighted corner pair);
only the outside/clamped rule applies, and a clamped stop that coincides with
another is dropped by the dispatcher's dedupe.

- **Follow** (`follow_policy == "ordered"`): always the first stop, **TL**.
- **Roam** (`placement.next`): `pick_next_any` steps the ring clockwise,
  wrapping, without the "avoid other windows" clear filter — every stop of the
  frame is visited in order. This happens while `follow_active` is on too.
- The stops do not depend on the current spot, so the ring is stable for a
  given snapshot.

## Screen places

Both screen places are anchored to the monitor, not the active window
(`FOLLOWS_WINDOWS = False`), so a window switch never moves them; only a monitor
change re-places them, and the follow lands on **TL**.

- `screen_corners` — the four rim corners, clockwise TL → TR → BR → BL
  (`EDGE` side and bottom insets, `EDGE + 4` under the bar at the top).
- `screen_perimeter` — the eight rim stops, clockwise TL, top-middle, TR,
  right-middle, BR, bottom-middle, BL, left-middle (`EDGE` side and bottom,
  `2 * EDGE` under the bar at the top), with the middle stops centred between the corners.

Both roam with `pick_next_any`, so the ring is walked in order even where a
window covers a stop. Their stops depend on the monitor alone, never on the
current spot, so the ring is stable. **Whitespace** borrows this fallback: when
no free gap fits, it returns `screen_corners`, so it follows TL and roams the
corner ring instead of dropping to the floor.

## Shared geometry: `common.py`

- `window_frame(active, box)` — the eight outside perches, clockwise from TL:
  TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Each
  sits `PERCH` (16 px) outside the frame.
- `clamped_window_frame(...)` — smart follow and window perimeter's frame: each
  of those eight is clamped to the work area (`EDGE`) when its outside
  position does not fit.
- `corner_pair(active, box, ..., zone, row)` — the two outside choices at a
  corner, clamped to the screen.
- `corner_side(current, ...)` / `side_middle(side, ...)` — the diagonal-to-
  centre adjustment (BL/TL → ML, BR/TR → MR).
- `pick_next_any(candidates, current)` — window corners/perimeter roam step:
  the next candidate in order, wrapping, with no window clear filter.
- `window_corners(active, box)` — the four corner perches from the raw frame.
- `screen_corners(...)` / `perimeter_waypoints(...)` — the screen stops.
- `horizontal_zone` / `vertical_zone` — the pointer's cell in the 3×3.
- `stop_zone` / `stop_row` — a perch's column and row, using the character's
  centre against the window's thirds.
- `on_screen`, `clamp`, `distance`, `pick_cursor`, `pick_nearest`,
  `pick_follow`, `pick_next`, `floor_spot`, `empty_corner`.
- `whitespace.free_area_at(...)` — the free-screen rectangle containing a box,
  used only by the corner weight.

`corner.py` sits beside `common.py`:
`choose(pair, box, ..., others, active=None, current=None, cursor=None,
outside_first=False)` is the single corner scorer. Smart follow passes the
pointer and keeps `outside_first` off (outside is only a tie-break); window
corners passes only the snapshot with `outside_first=True`. The window perimeter
pass can opt into the same flag.

All screen geometry is in the monitor's **work area**: `hyprland.work_area`
subtracts Hyprland's `reserved` zones (the bar and any other exclusive layer,
at any side). A monitor without `reserved` keeps the old fixed `BAR` strip.

Constants: `OMI_BOX` = 240 px, `BAR` = 52 px (fallback only), `EDGE` = 8 px, `PERCH` = 16 px,
`HYSTERESIS` = 24 px, `CORNER_OVERLAP_WEIGHT` = 1.0,
`CORNER_FREE_WEIGHT` = 1.0.

## Triggers, not ticks

`roaming.py` owns:

- **follow:window** — active window changed, only when the place declares
  `FOLLOWS_WINDOWS` and `follow_active` is on.
- **follow:monitor** — the focused monitor/geometry changed; every place.
- **follow:cursor** — smart follow's cell/position changed.
- **roam** — the motion profile's dwell elapsed; the place declares `ROAMS`
  and its `next` candidate differs.

A change that happens while a panel is open, asleep or with a bubble up is
**not consumed**; it is followed when the character is eligible again, after
the panel's deferred dwell. A move under `MIN_MOVE` (48 px on both axes) is not
pushed. There is no cursor-window trigger and no pointer-avoidance penalty.

## Adding a place

1. One file here with `candidates` and the three flags.
2. One entry in `PLACEMENTS` in `__init__.py`.
3. One Movement button in `SettingsCard.qml`, and the wizard option in
   `SetupCard.qml` if it is a first-run choice.
4. A line in `test_desktop.py` for the order, the follow, and the roam.
5. The README table and the Movement help.
