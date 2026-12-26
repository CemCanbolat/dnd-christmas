# The Yule Files

A Christmas one-shot for two people and one laptop, with an AI game master. One
auditor, one very cheerful town, real dice, and a Bureau that replies to
everything the same way.

The engine owns every number and every fact. The LLM only performs: it voices
NPCs, narrates outcomes the engine already decided, and steers you back toward
the plot. Swap the model whenever you like.

## Quick start

Needs [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer.

    uv run python server.py     # first run creates .venv and installs everything
    # or: uv sync && uv run uvicorn server:app --port 8000

Open http://127.0.0.1:8000. Pick a name, press **New audit**. Set the key and
model in **Settings**, or copy `.env.example` to `.env` first.

Without an API key the game still runs on its authored text (offline mode),
which is a free way to test the engine and the map before game night.

## The GM

Any OpenAI-compatible endpoint works: OpenAI, OpenRouter, Groq, DeepSeek, an
RP-friendly host, or a local Ollama / LM Studio server. Configure it in
**Settings** (stored in `saves/settings.json`) or in `.env`. The key never reaches the browser.

The narrator is written as the straight man: deadpan, at most one joke per
reply, with plain sensory sentences around it, so the townsfolk get to be the
clowns. If your model comes out too zany, drop the narrator temperature a notch
before editing the prompt in `engine/prompts.py`.

| Setting | Default | What it does |
| --- | --- | --- |
| Narrator temp | 0.85 | The GM's voice. Higher is looser. |
| Max tokens | 120 | Caps the GM at roughly 3 to 4 sentences. |
| Presence / frequency penalty | 0.6 / 0.3 | Discourages recycled phrasing. |
| History window | 3 | How many of its own previous replies the GM sees, to avoid repeating sentence shapes and jokes. |
| Arbiter temp | 0.2 | A separate cold call that maps your free text to a skill. Never narrates. |
| Arbiter JSON mode | on | Untick if your host rejects `response_format`. |

## How a turn works

1. You click an authored action, a dialogue topic, or type anything into the box.
2. Free text goes through the arbiter, which picks a skill and a target.
3. The engine rolls d20 + modifier against a DC it assigned, with advantage if
   you set it up, and applies the outcome. Tiers: Nat 20, success, partial
   success (miss by 1 to 3: yes, but something petty happens or Suspicion rises),
   failure (miss by 4+), Nat 1.
4. The narrator gets the whole state as JSON plus the result and writes 3 to 4
   sentences in second person. It is told exactly what happened and may not
   change it.
5. Suspicion is the fail-forward timer. At 3 the Cheer Patrol tails you and DCs
   go up by 1. At 6 NPCs clam up and DCs go up by 2. At 10 you get a hearing.

Dialogue topics are authored, so the jokes in them are reliable. Free text is
where the model improvises.

## Acts

The story runs in three acts (a label in the top bar and a card in the log when
one ends). They change nothing mechanically. They give the GM a tone dial, Act I
light and absurd, Act II darker, Act III sincere, and they mark two sensible
points to refill drinks.

## Files

    server.py              FastAPI app: static files, game state, the SSE turn stream
    .env.example           template for the GM endpoint (copy to .env)
    pyproject.toml, uv.lock  dependencies, managed by uv
    engine/
      rules.py             dice tiers, effects, combat, suspicion, the turn loop
      prompts.py           narrator and arbiter system prompts, the JSON payload
      llm.py               OpenAI-compatible client (streaming narrator, JSON arbiter)
      view.py              what the browser is allowed to see
      state.py             save / load, inventory and flag helpers
      content.py           loads content/
      dice.py              the only place randomness lives
      settings.py          .env + settings modal
    web/
      index.html, style.css, app.js
      viewport.js          isometric backgrounds, sprite overlays, hotspot pins
    content/
      index.json, pc.json, items.json, common_actions.json, fallbacks.json
      npcs.json            cast, voices, dialogue topics          <-- in-play reveals
      scenes/*.json        locations, actions, outcomes           <-- in-play reveals
      story/               beats, the truth, Tilly's lines, endings, the Bureau's reply
                           <-- SPOILERS. Do not open if you are playing.
    art_prompts/           prompts for replacing the placeholder art with generated pixel art
    saves/                 autosave.json (one slot) and settings.json

## Art

Each location is a high-resolution isometric image shown crisp at the window
size, never pixelated and never cropped. Drop a PNG, WebP or JPEG at
`web/art/<background>.<ext>` (`square`, `tavern`, `council`, `barn`, `hideout`; the
trail standoff reuses `barn`), generated at 16:9, 1920x1080 or larger. Character
sprites go in `web/art/sprites/<id>.png` (`pc` plus the NPC ids): transparent, full
body, feet at the bottom edge. Each sprite is anchored by its feet at its pin
and sized as a percentage of the viewport height, from `SPRITE_HEIGHT` in
`web/viewport.js` or an optional `h` on the pin.

Until an image exists, the viewport shows a placeholder card with the file name
it expects, and characters show as tokens with their initials, so the game is
fully playable with no assets.

Pin positions in `content/scenes/*.json` are percentages of the viewport (`x`, `y`),
including `pc_xy`, `patrol_xy`, `dog_xy` and Tilly's spots. A background
generated at the same 16:9 aspect lines up with them exactly. Prompts with the
pin anchors per scene are in `art_prompts/`.

## Saves

One autosave slot, written after every turn. **New audit** overwrites it. Delete
`saves/autosave.json` to start clean from the title screen.

## Development

No test suite. The quickest check after a change is `uv run python server.py`
and two turns in offline mode (no key), which exercises content loading, the
rules, the view and the stream without spending tokens.
