# Art contract

The viewport is a 16:9 box. It shows one background image per location with
character sprites and hotspot pins layered on top. No canvas, no pixel scaling.

| Asset | Path | Spec |
| --- | --- | --- |
| Background | web/art/locations/<background>.png, .webp or .jpg | 16:9, 1920x1080 or larger. Ids: square, tavern, council, barn, hideout. The trail standoff reuses barn. |
| Sprite | web/art/npc/<id>.png, .webp or .jpg | PNG/WebP need real transparency. A JPG needs a flat, saturated background (magenta) that is keyed out at load. Ids: pc (the player), buddy (the liaison who follows you), mayor, hilda, vex, brad, gerald, pip, tilly, prancer, nick, dog, patrol, plus variants such as brad-standing and dog-follow. |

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
- Sprites are trimmed to their visible pixels at load, so empty margins in the
  file do not matter and the bottom edge lands exactly on the pin. Keep the
  whole character inside the frame.
- Match each sprite to its scene's camera and light: same 3/4 elevation, same key
  light direction, same painterly rendering. Full body with the feet at the
  bottom edge by default. For characters behind furniture (desk, bar, counter,
  couch) use a waist-up or seated pose whose bottom edge sits at the furniture's
  far edge. No baked ground shadow; the UI adds one. Humanoids at 512 px tall or
  more, very large characters at 1024.
- A pin can name a pose variant with "sprite" (e.g. "brad-standing" loads
  sprites/brad-standing.png); if the file is missing the npc id's file is used.
- A pin can set "flip": true to mirror its sprite image (label and hitbox unchanged).
- A transparent web/art/locations/<background>-fg.png on the same 16:9 canvas is
  drawn above the sprites (foreground mask). Use it for a lectern, counter or
  desk front that should occlude a character standing behind it.

Prompts with the per-scene anchors are in backgrounds.md and sprites.md.
