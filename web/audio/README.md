# Voice lines

Drop pre-baked MP3s here and the game plays them at the right moment. Nothing
else needs configuring. The file name is the key the engine attaches to each
line; a missing file simply means silence.

| Key | Plays when |
| --- | --- |
| scenes/<background>.mp3 | entering the Square, Tavern, Council, Barn, Hideout (the introduction text) |
| topics/<npc>/<topic>.mp3 | that NPC's scripted topic lines, e.g. topics/vex/ask_quota.mp3 |
| buddy/hint-<n>.mp3 | Buddy's hints, n = position in the hints list of content/story/buddy.json (0-based); buddy/hint-default.mp3 for the fallback |
| buddy/comment-rule-<n>.mp3, buddy/comment-<scene>-<n>.mp3, buddy/comment-generic-<n>.mp3 | Buddy's fourth-wall commentary pools |
| buddy/quip-crit_fail-<n>.mp3, buddy/quip-crit_success-<n>.mp3 | Buddy's Nat 1 / Nat 20 quips |
| tilly/line-<n>.mp3 | Tilly's lines, n = position in the tilly_lines list of content/story/secrets.json |
| tts/<hash>.mp3 | cache for dynamic lines, written by the TTS hook (git-ignored) |

Buddy's static topics use topics/buddy/<topic>.mp3 (greeting, discourse,
pronouns, santa).

Dynamic narration and improvised NPC lines have no static file. When a live
TTS provider is wired in (engine/audio.py, synthesize()), the client asks
/api/audio/text for them; until then it stays silent and makes no requests.
