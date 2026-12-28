"""Bakes the game's fixed voice lines into web/audio/ with ElevenLabs.

Every line here is text the engine shows verbatim at a known moment, so it can
be spoken once and shipped as a file instead of synthesised live on every run:
scene introductions and return lines, unrolled topic lines, Tilly's lines, and
Buddy's hints and commentary. The narrator's prose and the actor's improvised
NPC lines are different every game and stay live.

    uv run python bake_audio.py                   list what would be baked, with char counts
    uv run python bake_audio.py --write           call ElevenLabs and save the files
    uv run python bake_audio.py --write --only scenes,tilly
    uv run python bake_audio.py --write --force   redo files that already exist

The key and the voice ids come from wherever the game reads them (.env, then
saves/settings.json). Existing files are kept unless --force, so an interrupted
run just continues. Topics whose lines vary by roll tier are skipped: one file
cannot stand for three outcomes.

A baked topic line also switches that topic back to its authored text in play
(the engine skips the actor's performance once a file exists), so the voice and
the words on screen always agree. Leave topics out with --only to keep them live.
"""
from __future__ import annotations

import argparse
import sys

from engine import audio
from engine import content as content_module
from engine import settings as settings_module

CATEGORIES = ("scenes", "topics", "tilly", "buddy")


def collect(content, settings: dict) -> list[dict]:
    """Every bakeable line with its category, key, text, voice id and speaker."""
    lines = []

    def add(category: str, key: str, text, kind: str, npc: str = "") -> None:
        text = (text or "").strip()
        if not text:
            return
        who = "narrator" if kind == "scene" else content.npcs[npc]["name"]
        lines.append({"category": category, "key": key, "text": text,
                      "voice": audio.voice_for(kind, npc, settings), "who": who})

    for scene_id, scene in content.scenes.items():
        add("scenes", f"scenes/{scene_id}", scene.get("intro"), "scene")
        add("scenes", f"scenes/{scene_id}-return", scene.get("return"), "scene")

    for npc_id, npc in content.npcs.items():
        for topic in npc.get("topics", []):
            if topic.get("dynamic"):
                continue  # Buddy's hint and comment pick their line at run time; baked below
            if topic.get("roll") and any(topic.get(f"{tier}_lines") for tier in ("success", "partial", "fail")):
                continue  # the words depend on the roll, so one file cannot cover them
            add("topics", f"topics/{npc_id}/{topic['id']}", "\n".join(topic.get("lines") or []), "npc", npc_id)

    for index, entry in enumerate(content.secrets.get("tilly_lines", [])):
        add("tilly", f"tilly/line-{index}", "\n".join(entry.get("lines", [])), "npc", "tilly")

    buddy = content.buddy
    for index, entry in enumerate(buddy.get("hints", [])):
        add("buddy", f"buddy/hint-{index}", "\n".join(entry.get("lines", [])), "npc", "buddy")
    commentary = buddy.get("commentary", {})
    for index, entry in enumerate(commentary.get("rules", [])):
        add("buddy", f"buddy/comment-rule-{index}", "\n".join(entry.get("lines", [])), "npc", "buddy")
    for pool_name, pool in commentary.get("by_scene", {}).items():
        for index, text in enumerate(pool):
            add("buddy", f"buddy/comment-{pool_name}-{index}", text, "npc", "buddy")
    for index, text in enumerate(commentary.get("generic", [])):
        add("buddy", f"buddy/comment-generic-{index}", text, "npc", "buddy")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Bake the game's fixed voice lines with ElevenLabs.")
    parser.add_argument("--write", action="store_true", help="call ElevenLabs and save files (default: only list)")
    parser.add_argument("--only", default=",".join(CATEGORIES), help=f"comma-separated categories: {', '.join(CATEGORIES)}")
    parser.add_argument("--force", action="store_true", help="regenerate files that already exist")
    args = parser.parse_args(argv)

    wanted = {name.strip() for name in args.only.split(",") if name.strip()}
    unknown = wanted - set(CATEGORIES)
    if unknown:
        parser.error(f"unknown category: {', '.join(sorted(unknown))}")

    settings = settings_module.load_settings()
    lines = [line for line in collect(content_module.Content(), settings) if line["category"] in wanted]

    pending = []
    total_chars = 0
    for line in lines:
        path = audio.AUDIO_DIR / f"{line['key']}.mp3"
        if not path.exists() or args.force:
            pending.append((line, path))
            total_chars += len(line["text"])
        plan = "keep" if path.exists() and not args.force else "bake"
        preview = line["text"].replace("\n", " ")[:60]
        print(f"{plan}  {line['category']:7} {line['key']:36} {len(line['text']):4} chars  {line['who']}: {preview}")
    print(f"\n{len(pending)} lines to bake, {len(lines) - len(pending)} already baked, {total_chars} characters to synthesise.")
    if not pending:
        return 0
    if not args.write:
        print("Dry run. Add --write to call ElevenLabs.")
        return 0

    if not settings.get("elevenlabs_api_key"):
        print("No ElevenLabs key. Set ELEVENLABS_API_KEY in .env or save it in Settings.", file=sys.stderr)
        return 2
    missing_voice = sorted({line["who"] for line, _ in pending if not line["voice"]})
    if missing_voice:
        print(f"No voice id for: {', '.join(missing_voice)}.", file=sys.stderr)
        return 2

    forced = {**settings, "tts_enabled": True}
    failures = 0
    for line, path in pending:
        data = audio.synthesize(line["text"], line["voice"], forced)
        if not data:
            failures += 1
            print(f"FAIL  {line['key']}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"ok    {line['key']}  ({len(data) // 1024} KB)")
    print(f"\nBaked {len(pending) - failures} of {len(pending)} lines into {audio.AUDIO_DIR}.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
