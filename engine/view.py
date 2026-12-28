"""What the browser is allowed to see of the game."""

from . import audio, rules
from .state import has_flag


def build_view(state: dict, content, settings: dict | None = None) -> dict:
    settings = settings or {}
    scene = content.scene(state["scene"])
    pins = []
    for pin in scene.get("pins", []):
        kind = pin.get("type")
        if kind == "tilly_spot":
            if state.get("tilly_spot") == pin["id"]:
                pins.append({**pin, "type": "npc", "npc": "tilly", "label": "Tilly"})
            continue
        if kind == "exit":
            locked = not rules.meets(state, pin.get("requires"))
            pins.append({**pin, "locked": locked, "locked_text": pin.get("locked_text")})
            continue
        if not rules.meets(state, pin.get("requires")) or (pin.get("hide_if") and rules.meets(state, pin["hide_if"])):
            continue
        pins.append(dict(pin))
    if state["suspicion"] >= 3 and scene.get("patrol_follows", True) and not any(p.get("npc") == "patrol" for p in pins):
        x, y = scene.get("patrol_xy", [93.8, 93.3])
        pins.append({"id": "patrol", "type": "npc", "npc": "patrol", "x": x, "y": y, "label": "Cheer Patrol"})
    if has_flag(state, "has_dog") and scene.get("dog_follows", True) and not any(p.get("npc") == "dog" for p in pins):
        x, y = scene.get("dog_xy", [18.8, 96.7])
        pins.append({"id": "dog_follow", "type": "npc", "npc": "dog", "sprite": "dog-follow", "x": x, "y": y, "label": "Knuffel"})
    if scene.get("buddy_follows", True) and not any(p.get("npc") == "buddy" for p in pins):
        pc_x, pc_y = scene.get("pc_xy", [12.5, 94.4])
        x, y = scene.get("buddy_xy") or [round(pc_x + 8, 1), pc_y - 1]
        pins.append({"id": "buddy", "type": "npc", "npc": "buddy", "x": x, "y": y, "label": "Buddy (Inclusion Committee)"})

    # Talking and examining happen through buttons; the scene itself only takes
    # location clicks. During forced scenes and fights only the scripted options show.
    actions = []
    if not state.get("forced") and not state.get("combat"):
        for pin in pins:
            if pin.get("type") != "npc":
                continue
            if not scene.get("talk", True) and pin.get("npc") != "buddy":
                continue
            if pin["npc"] == "tilly" and not state.get("tilly_fresh", True):
                continue  # she has said her one thing for this visit
            actions.append({"id": f"talk:{pin['npc']}", "label": f"Talk to {content.npc(pin['npc'])['name']}", "kind": "talk", "npc": pin["npc"], "skill": None, "modifier": None})
        for pin in scene.get("pins", []):
            if pin.get("type") == "prop" and rules.meets(state, pin.get("requires")) and not (pin.get("hide_if") and rules.meets(state, pin["hide_if"])):
                actions.append({"id": f"prop:{pin['id']}", "label": pin["label"], "kind": "prop", "prop": pin["id"], "skill": None, "modifier": None})
    for action in rules.available_actions(state, content):
        actions.append({
            "id": action["id"],
            "label": action["label"],
            "kind": action.get("kind", "check"),
            "skill": action.get("skill"),
            "modifier": rules.skill_modifier(state, action["skill"]) if action.get("skill") else None,
        })

    inventory = []
    for entry in state["inventory"]:
        item = content.items[entry["id"]]
        inventory.append({
            "id": entry["id"],
            "qty": entry["qty"],
            "name": item["name"],
            "description": item.get("description", ""),
            "uses": item.get("uses", []),
        })

    view = {
        "scene": {
            "id": scene["id"],
            "name": scene["name"],
            "background": scene["background"],
            "pc_xy": scene.get("pc_xy", [12.5, 94.4]),
            "can_talk": scene.get("talk", True) and not state.get("forced"),
            "pins": pins,
        },
        "actions": actions,
        "pc": state["pc"],
        "inventory": inventory,
        "suspicion": {
            "value": state["suspicion"],
            "max": 10,
            "tier": rules.suspicion_tier(state["suspicion"]),
            "label": rules.suspicion_label(state["suspicion"]),
        },
        "tikkies": {"count": state["tikkies"], "total": state["tikkie_total"]},
        "combat": state.get("combat"),
        "forced": state.get("forced"),
        "forced_text": scene.get("forced_texts", {}).get(state.get("forced")),
        "beat": state["beat"],
        "act": {"id": state.get("act"), "title": rules.current_act(state, content).get("title", "")},
        "acts": [{"id": act.get("id"), "title": act.get("title", "")} for act in content.beats.get("acts", [])],
        "log": state["log"][-12:],
        "history": state["history"][-40:],
        "turn": state["turn"],
        "phase": state.get("phase", "play"),
        "ending": state.get("ending"),
        "stats": state["stats"],
    }
    by_name = {npc["name"]: npc_id for npc_id, npc in content.npcs.items()}
    annotated = []
    for entry in view["history"]:
        copy = dict(entry)
        if entry.get("audio"):
            copy["audio_url"] = audio.static_url(entry["audio"])
        if not copy.get("audio_url"):
            copy.setdefault("npc", by_name.get(entry.get("speaker"), ""))
            tts = audio.speakable(copy, settings)
            if tts:
                copy["tts"] = tts
        annotated.append(copy)
    view["history"] = annotated
    view["scene"]["audio_url"] = audio.static_url("scenes/" + scene["id"])
    view["viewport"] = content.index.get("viewport", {"aspect": "16 / 9"})
    if view["phase"] == "epilogue":
        view["epilogue"] = {
            "ending": content.endings["endings"].get(state.get("ending"), {}),
            "hq_reply": content.hq_reply["body"].replace("{tikkie_total}", f"{state['tikkie_total']:.2f}"),
        }
    return view
