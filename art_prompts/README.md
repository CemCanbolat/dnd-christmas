# Art contract

The viewport is a 16:9 box. It shows one background image per location with
character sprites and hotspot pins layered on top. No canvas, no pixel scaling.

| Asset | Path | Spec |
| --- | --- | --- |
| Background | web/art/<background>.png, .webp or .jpg | 16:9, 1920x1080 or larger. Ids: square, tavern, council, barn, hideout. The trail standoff reuses barn. |
| Sprite | web/art/sprites/<id>.png or .webp (needs transparency) | Transparent, full body, feet at the bottom edge. Ids: pc, mayor, hilda, vex, brad, gerald, pip, tilly, prancer, nick, dog, patrol. |

- Backgrounds are shown with normal smoothing at the window size and are never
  cropped. The viewport aspect comes from content/index.json ("viewport").
- Sprites are anchored by their feet at the pin position and sized as a
  percentage of the viewport height: SPRITE_HEIGHT in web/viewport.js, or an
  optional "h" on a pin in the scene JSON for a one-off.
- Pin x/y in content/scenes/*.json are percentages of the viewport (x from the
  left, y from the top). pc_xy, patrol_xy, dog_xy and Tilly's spots use the same
  units. A background generated at 16:9 with the landmarks where the anchors say
  will line up exactly.
- Until a file exists the viewport shows a placeholder card with the expected
  path, and characters show as tokens with their initials.

Prompts with the per-scene anchors are in backgrounds.md and sprites.md.
