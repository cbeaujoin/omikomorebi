# Preview GIF

`build-gif.js` renders the root `preview.gif`, the one animated card used for
GitHub's social preview and the Omarchy marketplace screenshot.

```sh
mise run preview:gif          # or: node tools/preview/build-gif.js
```

It needs Node plus `rsvg-convert` and `ffmpeg`. SVG and PNG frames go to
`$XDG_CACHE_HOME/omikomorebi/preview-gif` (outside the plugin root); the script
deletes them after encoding unless `--keep-frames` is passed.

## Storyboard

- **0–3.5 s** — greetings visible.
- **3.5–3.85 s** — greetings fade out with the plugin's 350 ms `InOutQuad`
  bubble fade.
- **3.85–5.85 s** — Omi peeks and Ghostmi spins, started and stopped together.
- **5.85–7.85 s** — both listen together, with a small two-cycle bob (neither
  kit animates `listening` on its own).
- **7.85–8.85 s** — back to idle, then the eyes follow the other character.
- **8.85–10.05 s** — bouncy move inward (wind-up, `OutBack` travel, landing
  squash). The bubbles travel with their character.
- **10.20–17.70 s** — four turns, 1.8 s apart. Omi speaks first each time and
  Ghostmi follows; each bubble fades in and out with the plugin's 350 ms
  `InOutQuad` fade while its speaker plays the matching animation:

  | Time | Speaker | Line | Animation |
  | --- | --- | --- | --- |
  | 10.20 s | Omi | “Hey, this is my workspace !” | `angry` |
  | 12.00 s | Ghostmi | “I'm haunting it.” | `thinking` |
  | 13.80 s | Omi | “I was here first.” | `mind-blown` |
  | 15.60 s | Ghostmi | “Technically, I'm not even here.” | `laughing` |

- **16.60–17.90 s** — Omi joins the laugh 1 s after Ghostmi's last line starts,
  with its eyes back at centre instead of watching Ghostmi. The laugh stops as
  the bouncy walk home begins.
- **~17.90–19.10 s** — bouncy move back. Both stop looking at each other as the
  move starts and keep their eyes centred through the landing.
- **Last frame** — identical to the first, so the loop is seamless.

The bubbles keep their old positions; the avatars sit 30 px higher so the gap
under a bubble (including its tail) is about half what it was.

Omi greets the workspace claim with `angry` — the territorial scowl fits the
line. The face swaps instantly as the inward bounce lands, rather than
cross-fading idle eyes into angry eyes, and it holds while Ghostmi answers;
Omi's next turn takes over from it. The reactions use the official player and
the shared `Paint.js` / `Gaze.js` maps; the movement uses the `bouncy`
profile's landing squash from `Overlay.qml`. The hold is shortened for the card
so the turns stay sequential instead of overlapping like real speech.
