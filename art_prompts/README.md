# Replacing the placeholder art

The game draws everything procedurally (see `web/art.js`) so it works with no
assets. To swap in generated pixel art:

1. Generate with the prompts below (or your own). Any image generator that does
   pixel art will do; the imagegen skill's CLI fallback works if you have an
   `OPENAI_API_KEY`.
2. Backgrounds: save as `web/art/<background>.png` where <background> is one of
   `square`, `tavern`, `council`, `barn`, `hideout`. Any 16:9 image; the canvas draws it at
   320x180 logical pixels, so generate at 1280x720 or 1536x864 and downscale with
   nearest-neighbour if it looks soft. The Brad standoff reuses `barn`.
3. Sprites: save as `web/art/sprites/<npc>.png` with a transparent background:
   `pc`, `vex`, `brad`, `mayor`, `gerald`, `pip`, `tilly`, `prancer`, `nick`, `dog`, `patrol`.
   Drawn with their feet at the pin position; roughly 40 to 70 px tall reads well.
4. Keep the composition of each background roughly where the pins are (the
   prompts mention the key landmarks and sides). The pins live in
   `content/scenes/*.json` if you want to nudge them.

Style baseline for everything: 16-bit era pixel art, limited palette, cold blue
night with warm window light, a sickly oversaturated holiday green for anything
the Council paid for, slightly wrong. No text in images (labels are HTML).
