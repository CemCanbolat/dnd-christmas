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

`python server.py` runs uvicorn with auto-reload: saving a Python file or anything
under `content/` restarts the server and picks up the change (scene pins
included). Static files and images are revalidated by the browser on every
load. If you run uvicorn yourself without `--reload`, restart after editing content.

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
| Narrator max tokens | 170 | Caps the GM at roughly 2 to 4 sentences. |
| Actor max tokens | 250 | Room for 1 to 3 NPC lines of up to 3 or 4 sentences each. |
| Presence / frequency penalty | 0.6 / 0.3 | Discourages recycled phrasing. |
| History window | 3 | How many of its own previous replies the GM sees, to avoid repeating sentence shapes and jokes. |
| Arbiter temp | 0.2 | A separate cold call that maps your free text to a skill. Never narrates. |
| Arbiter JSON mode | on | Untick if your host rejects `response_format`. |

Three roles, one model by default. The narrator writes the prose. The arbiter
classifies free text, cold and JSON-only, and can name its own (small) model.
The optional **NPC actor** is a second model that writes only the NPCs' spoken
lines each turn, one to three short lines, before the narrator writes around
them and is told not to repeat or extend them. That lets you put a strong
instruction-follower on the narrator and an RP-oriented model on the characters,
and it keeps the straight-man/clown split in the architecture. Set `ACTOR_MODEL` in
`.env` or in **Settings**; leave it blank and the narrator voices the NPCs itself.
The actor can run on the narrator's endpoint or its own (`ACTOR_BASE_URL`, `ACTOR_API_KEY`).

## How a turn works

1. You type what you do into the box. There are no action buttons; the scene
   itself only takes clicks on its exits.
2. Free text goes through the arbiter, which picks a skill and a target, judges
   the approach (easy 8, medium 12, hard 16), and, when the text clearly attempts
   one of them, routes it to a scripted scene action (its skill, its DC, its
   authored outcomes and effects), a prop (its authored description) or a
   conversation topic with a present NPC (its lines, its roll, its effects). The
   arbiter only sees the actions and topics available right now, so a locked
   ending or an already-heard topic cannot be routed to. It never decides
   whether you roll.
3. Dice roll only when you name the skill in the selector next to the box:
   "Stealth" and "I slip past the Patrol desk" rolls Stealth. A picked skill
   also lets a routed action or topic run as authored when it is that kind of
   check, and otherwise stands as a plain check of that skill. With "No roll"
   you just do it: the scene answers and nothing is rolled. If what you typed
   is an authored check (lifting the key, a topic that rolls) and no skill was
   picked, nothing happens: one line names the skill, your text stays in the
   box, and you pick it and go again. In a fight every move is a roll, so a
   skill is always needed there. The engine owns the die: d20 + modifier
   against the DC, with advantage if you set it up. Tiers: Nat 20, success,
   partial success (miss by 1 to 3: yes, but something petty happens or
   Suspicion rises), failure (miss by 4+), Nat 1.
4. If an NPC actor model is configured, it first writes 1 to 3 NPC lines for the
   turn (JSON, no narration), each in the character's own dry, deadpan voice.
   When the dice decided something, the narrator then gets the whole state as
   JSON plus the result and those lines, and writes 2 to 4 sentences in second
   person around them (2 to 3 when the action was conversation), in the voice of
   a cozy Christmas-movie narrator delivering bleak, profane, cynical content
   deadpan, with an occasional dark beat.
   It is told exactly what happened and may not change it. On a turn with no
   roll, the narrator stays silent and the NPC's line is the whole reply; with
   no actor model, the narrator answers instead. Routed topics are
   performed by the actor when one is configured: the authored lines are the
   facts it must keep, and the fallback when it is offline or a pre-baked voice
   line exists for that topic.
5. Suspicion is the fail-forward timer. At 3 the Cheer Patrol tails you and DCs
   go up by 1. At 6 NPCs clam up and DCs go up by 2. At 10 you get a hearing.

