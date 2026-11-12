# Placement: where the character can sit

Seven places, one module each, and one dispatcher. A place says **where the
spots are, in order**; `../roaming.py` says **whether and when** to take one.
`../hyprland.py` supplies the world (the `hyprctl` snapshot).

```
roaming.decide()  ──>  placement.follow(snap, box, mode, current, cursor)  # reactive
                  ──>  placement.next(snap, box, mode, current)          # roam
loops.world_loop  ──>  "move x y" over the socket
```

## The dispatcher

```python
candidates(snap, box, mode, current=None) -> list[Spot]
follow(snap, box, mode, current, cursor=None) -> Spot | None
next(snap, box, mode, current) -> Spot | None
```

`candidates` resolves the focused monitor, clips the mapped windows, calls the
place's `candidates`, and keeps only on-screen spots. `follow` picks the clear
spot nearest the current one (or the cursor, for smart follow); `next` takes
the next clear spot in the declared order, wrapping. If no candidate is clear,
both fall back to the floor (except Manual, which has no spots).

There is no `tick()` in a place. The roaming policy owns every move decision.

## The place contract

```python
# a module in this folder
FOLLOWS_WINDOWS = True   # active-window changes are a reactive trigger
FOLLOWS_CURSOR = False   # the pointer chooses the stop (smart follow only)
ROAMS = True             # the motion profile may step to the next candidate

def candidates(active, box, mx, my, mw, mh, others, current=None) -> list[Spot]:
    ...
```

- `active` — the active window's dict (may be `{}`); `at`/`size` in pixels.
- `mx, my, mw, mh` — the monitor rectangle.
- `others` — all mapped, not-hidden windows (the active one is in there).
- `current` — the character's current top-left, or `None` on first placement.
- Return the spots in the order this place means: preference, clockwise, or
  distance. Do not clamp; the dispatcher does.

The dispatcher allows overlap with the **active** window (the character can
work over it) but treats every other mapped window as a hard obstacle when a
clear spot exists. If no candidate is clear, the floor is the fallback.

## The places and their orders

| Place | `FOLLOWS_WINDOWS` | `FOLLOWS_CURSOR` | `ROAMS` | Order |
|---|---|---|---|---|
| Smart follow | yes | **yes** (inside the active window) | no | window frame, cursor-nearest inside it |
| Window corners | yes | no | yes (not while follow is on) | TL → TR → BR → BL |
| Window perimeter | yes | no | yes (not while follow is on) | TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle |
| Screen corners | no | no | yes | TL → TR → BR → BL |
| Screen perimeter | no | no | yes | TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle |
| Whitespace | yes | no | yes | gaps by distance, then size |
| Manual | no | no | no | — |

- **Smart follow** uses the window's outer frame, clamped to the screen where
  the window meets an edge. The edge test uses the **actual gap** to the usable
  screen edge (threshold: the fixed `EDGE`), not anything derived from the
  window size. It may sit over a neighbouring window: the frame is the anchor,
  so `pick_cursor`/`pick_nearest` do not apply the other-window filter. It
  follows window switches; when the pointer is **inside the active window** it
  splits the window into a **3×3 grid** (three vertical columns, three
  horizontal rows). The pointer's cell picks the stop. The centre cell has no
  frame stop and is a **dead zone**: the character stays until the pointer
  enters another cell; a window/monitor change still re-anchors to the nearest
  side middle. The character's
  centre is compared with the thirds, so a clamped edge stop keeps its
  intended side. Candidate priority:
  1. a **free frame stop** outside every window;
  2. a **free gap** between windows (whitespace-style parking);
  3. the clamped stop **inside** the active frame;
  4. a stop **over a neighbouring** window.
  This lets a left-edge window use free space above/below when it exists, a
  free gap when the frame is all blocked, and its own inside frame only when
  nothing free is left. Outside the window the pointer does not steer. While
  the pointer is on the character, `roaming.py` waits (click safety). No
  autonomous roam: the pointer is the clock.
- **Window perimeter** walks the active window's frame; **window corners** is
  its four-corner subset. Both stay on the followed stop while
  `follow_active` is on; turn it off to roam. Smart follow never roams.
- **Screen corners/perimeter** are screen-anchored: a window switch can never
  move them. A monitor change still re-places every place.
- **Whitespace** returns one anchor per empty rectangle, ordered by distance to
  the current spot (or the active window's centre on first placement), then by
  size. No gap that fits means the floor.
- **Manual** returns no candidates; the sleep tuck and the user's drags are the
  only moves.

## Shared geometry: `common.py`

- `window_frame(active, box)` — the eight perches around the active window,
  clockwise from TL: TL, top-middle, TR, right-middle, BR, bottom-middle, BL,
  left-middle. Each sits `PERCH` (16 px) outside the frame.
- `window_corners(active, box)` — the four corner perches from that frame.
- `screen_corners(mx, my, mw, mh, box)` — the four screen corners, clockwise.
- `perimeter_waypoints(...)` — the eight screen stops, clockwise.
- `on_screen(spot, ...)` — below the shell bar and inside the edges.
- `usable(spot, ...)` — on screen **and** clear of every non-active window.
- `pick_follow(...)` — `nearest` or `cursor` (with `HYSTERESIS`), never a
  pointer-avoidance rule.
- `pick_next(...)` — the next clear candidate clockwise/declared order.
- `floor_spot(...)` — the least-occupied bottom-edge spot; the active window
  may be crossed, other windows are avoided.
- `empty_corner(snap, box, current)` — the sleep tuck: the emptiest corner (or
  floor), farthest from where the character is; all windows avoided.

Constants: `OMI_BOX` = 240 px, `BAR` = 52 px, `EDGE` = 8 px, `PERCH` = 16 px,
`HYSTERESIS` = 24 px.

## Triggers, not ticks

`roaming.py` owns:

- **follow:window** — active window changed, only when the place declares
  `FOLLOWS_WINDOWS` and `follow_active` is on.
- **follow:monitor** — the focused monitor/geometry changed; every place.
- **follow:cursor** — smart follow's target stop changed.
- **roam** — the motion profile's dwell elapsed; the place declares `ROAMS`
  and its `next` candidate differs.

A change that happens while a panel is open, asleep or with a bubble up is
**not consumed**; it is followed when the character is eligible again, after
the panel's deferred dwell. A move under `MIN_MOVE` (48 px on both axes) is not
pushed. No cursor-window trigger and no pointer-avoidance penalties exist.

## Adding a place

1. One file here with `candidates` and the three flags.
2. One entry in `PLACEMENTS` in `__init__.py`.
3. One Movement button in `SettingsCard.qml`, and the wizard option in
   `SetupCard.qml` if it is a first-run choice.
4. A line in `test_world.py` for the order, the follow, and the roam.
5. The README table and the Movement help.
