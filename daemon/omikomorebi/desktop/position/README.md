# Position: where Omi sits

Six position modes, one file each, and one dispatcher. The modes decide
*where*; `../motion.py` decides *whether* and *when*; `../hyprland.py`
supplies the world (the `hyprctl` snapshot) and the shared constants.

```
motion.decide()  ──>  position.spot(snap, box, mode, current)   # follow
                 ──>  position.tick(snap, box, mode, current)   # idle move
loops.world_loop ──>  "move x y" over the socket
```

## The dispatcher

```python
spot(snap, box=OMI_BOX, mode="smart_follow", current=None)
    -> tuple[int, int] | None          # Omi's box, global top-left
tick(snap, box=OMI_BOX, mode="smart_follow", current=None)
    -> tuple[int, int] | None
```

`spot` is the follow decision (the active window changed, the window under
the cursor changed, or the cursor is over Omi). `tick` is the mode's own
autonomous move, run after the `motion_profile` dwell. Both go through the
same steps:

1. **Monitor.** The focused monitor, else the first. No monitor (or a
   degenerate one) means no world: `None`, Omi stays exactly where he is.
2. **`others`.** Every *mapped, not-hidden* window — including the active
   one. Every candidate has to avoid all of them.
3. **Mode.** `MODES[mode]`; an unknown mode string falls back to
   `smart_follow`.
4. **Clamp.** Whatever was found goes through `common.clamp`, so the box is
   always on the monitor, below the 52 px shell bar, 8 px off the edges.

`free_placement` returns `None` from both hooks: Omi only moves when the
user moves him.

### The mode contract

A mode is a module exposing two functions with the same signature:

```python
spot(active, box, mx, my, mw, mh, others, cursor, current)
    -> tuple[int, int] | None
tick(active, box, mx, my, mw, mh, others, cursor, current)
    -> tuple[int, int] | None
```

- `active` — the active window's dict (may be `{}`); `at`/`size` in pixels.
- `mx, my, mw, mh` — the monitor rectangle.
- `others` — all mapped, not-hidden windows (the active one is in there).
- `cursor` — the pointer position, or `None`.
- `current` — Omi's current top-left, or `None` on his first placement.
- Return the box's top-left, or `None` to leave Omi where he is.

Do not clamp (the dispatcher does). Avoid the cursor — at least as a
penalty, since the corner modes tolerate overlap. Use `current` for
stability: while a place still fits, Omi should stay put, not re-shuffle.

There is no shared idle kind: each mode's `tick` is its own move. A mode whose
tick needs no motion (smart follow, window corners, whitespace) simply returns
its `spot`; the motion layer drops moves under `MIN_MOVE` on both axes.

## Shared geometry: `common.py`

The mode modules pick *which* candidates to try; `common` scores them.

- `overlap_area(omi, box, others)` / `overlaps(...)` — how much of Omi's box
  lies inside the other windows.
- `screen_corners(mx, my, mw, mh, box)` — the four screen corners,
  clockwise from the top-left, 8 px off the edges and 56 px below the top
  (clear of the bar).
- `window_corners(active, box)` — the six perches just outside the active
  window's corners, clockwise from above-right: above TR, beside TR, beside
  BR, beside BL, beside TL, above TL. `MARGIN` (24 px) or 16 px off the
  window.
- `perimeter_waypoints(mx, my, mw, mh, box)` — the eight rim stops,
  clockwise from the top-left: TL, top-middle, TR, right-middle, BR,
  bottom-middle, BL, left-middle.
- `clamp(spot, ...)` — keeps the box on the monitor: x in
  `[mx+8, mx+mw−box−8]`, y in `[my+52, my+mh−box−8]`.
- `on_screen(spot, ...)` / `free(spot, ...)` — the box fits below the bar and
  inside the edges; the spot is clear of every window and of the pointer.
- `best_spot(candidates, ...)` — the candidate with the least overlap, then
  the nearest to `current`. A candidate covering the cursor adds `2·box²` to
  its area; off-screen candidates are skipped.