Dialogue topics are authored, so the jokes in them are reliable. Free text is
where the model improvises.

Buddy, the Inclusion Committee liaison, follows you into every scene and is the
game's hint system: his **Ask for a hint** topic reads the current flags and
suspicion and points at the next step, his commentary reacts to your record,
suspicion and points at the next step, and his commentary reacts to your record.
He only speaks when you address him. He is the one character allowed to break
the fourth wall; the prompts tell the narrator and the NPC actor so.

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
      audio.py             pre-baked voice lookup, ElevenLabs provider, synthesis cache
    web/
      index.html, style.css, app.js
      viewport.js          isometric backgrounds, sprite overlays, hotspot pins
      audio.js             plays voice lines; mute preference; never blocks a turn
    content/
      index.json, pc.json, items.json, common_actions.json, fallbacks.json
      npcs.json            cast: voice, character sheet (look, persona, speech, wants, never, ties, examples), dialogue topics   <-- in-play reveals
      scenes/*.json        locations, actions, outcomes           <-- in-play reveals
      story/               beats, the truth, Tilly's lines, endings, the Bureau's reply
                           <-- SPOILERS. Do not open if you are playing.
    art_prompts/           prompts for replacing the placeholder art with generated pixel art
    audio/                 pre-baked voice lines (README inside); tts/ cache is git-ignored
    saves/                 autosave.json (one slot) and settings.json

## Voice lines

Drop pre-baked MP3s into `web/audio/` and the game plays them at the right
moment: scene introductions, scripted topic lines, Buddy's hints, Tilly's
lines. The file name is the key (see `web/audio/README.md`).

Lines without a file can be spoken by ElevenLabs. In Settings (or `.env`): tick live
TTS and add the ElevenLabs key. The narrator and per-NPC voice ids are built in
(`engine/settings.py`); the narrator-voice field, the NPC-voice JSON map and the
model (default `eleven_flash_v2_5`) are there to override them. Every spoken line is
cached under `web/audio/tts/` by voice and text, so it is generated once. Fallback
order for any line: pre-baked file, cached synthesis, live call, silence. A
failed or slow call is logged and skipped; nothing in a turn ever waits on
audio, lines over the length limit stay silent (scene introductions get three
times the limit), and a mute button sits in the top bar.

## Art

Each location is a high-resolution isometric image shown crisp at the window
size, never pixelated and never cropped. Drop a PNG, WebP or JPEG at
`web/art/locations/<background>.<ext>` (`square`, `tavern`, `council`, `barn`,
`hideout`; the trail standoff reuses `barn`), generated at 16:9, 1920x1080 or
larger. Character images go in `web/art/npc/<id>.<ext>` (the NPC ids, plus
`buddy`, the Inclusion Committee liaison who follows you; the player is `pc`).
Nothing is drawn for the player until that file exists; an NPC without an
image shows a token with its initials. PNG and WebP are used as they are. A
JPG cannot be transparent, so a
JPG with a flat background colour (saturated magenta works; never white or
black) has that colour keyed out in the browser on first load. Every sprite is
then trimmed to its visible bounds, so its bottom edge is exactly where the
character meets the ground, and it is sized as a percentage of the viewport
height from `SPRITE_HEIGHT` in `web/viewport.js` or an optional `h` on the pin.
Waist-up and seated sprites are sized smaller so heads match the full bodies.
A pin can also name a pose variant with `sprite` (for example `brad-standing`),
falling back to the character's default file when the variant is missing. For
characters who sit or stand behind furniture, use a waist-up or seated pose cut
at the furniture's far edge.
Two more optional pin properties: `"flip": true` mirrors a sprite image (label and
hitbox stay put), and a transparent `web/art/locations/<background>-fg.png` with the
same 16:9 canvas is drawn above the sprites, so a lectern or counter front can
occlude a character standing behind it.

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
