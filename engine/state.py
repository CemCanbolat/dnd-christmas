"""Game state is a plain dict so it serialises straight to disk."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAVE_DIR = ROOT / "saves"
SAVE_FILE = SAVE_DIR / "autosave.json"


def new_game(content, name: str = "") -> dict:
    pc = json.loads(json.dumps(content.pc))
    pc["name"] = (name or pc["name"]).strip()[:24] or pc["name"]
    return {
        "version": 1,
        "pc": pc,
        "inventory": [dict(entry) for entry in content.index["starting_inventory"]],
        "flags": [],
        "suspicion": 0,
        "tikkies": 0,
        "tikkie_total": 0.0,
        "scene": content.index["start_scene"],
        "beat": content.index["start_beat"],
        "act": None,
        "phase": "play",
        "turn": 0,
        "visited": [],
        "history": [],
        "recent_narration": [],
        "recent_npc_lines": [],
        "buddy_turn": -99,
        "combat": None,
        "advantage_next": False,
        "scene_uses": [],
        "ending": None,
        "forced": None,
        "tilly_spot": None,
        "tilly_fresh": False,
        "stats": {"crit_success": 0, "crit_fail": 0, "cookies": 0, "tikkies": 0},
        "log": [],
    }


def load_game() -> dict | None:
    if not SAVE_FILE.exists():
        return None
    return json.loads(SAVE_FILE.read_text(encoding="utf-8"))


def save_game(state: dict) -> None:
    SAVE_DIR.mkdir(exist_ok=True)
    SAVE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def delete_save() -> None:
    if SAVE_FILE.exists():
        SAVE_FILE.unlink()


def has_flag(state: dict, flag: str) -> bool:
    return flag in state["flags"]


def set_flag(state: dict, flag: str) -> None:
    if flag and flag not in state["flags"]:
        state["flags"].append(flag)


def has_item(state: dict, item_id: str, qty: int = 1) -> bool:
    return any(entry["id"] == item_id and entry["qty"] >= qty for entry in state["inventory"])


def add_item(state: dict, item_id: str, qty: int = 1) -> None:
    for entry in state["inventory"]:
        if entry["id"] == item_id:
            entry["qty"] += qty
            return
    state["inventory"].append({"id": item_id, "qty": qty})


def remove_item(state: dict, item_id: str, qty: int = 1) -> None:
    for entry in state["inventory"]:
        if entry["id"] == item_id:
            entry["qty"] -= qty
            break
    state["inventory"] = [entry for entry in state["inventory"] if entry["qty"] > 0]


def log(state: dict, text: str) -> None:
    state["log"].append(text)
    del state["log"][:-40]


def push_narration(state: dict, text: str, window: int) -> None:
    state["recent_narration"].append(text)
    del state["recent_narration"][:-max(1, window)]
