# Voice lines

Drop pre-baked MP3s here and the game plays them at the right moment. Nothing
else needs configuring. The file name is the key the engine attaches to each
line; a missing file simply means silence.

`uv run python bake_audio.py` lists every fixed line that can live here (scene
texts, unrolled topic lines, Tilly, Buddy); `--write` synthesises them all with
the ElevenLabs key and voices from your settings, and skips files already present.

| Key | Plays when |
| --- | --- |
| scenes/<scene>.mp3 | the first arrival in the Square, Tavern, Council, Barn, Standoff, Hideout (the introduction text) |
| scenes/<scene>-return.mp3 | arriving there again (the shorter return text) |
| topics/<npc>/<topic>.mp3 | that NPC's scripted topic lines, e.g. topics/vex/ask_quota.mp3 |
| buddy/hint-<n>.mp3 | Buddy's hints, n = position in the hints list of content/story/buddy.json (0-based); buddy/hint-default.mp3 for the fallback |
| buddy/comment-rule-<n>.mp3, buddy/comment-<scene>-<n>.mp3, buddy/comment-generic-<n>.mp3 | Buddy's fourth-wall commentary pools |
| tilly/line-<n>.mp3 | Tilly's lines, n = position in the tilly_lines list of content/story/secrets.json |
| tts/<hash>.mp3 | cache for dynamic lines, written by the TTS hook (git-ignored) |

Buddy's static topics use topics/buddy/<topic>.mp3 (greeting, discourse,
pronouns, santa).

Dynamic narration and improvised NPC lines have no static file. When a live
TTS is on (Settings: live TTS + ElevenLabs key + narrator voice id), the client
asks /api/audio/text for the newest one after the text is already on screen.
The server checks the cache under tts/ first, calls ElevenLabs only on a miss,
and stores the result. Voice choice: narrator voice for narration and scene
lines; for NPC lines the NPC's entry in the NPC-voice map, else the narrator
voice (the built-in map is in engine/settings.py; Settings or .env override it).
Until live TTS is enabled the client makes no requests at all.
