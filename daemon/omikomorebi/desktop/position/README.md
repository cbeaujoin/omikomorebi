# Position: where Omi sits

One entry point, `spot()`, and one file per mode. The position modes decide
*where*; `../motion.py` decides *whether* and *when*; `../stage.py` supplies
the world (the `hyprctl` snapshot) and the shared constants.

```
motion.decide()  ──>  position.spot(snap, box, mode, current, sticky)
loops.world_loop ──>  "move x y" over the socket
```

## The dispatcher: `spot()`

```python
spot(snap, box=OMI_BOX, mode="auto", current=None, sticky=True)
    -> tuple[int, int] | None          # Omi's box, global top-left
```

Every call goes through the same steps, in this order:

1. **Monitor.** The focused monitor, else the first. No monitor (or a
   degenerate one) means no world: `None`, Omi stays exactly where he is.
2. **`still`.** The dispatcher intercepts the mode string itself and returns
   `None`. Omi never moves on his own; only the user drags him.
3. **`others`.** Every *mapped, not-hidden* window — including the active
   one. Every candidate has to avoid all of them.
4. **Wander kind.** `sticky=False` skips the strategies and takes the idle
   wander kind directly (see below).
5. **Strategy.** `MODES[mode].sticky(active, box, mx, my, mw, mh, others,
   cursor, current)`; an unknown mode string falls back to `auto`.
6. **Wander fallback.** If the strategy returns `None` (nothing fits), the
   wander kind takes over.
7. **Clamp.** Whatever was found goes through `common.clamp`, so the box is
   always on the monitor, below the 52 px shell bar, 8 px off the edges.

### The `sticky` contract

A mode is a module exposing:

```python
sticky(active, box, mx, my, mw, mh, others, cursor, current)
    -> tuple[int, int] | None
```

- `active` — the active window's dict (may be `{}`); `at`/`size` in pixels.
- `mx, my, mw, mh` — the monitor rectangle.
- `others` — all mapped, not-hidden windows (the active one is in there).
- `cursor` — the pointer position, or `None`.
- `current` — Omi's current top-left, or `None` on his first placement.
- Return the box's top-left, or `None` to hand over to wander.

Do not clamp (the dispatcher does). Avoid the cursor — at least as a
penalty, since `corners` tolerates overlap. Use `current` for stability:
while a place still fits, Omi should stay put, not re-shuffle.

## Shared geometry: `common.py`

The mode modules pick *which* candidates to try; `common` scores them.

- `overlap_area(omi, box, others)` / `overlaps(...)` — how much of Omi's box
  lies inside the other windows.
- `screen_corners(mx, my, mw, mh, box)` — the four screen angles, 8 px off
  the edges and 56 px below the top (clear of the bar).
- `window_corners(active, box)` — the six perches just outside the active
  window's corners (above or beside each corner), `MARGIN` (24 px) or 16 px
  off the window.
- `clamp(spot, ...)` — keeps the box on the monitor: x in
  `[mx+8, mx+mw−box−8]`, y in `[my+52, my+mh−box−8]`.
- `best_spot(candidates, ...)` — the candidate with the least overlap, then
  the nearest to `current`. A candidate covering the cursor adds `2·box²` to
  its area; off-monitor candidates are skipped.
- `floor_spot(...)` — the least-occupied spot along the screen's bottom
  edge, scanned left-to-right in 160 px steps. The centre third is penalised
  (`box²`) to keep it free, the cursor adds `2·box²`, ties go to the nearest
  to `current`.
- `inside(omi, box, point)` (from `stage`) — is the cursor inside the box?

Constants: `OMI_BOX` = 240 px (the overlay's default size), `BUBBLE_ROOM` =
96 px (room a speech bubble needs above Omi), `MARGIN` = 24 px.

## The modes

### `auto` — perch on the active window (`auto.py`)

Tries, in order: **above the top-right corner** (only when there is
`BUBBLE_ROOM` above it for the bubble), **beside the bottom-right**,
**beside the bottom-left**. The first candidate that is fully on the
monitor, overlaps no window, and is not under the cursor wins; otherwise the
floor (`floor_spot` with `current=None`, so the floor scan ignores where he
was). A fullscreen or geometry-less active window goes straight to the
floor.

### `corners` — glue to the window's corners (`corners.py`)

`best_spot` over the six `window_corners` perches. Unlike `auto`, overlap is
*tolerated but minimised*; among equally overlapped corners the nearest to
`current` wins. He stays close to the window even when the desktop is
crowded.

### `gaps` — park in the empty space (`gaps.py`)

Every empty rectangle that can hold the box is a candidate; inside the
winner Omi sits at `current` clamped into it, so he stays put while his gap
still fits.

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
  over; unlike `auto` it passes `current`, so the floor scan stays near
  where he is.

### `still` — never move (`still.py`)

Intercepted by the dispatcher (step 2); the module exists so `MODES` stays
complete. Omi moves only when the user drags him.

## The wander kind (`wander.py`)

Not a user mode — the idle kind, shared by all modes. The four screen
corners plus the floor, scored by `(overlap, −distance)`: among the free
spots it takes the **farthest** from where Omi is, because wandering should
be *seen*. It is used when `sticky=False` and whenever a strategy returns
`None`.

## How motion drives the position

`motion.decide()` runs on the world tick (every 2 s):

- It refreshes the follow tracking (active window, window under the cursor)
  every tick, so a change is only followed once.
- A move happens only while Omi is `idle` with no bubble up, and only when
  **follow** or **dwell** is due:
  - *follow*: the active window changed, the window under the cursor
    changed, or the cursor is over Omi's box. Follows call the strategy
    sticky (falling back to wander if it returns `None`).
  - *dwell*: at least `world_dwell` seconds (default 20) since the last
    move. Idle moves alternate sticky/wander via `daemon._sticky_next`, so
    half the idle relocations follow the active window and half may wander.
- A move under `MIN_MOVE` = 48 px is not worth a push.

So a mode's `current` is Omi's last pushed position: stable while the
situation is unchanged, re-decided on every follow or due idle move.

## Adding a mode

1. One file, `position/<name>.py`, with `sticky(...)` following the
   contract above (return `None` to hand over to wander).
2. One entry in `MODES` in `position/__init__.py`.
3. A button in the Position row of `qml/plugins/cards/SettingsCard.qml` and
   in the wizard's Placement row of `qml/plugins/cards/SetupCard.qml`, plus
   a line in `positionHelp`.
4. One word in the `position` comment in `daemon/omikomorebi/config.py`.
5. Tests in `daemon/tests/test_world.py` — the conventions: a 1920×1080
   monitor at (0,0), `BOX` = 240, and the `snap()`/`win()` helpers.
