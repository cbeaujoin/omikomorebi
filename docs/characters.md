# Characters

Characters are data: an `omi-kit` v1 `kit.json` for the frames and an
`app.json` for the app tables (state faces, idle moods, anchors, motion
capability). The player is shared, so a new character is a pack, not code.

<table>
  <tr>
    <td align="center" valign="top">
      <img src="assets/omi-idle.png" alt="Omi at idle with the greeting bubble" width="300"><br>
      <sub>Omi — official Omarchy mascot, idle</sub>
    </td>
    <td align="center" valign="top">
      <img src="assets/ghostmi-idle.png" alt="Ghostmi at idle with the greeting bubble" width="300"><br>
      <sub>Ghostmi — original MIT character, idle</sub>
    </td>
  </tr>
</table>

Both open with a greeting bubble and use the default idle motion. The stills
are rendered from the same kit data and paint mapping the shell uses.

- **Ghostmi** — the original MIT character. An original terminal ghost drawn
  as a hollow outline: a 10-unit wall traces a rounded cowl, a wide body and a
  three-lobed wavy hem, a dimmer `aura` contour rings it one cell further out,
  and the `>_` prompt face is ink drawn inside the hollow. A diamond mouth
  under the face appears on hover, stays while speaking or loving, and blinks. It breathes the way the mascot does — a slow,
  centred squash-and-stretch of the whole sheet; it spins around its vertical
  axis now and then, and a click on the hem spins it once by hand. The silhouette and
  the prompt face are inspired by the Ghostty mascot; the rectangle geometry
  and the spin are original (see [THIRD_PARTY.md](../THIRD_PARTY.md)). Ghostmi is
  this plugin's own work under the MIT license.
- **Omi** — the default, and the official Omarchy mascot by Taha Hossein Nejad.
  The pack is the unmodified official `omi-kit` v1 data and player, vendored
  with attribution. The Omi design keeps its own license; the MIT license does
  not cover it.

The character is a setting (`avatar`), selectable in **Settings → Look →
Character** and in the first-run wizard. Ghostmi may use every motion style;
Omi is position-only, because the official design rules forbid stretching it.
The motion buttons that do not apply to Omi are disabled while Omi is selected;
the stored style is kept for the next character.

