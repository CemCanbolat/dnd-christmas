"""Loads the JSON content tree once at startup.

Non-spoiler files live at the top of content/. Anything a player would learn
by playing lives in content/scenes/, and the truth, the beats and the endings
live in content/story/. The server only ever sends story/ material to the
browser once the game has reached the epilogue.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"


def _load(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


class Content:
    def __init__(self, root: Path = CONTENT_DIR):
        self.root = root
        self.index = _load(root / "index.json")
        self.pc = _load(root / "pc.json")
        self.items = {item["id"]: item for item in _load(root / "items.json")}
        self.npcs = {npc["id"]: npc for npc in _load(root / "npcs.json")}
        self.fallbacks = _load(root / "fallbacks.json")
        self.common_actions = _load(root / "common_actions.json")
        self.scenes = {
            scene["id"]: scene
            for scene in (_load(path) for path in sorted((root / "scenes").glob("*.json")))
        }
        self.beats = _load(root / "story" / "beats.json")
        self.secrets = _load(root / "story" / "secrets.json")
        self.buddy = _load(root / "story" / "buddy.json")
        self.endings = _load(root / "story" / "endings.json")
        self.hq_reply = _load(root / "story" / "hq_reply.json")

    def scene(self, scene_id: str) -> dict:
        if scene_id not in self.scenes:
            raise KeyError(f"Unknown scene {scene_id!r}")
        return self.scenes[scene_id]

    def npc(self, npc_id: str) -> dict:
        return self.npcs[npc_id]