- `nearest(candidates, current)` / `next_free(candidates, current, ...)` —
  the index of the closest candidate, and the first candidate clockwise from
  it that is on-screen and clear (the rim modes' walk).
- `floor_spot(...)` — the least-occupied spot along the screen's bottom
  edge, scanned left-to-right in 160 px steps. The centre third is penalised
  (`box²`) to keep it free, the cursor adds `2·box²`, ties go to the nearest
  to `current`.
- `empty_corner(snap, box, current)` — the sleep tuck: the emptiest corner
  (or the floor), farthest from where Omi is. `None` when nothing clears the
  screen, so the caller leaves him put.
- `inside(omi, box, point)` (from `hyprland`) — is the cursor inside the box?

Constants: `OMI_BOX` = 240 px (the overlay's default size), `BUBBLE_ROOM` =
96 px (room a speech bubble needs above Omi), `MARGIN` = 24 px, `BAR` = 52 px,
`EDGE` = 8 px.

## The modes

### `smart_follow` — perch on the active window

Tries, in order: **above the top-right corner** (only when there is
`BUBBLE_ROOM` above it for the bubble), **beside the bottom-right**,
**beside the bottom-left**. The first candidate that is fully on the screen,
overlaps no window, and is not under the cursor wins; otherwise the floor
(`floor_spot` with `current=None`, so the floor scan ignores where he was).
A fullscreen or geometry-less active window goes straight to the floor. The
tick re-runs the follow: the active window has not changed on its own, so a
settled Omi stays put.

### `window_corners` — glue to the window's corners

`best_spot` over the six `window_corners` perches, in clockwise order.
Unlike `smart_follow`, overlap is *tolerated but minimised*; among equally
overlapped corners the nearest to `current` wins. The tick re-picks the same
candidates.

### `screen_corners` — live in the screen's corners

`spot` is `best_spot` over the four screen corners plus the floor fallback
spot (the spec's "corners alongside floor spots"). `tick` is the next free
corner clockwise (`next_free`), falling back to `best_spot` over the same
candidates when every corner is blocked.

### `screen_perimeter` — patrol the rim

`spot` is `best_spot` over the eight perimeter stops. `tick` is the next free
stop clockwise, so an idle Omi walks the whole rim.

### `whitespace` — park in the empty space

Every empty rectangle that can hold the box is a candidate; inside the
winner Omi sits at `current` clamped into it, so he stays put while his gap
still fits. The tick re-runs the same choice.

- **Obstacles** — the mapped windows, clipped to the monitor, plus the shell
  bar: a full-width rectangle of `BAR` = 52 px across the top (the same
  height `clamp` keeps the box below).
- **Enumeration** — band enumeration. `tops` = the windows' and the bar's
  bottom edges; `floors` = the windows' top edges ∪ {screen bottom}. A
  maximal empty rectangle rests on one `top` and stops at one `floor`, so
  the bands between those lines hold them all. Within a band, the windows
  that straddle it block their x-span across the whole band; the free x-
  spans that are at least `box` wide, with band height ≥ `box`, are the
  candidates.
- **Scoring** — each rectangle yields its anchor (`current` clamped into it,
  or the active window's centre on first placement, else the monitor's
  centre) and a score of `(blocked, distance, −area)`: a rectangle whose
  anchor covers the cursor loses to any clean one, the nearest rectangle
  wins, and the biggest gap breaks ties.
- **No fit** — when no rectangle holds the box, the shared floor takes
  over, passing `current` so the floor scan stays near where he is.

### `free_placement` — never move

Both hooks return `None`. Omi moves only when the user drags him (the sleep
tuck still runs).

## The sleep tuck

Not a mode: `common.empty_corner()` runs once when Omi falls asleep, whatever
mode is selected (free placement included). The sleeping face should leave
the window it is ignoring, so every mapped window is avoided, including the
active one. The floor is the spot of last resort; when nothing clears the
screen, Omi stays where he is.

## How motion drives the position

`Motion.decide()` runs on the world tick (every 2 s):

- It refreshes the follow tracking (active window, window under the cursor)
  every tick, so a change is only followed once.
- A move happens only while Omi is `idle` with no bubble up, and only when
  **follow** or **dwell** is due:
  - *follow*: the active window changed, the window under the cursor
    changed, or the cursor is over Omi's box. Follows call `spot`.
  - *dwell*: at least the `motion_profile` dwell since the last move
    (off = never, calm 60 s, normal 20 s, energetic 8 s). Idle moves call
    the mode's own `tick`.
- A move under `MIN_MOVE` = 48 px on both axes is not worth a push.

So a mode's `current` is Omi's last pushed position: stable while the
situation is unchanged, re-decided on every follow or due idle move.

## Adding a mode

1. One file, `position/<name>.py`, with `spot(...)` and `tick(...)` following
   the contract above.
2. One entry in `MODES` in `position/__init__.py`.
3. A button in the Position row of `qml/plugins/cards/SettingsCard.qml` and
   in the wizard's Placement row of `qml/plugins/cards/SetupCard.qml`, plus
   a line in `positionHelp`.
4. One value in the `position_mode` comment in
   `daemon/omikomorebi/config.py`.
5. Tests in `daemon/tests/test_world.py` — the conventions: a 1920×1080
   monitor at (0,0), `BOX` = 240, and the `snap()`/`win()` helpers.
