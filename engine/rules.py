"""Deterministic game rules.

Everything that changes game state happens here. The LLM never decides an
outcome, never rolls dice, and never sees a fact the player hasn't unlocked.
"""
import random
import logging
import re

from . import audio, dice, prompts
from .state import add_item, has_flag, has_item, log, push_narration, remove_item, set_flag

gm_log = logging.getLogger("yule.gm")
_KEY_TOKEN_RE = re.compile(r"\b[A-Z][a-z]+(?:[ '-][A-Z][a-z]+)*\b|\b\d+\b")
_KEY_STOPWORDS = {
    "The", "He", "She", "It", "They", "You", "We", "I", "A", "An", "But", "And", "So", "If", "That",
    "This", "There", "Then", "Nobody", "Everyone", "Somebody", "Anybody", "Don't", "Do", "Not", "What",
    "When", "Why", "How", "Oh", "Yeah", "Yes", "No", "Well", "Now", "Look", "Listen", "Okay", "Hi",
    "Hello", "Please", "Because", "Since", "While", "Your", "My", "His", "Her", "Our", "Their", "Its",
    "Nobody's", "Here", "Even", "Still", "Also", "Just", "Only", "Very", "Really", "Never", "Always",
    "Right", "Left", "Good", "Bad", "Fine", "Sure", "Thanks", "Thank", "Sorry", "Merry", "Christmas",
}

SKILL_ABILITY = {
    "Deception": "CHA",
    "Persuasion": "CHA",
    "Intimidation": "CHA",
    "Investigation": "INT",
    "Insight": "WIS",
    "Stealth": "DEX",
    "Sleight of Hand": "DEX",
    "Attack": "DEX",
}

TIER_LABELS = {
    "crit_success": "Critical success",
    "success": "Success",
    "partial": "Partial success",
    "fail": "Failure",
    "crit_fail": "Critical failure",
    "none": "No roll",
}

DEFAULT_TIER_EFFECTS = {
    "partial": [{"op": "suspicion", "value": 1}],
    "crit_fail": [{"op": "suspicion", "value": 1}],
}

SUSPICION_LABELS = {
    "none": "Unnoticed",
    "tailed": "Tailed by the Cheer Patrol (+1 DC)",
    "person_of_interest": "Person of Interest (+2 DC, NPCs clam up)",
    "grinkle": "Certified Grinkle",
}

# Order matters: the first match wins when the arbiter is offline.
FREE_TEXT_KEYWORDS = (
    ("Attack", ("hit", "punch", "attack", "stamp", "kick", "smash", "swing", "slap")),
    ("Sleight of Hand", ("steal", "pick", "pocket", "lift", "untie", "snatch", "pickpocket")),
    ("Stealth", ("sneak", "hide", "creep", "slip past", "quiet", "tiptoe", "unseen")),
    ("Intimidation", ("threaten", "intimidate", "scare", "stare down", "demand", "shout", "yell")),
    ("Deception", ("lie", "pretend", "bluff", "fake", "claim", "insist")),
    ("Insight", ("read", "sense", "study", "tell if", "figure out")),
    ("Investigation", ("search", "look", "examine", "inspect", "check", "find", "investigate")),
    ("Persuasion", ("ask", "persuade", "convince", "beg", "talk", "bribe", "offer", "tell", "promise", "flatter")),
)


class RuleError(Exception):
    """The client asked for something the rules don't allow."""


# ------------------------------------------------------------------ suspicion

def suspicion_tier(value: int) -> str:
    if value >= 10:
        return "grinkle"
    if value >= 6:
        return "person_of_interest"
    if value >= 3:
        return "tailed"
    return "none"


def suspicion_label(value: int) -> str:
    return SUSPICION_LABELS[suspicion_tier(value)]


def dc_adjustment(state: dict) -> int:
    """Suspicion 3-5: +1 DC. Suspicion 6+: +2 DC."""
    return {"none": 0, "tailed": 1, "person_of_interest": 2, "grinkle": 2}[suspicion_tier(state["suspicion"])]


# ---------------------------------------------------------------- requirements

def meets(state: dict, requirement) -> bool:
    if not requirement:
        return True
    if "flag" in requirement and not has_flag(state, requirement["flag"]):
        return False
    if "not_flag" in requirement and has_flag(state, requirement["not_flag"]):
        return False
    if "any_flags" in requirement and not any(has_flag(state, f) for f in requirement["any_flags"]):
        return False
    if "all_flags" in requirement and not all(has_flag(state, f) for f in requirement["all_flags"]):
        return False
    if "item" in requirement and not has_item(state, requirement["item"], requirement.get("qty", 1)):
        return False
    if "suspicion_below" in requirement and state["suspicion"] >= requirement["suspicion_below"]:
        return False
    if "suspicion_above" in requirement and state["suspicion"] <= requirement["suspicion_above"]:
        return False
    if "combat" in requirement and bool(state.get("combat")) != requirement["combat"]:
        return False
    if "scene" in requirement and state["scene"] != requirement["scene"]:
        return False
    if "stat_above" in requirement:
        key, threshold = requirement["stat_above"]
        value = state["stats"].get(key, 0) if key in state.get("stats", {}) else state.get(key, 0)
        if not value > threshold:
            return False
    return True


# ---------------------------------------------------------------------- rolls

def skill_modifier(state: dict, skill: str) -> int:
    ability = SKILL_ABILITY.get(skill, "DEX")
    modifier = state["pc"]["abilities"][ability]["mod"]
    if skill in state["pc"]["proficient"]:
        modifier += state["pc"]["prof_bonus"]
    return modifier


def effective_dc(state: dict, action: dict) -> int:
    dc = int(action.get("dc", 12))
    for mod in action.get("dc_mod_if", []):
        requirement = mod.get("requires") or ({"flag": mod["flag"]} if "flag" in mod else None)
        if meets(state, requirement):
            dc += int(mod.get("mod", 0))
    return dc


def _wants_advantage(state: dict, action: dict) -> bool:
    if state.get("advantage_next"):
        return True
    return bool(action.get("advantage_if") and meets(state, action["advantage_if"]))


def _roll_pair(advantage: bool) -> list[int]:
    return [dice.roll_d20(), dice.roll_d20()] if advantage else [dice.roll_d20()]


def _note_crit(state: dict, tier: str) -> bool:
    """A Nat 20 buys a point of goodwill. Returns whether it did."""
    if tier == "crit_success":
        state["stats"]["crit_success"] += 1
        if state["suspicion"] > 0:
            state["suspicion"] -= 1
            return True
    elif tier == "crit_fail":
        state["stats"]["crit_fail"] += 1
    return False


def make_check(state: dict, skill: str, base_dc: int, advantage: bool = False) -> dict:
    if state.get("advantage_next"):
        advantage = True
        state["advantage_next"] = False
    rolls = _roll_pair(advantage)
    d20 = max(rolls)
    modifier = skill_modifier(state, skill)
    dc = base_dc + dc_adjustment(state)
    total = d20 + modifier
    tier = dice.tier_for(d20, total, dc)
    return {
        "kind": "check",
        "skill": skill,
        "d20": d20,
        "rolls": rolls,
        "mod": modifier,
        "total": total,
        "dc": dc,
        "tier": tier,
        "label": TIER_LABELS[tier],
        "advantage": advantage,
        "goodwill": _note_crit(state, tier),
    }


def _roll_damage(expression: str, crit: bool) -> int:
    roll = dice.roll_expression(expression)
    return roll["total"] + (sum(roll["rolls"]) if crit else 0)


def make_attack_roll(state: dict, enemy: dict, damage: str, advantage: bool = False) -> dict:
    if state.get("advantage_next"):
        advantage = True
        state["advantage_next"] = False
    rolls = _roll_pair(advantage)
    d20 = max(rolls)
    modifier = skill_modifier(state, "Attack")
    total = d20 + modifier
    ac = int(enemy["combat"]["ac"])
    hit = d20 == 20 or (d20 != 1 and total >= ac)
    tier = "crit_success" if d20 == 20 else "crit_fail" if d20 == 1 else "success" if hit else "fail"
    return {
        "kind": "attack",
        "skill": "Attack",
        "enemy": enemy["name"],
        "d20": d20,
        "rolls": rolls,
        "mod": modifier,
        "total": total,
        "dc": ac,
        "vs": "AC",
        "tier": tier,
        "label": TIER_LABELS[tier],
        "advantage": advantage,
        "hit": hit,
        "damage": _roll_damage(damage, tier == "crit_success") if hit else 0,
        "goodwill": _note_crit(state, tier),
    }


# -------------------------------------------------------------------- effects

def apply_effects(state: dict, content, effects) -> list[str]:
    """Apply engine ops. Returns human-readable events for the log and the LLM."""
    events = []
    for effect in effects or []:
        op = effect.get("op")
        value = effect.get("value")
        if op == "flag":
            set_flag(state, value)
        elif op == "suspicion":
            before = state["suspicion"]
            state["suspicion"] = max(0, min(10, before + int(value)))
            events.append(f"Suspicion {state['suspicion'] - before:+d} (now {state['suspicion']}/10)")
        elif op == "suspicion_set":
            state["suspicion"] = max(0, min(10, int(value)))
            events.append(f"Suspicion is now {state['suspicion']}/10")
        elif op == "item":
            qty = int(effect.get("qty", 1))
            value = value or effect.get("id")
            name = content.items.get(value, {}).get("name", value)
            if qty > 0:
                add_item(state, value, qty)
                events.append(f"Gained {name} x{qty}")
            else:
                remove_item(state, value, -qty)
                events.append(f"Lost {name}")
        elif op == "hp":
            before = state["pc"]["hp"]
            state["pc"]["hp"] = max(0, min(state["pc"]["max_hp"], before + int(value)))
            events.append(f"HP {state['pc']['hp'] - before:+d} (now {state['pc']['hp']}/{state['pc']['max_hp']})")
        elif op == "beat":
            advance_beat(state, content, value)
        elif op == "tikkie":
            state["tikkies"] += 1
            state["stats"]["tikkies"] += 1
            state["tikkie_total"] = round(state["tikkie_total"] + float(value), 2)
            events.append(f"Tikkie received: EUR {float(value):.2f} (total EUR {state['tikkie_total']:.2f})")
        elif op == "ending":
            state["ending"] = value
            advance_beat(state, content, "ending")
        elif op == "move":
            move_to(state, content, value)
            events.append(f"Moved to {content.scene(value)['name']}")
        elif op == "combat_start":
            start_combat(state, content, value)
            events.append(f"Fight started: {content.npc(value)['name']}")
        elif op == "advantage":
            state["advantage_next"] = True
            events.append("Advantage on your next check here")
        elif op == "forced":
            state["forced"] = value
        elif op == "clear_forced":
            state["forced"] = None
        elif op == "phase":
            state["phase"] = value
        elif op == "stat":
            key = value
            state["stats"][key] = state["stats"].get(key, 0) + int(effect.get("amount", 1))
        elif op == "note":
            events.append(f"Note: {value}")
    return events


def advance_beat(state: dict, content, beat_id: str) -> None:
    order = content.beats["order"]
    if beat_id in order and order.index(beat_id) > order.index(state["beat"]):
        state["beat"] = beat_id


def current_act(state: dict, content) -> dict:
    """Acts are a pacing and tone layer over the beats. Derived, never stored as truth."""
    acts = content.beats.get("acts", [])
    for act in acts:
        if state["beat"] in act.get("beats", []):
            return act
    return acts[-1] if acts else {}


def sync_act(state: dict, content) -> bool:
    """Record the current act and drop an act card into the history when it changes."""
    act = current_act(state, content)
    previous = state.get("act")
    state["act"] = act.get("id")
    if previous is not None and previous != act.get("id"):
        state["history"].append({
            "turn": state["turn"],
            "kind": "act",
            "title": act.get("title", ""),
            "text": act.get("card", ""),
        })
        return True
    return False


# ----------------------------------------------------------------- movement

def move_to(state: dict, content, scene_id: str) -> dict:
    scene = content.scene(scene_id)
    state["scene"] = scene_id
    state["combat"] = None
    state["advantage_next"] = False
    first = scene_id not in state["visited"]
    events = []
    if first:
        state["visited"].append(scene_id)
        events += apply_effects(state, content, scene.get("on_first_enter", []))
    if scene.get("beat"):
        advance_beat(state, content, scene["beat"])
    forced = scene.get("enter_forced")
    if forced and meets(state, scene.get("enter_forced_requires")):
        state["forced"] = forced
    else:
        state["forced"] = None
    tilly = maybe_place_tilly(state, scene)
    return {"first": first, "events": events, "tilly": tilly}


def maybe_place_tilly(state: dict, scene: dict):
    """Tilly turns up in impossible spots, bored. Wherever she is, she has one thing to say per visit."""
    state["tilly_spot"] = None
    spots = [pin for pin in scene.get("pins", []) if pin.get("type") == "tilly_spot"]
    spot = None
    if spots and dice.roll_int(1, 100) <= int(scene.get("tilly_chance", 0)):
        spot = random.choice(spots)
        state["tilly_spot"] = spot["id"]
    # A scene where she simply stands (the square, by the tree) counts too.
    state["tilly_fresh"] = bool(spot) or any(
        pin.get("type") == "npc" and pin.get("npc") == "tilly" and meets(state, pin.get("requires"))
        for pin in scene.get("pins", [])
    )
    return spot


def try_move(state: dict, content, pin_id: str) -> dict:
    scene = content.scene(state["scene"])
    pin = next((p for p in scene["pins"] if p["id"] == pin_id), None)
    if pin is None or pin.get("type") != "exit":
        raise RuleError("You can't go that way.")
    if state.get("forced"):
        raise RuleError("You're not going anywhere.")
    if pin.get("requires") and not meets(state, pin.get("requires")):
        return {"ok": False, "reason": pin.get("locked_text", "Not yet.")}
    blocked = pin.get("blocked_by")
    if blocked and meets(state, blocked.get("requires")):
        info = move_to(state, content, blocked["redirect"])
        return {"ok": True, "redirect": True, **_arrival(state, content, info)}
    info = move_to(state, content, pin["to"])
    return {"ok": True, **_arrival(state, content, info)}


def _arrival(state: dict, content, info: dict) -> dict:
    scene = content.scene(state["scene"])
    text = scene["intro"] if info["first"] else scene.get("return", scene["intro"])
    return {"first": info["first"], "text": text, "events": info["events"], "tilly": bool(info["tilly"])}


# -------------------------------------------------------------------- combat

def start_combat(state: dict, content, enemy_id: str) -> None:
    enemy = content.npc(enemy_id)
    spec = enemy["combat"]
    state["combat"] = {
        "enemy": enemy_id,
        "name": enemy["name"],
        "hp": spec["hp"],
        "max_hp": spec["hp"],
        "round": 1,
    }


def enemy_turn(state: dict, content) -> dict:
    combat = state["combat"]
    enemy = content.npc(combat["enemy"])
    spec = enemy["combat"]
    d20 = dice.roll_d20()
    total = d20 + int(spec.get("attack_bonus", 3))
    hit = d20 == 20 or (d20 != 1 and total >= state["pc"]["ac"])
    damage = dice.roll_expression(spec["damage"])["total"] if hit else 0
    if hit:
        state["pc"]["hp"] = max(0, state["pc"]["hp"] - damage)
    combat["round"] += 1
    return {
        "enemy": enemy["name"],
        "move": spec.get("move_name", "attacks"),
        "d20": d20,
        "total": total,
        "target": state["pc"]["ac"],
        "hit": hit,
        "damage": damage,
    }


def end_combat(state: dict, content, outcome: str):
    """outcome is 'defeated' or 'yield'. Returns (text, events)."""
    enemy = content.npc(state["combat"]["enemy"])
    result = enemy["combat"].get(f"on_{outcome}", {})
    state["combat"] = None
    events = apply_effects(state, content, result.get("apply", []))
    return format_text(result.get("text", ""), state, content, enemy=enemy["name"]), events


def knocked_out(state: dict, content) -> str:
    """HP 0 never ends a one-shot. The Patrol scrape you up and fine you."""
    state["pc"]["hp"] = max(1, state["pc"]["max_hp"] // 4)
    state["combat"] = None
    state["suspicion"] = min(10, state["suspicion"] + 2)
    set_flag(state, "knocked_out")
    move_to(state, content, content.index.get("knockout_scene", "square"))
    return content.fallbacks["generic"]["knocked_out"]


# ------------------------------------------------------------------- actions

def _combat_actions(state: dict, content) -> list[dict]:
    if not state.get("combat"):
        return []
    enemy = content.npc(state["combat"]["enemy"])
    spec = enemy["combat"]
    actions = []
    for template in content.common_actions.get("combat", []):
        action = dict(template)
        action["label"] = action["label"].replace("{enemy}", enemy["name"])
        if action["id"] == "combat_intimidate":
            action["dc"] = int(spec.get("morale_dc", 12))
        elif action["id"] == "combat_flee":
            action["dc"] = int(spec.get("pursuit_dc", 12))
        actions.append(action)
    return actions


def action_visible(state: dict, action: dict) -> bool:
    group = action.get("forced_group")
    if state.get("forced"):
        return group == state["forced"]
    if group:
        return False
    if action.get("once") and has_flag(state, action["once"]):
        return False
    if action.get("requires") and not meets(state, action["requires"]):
        return False
    if action.get("hide_if") and meets(state, action["hide_if"]):
        return False
    if action.get("once_per_scene") and f"{action['id']}:{state['scene']}" in state["scene_uses"]:
        return False
    return True


def available_actions(state: dict, content) -> list[dict]:
    scene = content.scene(state["scene"])
    candidates = list(scene.get("actions", [])) + _combat_actions(state, content)
    candidates += content.common_actions.get("always", [])
    return [action for action in candidates if action_visible(state, action)]


def find_action(state: dict, content, action_id: str):
    for action in available_actions(state, content):
        if action["id"] == action_id:
            return action
    return None


def pick_outcome(content, action: dict, tier: str) -> dict:
    outcomes = action.get("outcomes") or {}
    if tier in outcomes:
        return outcomes[tier]
    if tier == "crit_success" and "success" in outcomes:
        return {**outcomes["success"], "crit": True}
    if tier == "crit_fail" and "fail" in outcomes:
        return {**outcomes["fail"], "crit": True}
    skill_fallbacks = content.fallbacks.get(action.get("skill"), {})
    text = skill_fallbacks.get(tier) or content.fallbacks["generic"].get(tier, "")
    return {"text": text, "apply": DEFAULT_TIER_EFFECTS.get(tier, []), "fallback": True}


def format_text(text: str, state: dict, content, enemy: str = "") -> str:
    text = (text or "").replace("{enemy}", enemy or "them").replace("{pc}", state["pc"]["name"])
    return (text.replace("{tikkies}", f"{state['tikkie_total']:.2f}").replace("{turns}", str(state["turn"]))
            .replace("{nat1s}", str(state["stats"].get("crit_fail", 0))))


def _public_action(action: dict, text) -> dict:
    return {
        "id": action.get("id"),
        "label": action.get("label", ""),
        "skill": action.get("skill"),
        "target": action.get("target"),
        "raw": text,
    }


# ------------------------------------------------------------------ free text

def heuristic_classify(text: str) -> dict:
    lowered = text.lower()
    for skill, words in FREE_TEXT_KEYWORDS:
        if any(word in lowered for word in words):
            return {"skill": skill, "target": "environment", "intent": "chat", "summary": text[:80]}
    return {"skill": "None", "target": "environment", "intent": "chat", "summary": text[:80]}


def _present_npcs(state: dict, scene: dict) -> list[str]:
    present = []
    for pin in scene.get("pins", []):
        if pin.get("type") == "npc" and meets(state, pin.get("requires")) and not (pin.get("hide_if") and meets(state, pin["hide_if"])):
            present.append(pin["npc"])
    if scene.get("buddy_follows", True):
        present.append("buddy")
    if state.get("tilly_spot"):
        present.append("tilly")
    if state["suspicion"] >= 3 and scene.get("patrol_follows", True):
        present.append("patrol")
    if has_flag(state, "has_dog") and scene.get("dog_follows", True):
        present.append("dog")
    return present


def _actor_lines(state: dict, content, llm, settings: dict, result: dict, scene=None) -> list[dict]:
    """Optional second model: improvises the NPCs' spoken lines. Empty when not configured."""
    if llm is None or not getattr(llm, "actor_online", False):
        return []
    scene = scene or content.scene(state["scene"])
    present = [npc for npc in _present_npcs(state, scene) if npc != "dog"]
    if not present:
        return []
    try:
        lines = llm.act(prompts.actor_messages(settings, state, content, scene, result), present)
    except Exception:  # noqa: BLE001 - the narrator voices the NPCs when the actor fails
        return []
    target = (result.get("action") or {}).get("target")
    if target != "buddy":
        # Buddy only speaks when the player addresses him.
        lines = [line for line in lines if line["npc"] != "buddy"]
    if target in present:
        # A conversation with one NPC is with that NPC alone; the square does not pile on.
        return [line for line in lines if line["npc"] == target]
    # An action aimed at the room gets one bystander at most, not a chorus.
    speaker = lines[0]["npc"] if lines else None
    return [line for line in lines if line["npc"] == speaker]


def buddy_lines(state: dict, content, kind: str) -> dict:
    """Buddy's dynamic topics: the next-step hint, or fourth-wall commentary.

    Returns {"lines": [...], "audio": <static audio key or None>} so a pre-baked
    voice line can be shipped as web/audio/<key>.mp3.
    """
    data = content.buddy
    if kind == "hint":
        for index, entry in enumerate(data.get("hints", [])):
            if meets(state, entry.get("requires")):
                return {"lines": entry["lines"], "audio": f"buddy/hint-{index}"}
        return {"lines": ["'You're not stuck,' Buddy says. 'You're auditing. But if you were stuck, I'd say talk to whoever looks least useful.'"], "audio": "buddy/hint-default"}
    if kind == "comment":
        commentary = data.get("commentary", {})
        for index, entry in enumerate(commentary.get("rules", [])):
            if meets(state, entry.get("requires")):
                return {"lines": entry["lines"], "audio": f"buddy/comment-rule-{index}"}
        pool_name = state["scene"] if state["scene"] in commentary.get("by_scene", {}) else "generic"
        pool = commentary.get("by_scene", {}).get(pool_name) or commentary.get("generic", [])
        if not pool:
            return {"lines": [], "audio": None}
        index = random.randrange(len(pool))
        return {"lines": [pool[index]], "audio": f"buddy/comment-{pool_name}-{index}"}
    return {"lines": [], "audio": None}


DIFFICULTY_DC = {"easy": 8, "medium": 12, "hard": 16}


def _available_topics(state: dict, content, present: list[str]) -> list[dict]:
    """Scripted topics the player's free text could be routed to, for the NPCs present."""
    topics = []
    for npc_id in present:
        if npc_id == "dog":
            continue
        for topic in dialogue_options(state, content, npc_id)["topics"]:
            topics.append({"npc": npc_id, "id": topic["id"], "label": topic["label"]})
    return topics


def _visible_props(state: dict, scene: dict) -> list[dict]:
    """The props in the scene the player could examine right now, for the arbiter."""
    return [
        {"id": pin["id"], "label": pin.get("label", pin["id"])}
        for pin in scene.get("pins", [])
        if pin.get("type") == "prop" and pin["id"] in (scene.get("props") or {})
        and meets(state, pin.get("requires")) and not (pin.get("hide_if") and meets(state, pin["hide_if"]))
    ]


def classify_free_action(state: dict, content, llm, scene: dict, text: str, chosen_skill=None) -> dict:
    """Free text becomes a routed scene action, prop or topic, a check with an approach-based DC, or pure chat."""
    present = _present_npcs(state, scene)
    topics = _available_topics(state, content, present)
    actions = available_actions(state, content)
    props = _visible_props(state, scene)
    verdict = None
    if getattr(llm, "arbiter_online", False):
        verdict = llm.classify(text, present, scene["name"], content, topics, actions, props, chosen_skill, state["suspicion"])
    if not verdict:
        verdict = heuristic_classify(text)
    # The player names the skill. The arbiter's own guess only matters for
    # recognising an attack that starts a fight.
    skill = chosen_skill or verdict.get("skill")
    if skill not in SKILL_ABILITY:
        skill = "None"
    target = verdict.get("target") if verdict.get("target") in present else "environment"
    summary = (verdict.get("summary") or text).strip()[:120]
    difficulty = verdict.get("difficulty") if verdict.get("difficulty") in DIFFICULTY_DC else "medium"
    base = {"id": "free", "label": summary, "target": target, "raw": text}

    # A scripted scene action runs exactly as its button used to: its skill, its
    # DC, its authored outcomes and effects, with the player's words in the log.
    # With a skill picked, an authored action or topic is used only when it is that
    # kind of check; otherwise the player's declaration stands as a plain check.
    routed_action = find_action(state, content, verdict.get("action"))
    if routed_action and _action_fits_skill(routed_action, chosen_skill):
        return {**routed_action, "target": target if target != "environment" else None, "raw": text}

    if verdict.get("prop") in {prop["id"] for prop in props}:
        return {**base, "kind": "prop", "prop": verdict["prop"]}

    routed = verdict.get("topic")
    if routed and any(t["npc"] == routed["npc"] and t["id"] == routed["id"] and _topic_fits_skill(state, content, t["npc"], t["id"], chosen_skill) for t in topics):
        return {**base, "kind": "topic", "topic_npc": routed["npc"], "topic_id": routed["id"]}
    # Whatever you say to Tilly, she gives her one line for this visit.
    if target == "tilly" and state.get("tilly_fresh"):
        return {**base, "kind": "topic", "topic_npc": "tilly", "topic_id": "talk"}

    if state.get("combat"):
        if not chosen_skill:
            # Every move in a fight is a roll, and the player picks which.
            return {**base, "kind": "none", "_needs_skill": "fight"}
        if skill in ("Attack", "Sleight of Hand"):
            return {**base, "kind": "attack", "damage": "1d6+2"}
        if skill in ("Intimidation", "Persuasion", "Deception"):
            morale = int(content.npc(state["combat"]["enemy"])["combat"].get("morale_dc", 12))
            return {**base, "kind": "check", "skill": "Intimidation", "treat_as": "combat_intimidate", "dc": morale}
        if skill == "Stealth":
            pursuit = int(content.npc(state["combat"]["enemy"])["combat"].get("pursuit_dc", 12))
            return {**base, "kind": "check", "skill": "Stealth", "treat_as": "combat_flee", "dc": pursuit}
        return {**base, "kind": "none"}

    if skill == "Attack":
        if target in scene.get("attackable", []):
            return {**base, "kind": "event", "target": target, "text": scene.get("attack_text", ""),
                    "apply": [{"op": "combat_start", "value": target}]}
        return {**base, "kind": "none"}
    if skill == "None" or not chosen_skill:
        # No skill picked: the player is not rolling, the scene just answers.
        return {**base, "kind": "none"}
    return {
        **base,
        "kind": "check",
        "skill": skill,
        "dc": DIFFICULTY_DC[difficulty],
        "difficulty": difficulty,
        "outcomes": scene.get("free_outcomes", {}).get(skill) or {},
    }


# ---------------------------------------------------------------------- turns

def _action_fits_skill(action: dict, chosen_skill) -> bool:
    """An authored action matches a picked skill when it is that kind of check; attacks match Attack."""
    if not chosen_skill:
        return True
    if action.get("kind") == "attack":
        return chosen_skill == "Attack"
    return action.get("skill") == chosen_skill


def _topic_fits_skill(state: dict, content, npc_id: str, topic_id: str, chosen_skill) -> bool:
    """A topic matches any picked skill when it rolls nothing, and only its own skill when it rolls."""
    if not chosen_skill:
        return True
    topic = next((t for t in content.npc(npc_id).get("topics", []) if t["id"] == topic_id), None)
    roll_skill = (topic.get("roll") or {}).get("skill") if topic else None
    return roll_skill is None or roll_skill == chosen_skill


def _required_skill(state: dict, content, action: dict) -> str | None:
    """The skill an authored action or topic rolls, which the player must pick to attempt it."""
    kind = action.get("kind")
    if kind == "attack":
        return "Attack"
    if kind == "check":
        return action.get("skill")
    if kind == "topic":
        npc_id = action["topic_npc"]
        topic = next((t for t in content.npc(npc_id).get("topics", []) if t["id"] == action["topic_id"]), None)
        if topic and topic.get("info") and _clammed(state, content.npc(npc_id)):
            return None  # they clam up instead of making it a check
        return (topic.get("roll") or {}).get("skill") if topic else None
    return None


def _needs_skill_hint(required: str) -> str:
    if required == "fight":
        return "In a fight, pick what you're doing in the selector: Attack, Intimidation, Persuasion, Deception or Stealth."
    if required == "Attack":
        return "That's an attack. Pick Attack in the selector and go again."
    article = "an" if required in ("Investigation", "Insight", "Intimidation") else "a"
    return f"That's {article} {required} check. Pick it in the selector and go again."


def resolve_turn(state: dict, content, llm, kind: str, action_id=None, text=None, chosen_skill=None) -> dict:
    """Resolve one player action deterministically and build the narrator payload."""
    scene = content.scene(state["scene"])
    events = []

    if kind == "free":
        action = classify_free_action(state, content, llm, scene, (text or "").strip(), chosen_skill)
    else:
        action = find_action(state, content, action_id)
    if action is None:
        raise RuleError("That isn't available right now.")
    you_recorded = False

    # The player rolls the dice and names the skill. With no skill picked, anything
    # that would need a check is bounced back naming that skill, and nothing
    # happens until the player picks it and tries again.
    if not chosen_skill:
        required = action.pop("_needs_skill", None) or _required_skill(state, content, action)
        if required:
            return {
                "action": _public_action(action, text),
                "needs_skill": required,
                "hint": _needs_skill_hint(required),
                "roll": None,
                "enemy_turn": None,
                "seed": "",
                "events": [],
                "npc_lines": [],
                "narrate": False,
                "you_recorded": True,
            }

    state["turn"] += 1

    if action.get("kind") == "prop":
        # Free text the arbiter matched to a prop: the authored description, no narrator call.
        state["history"].append({"turn": state["turn"], "kind": "you", "text": text or action.get("label", ""), "roll": None})
        prop = resolve_prop(state, content, action["prop"])
        if prop.get("already"):
            state["history"].append({"turn": state["turn"], "kind": "prop", "text": prop["text"]})
        return {
            "action": _public_action(action, text),
            "roll": None,
            "enemy_turn": None,
            "seed": "",
            "events": prop["events"],
            "npc_lines": [],
            "narrate": False,
            "you_recorded": True,
        }

    if action.get("kind") == "topic":
        # Free text that the arbiter matched to a scripted topic: run the topic
        # (authored lines, its roll, its effects) and let the actor add a follow-up.
        if not you_recorded:
            state["history"].append({"turn": state["turn"], "kind": "you", "text": text or action.get("label", ""), "roll": None})
        topic = resolve_topic(state, content, action["topic_npc"], action["topic_id"], llm=llm, perform=True)
        return {
            "action": _public_action(action, text),
            "roll": topic.get("roll"),
            "enemy_turn": None,
            "seed": "",
            "events": topic.get("events", []),
            "npc_lines": topic.get("reaction", []),
            "topic_lines": topic.get("spoken", []),
            "narrate": False,
            "you_recorded": True,
        }

    if action.get("consumes"):
        consumed = action["consumes"]
        remove_item(state, consumed["item"], int(consumed.get("qty", 1)))

    roll = None
    enemy_result = None
    seed = ""
    action_kind = action.get("kind", "check")

    if action_kind == "event":
        seed = format_text(action.get("text", ""), state, content)
        events += apply_effects(state, content, action.get("apply", []))
    elif action_kind == "attack":
        if not state.get("combat"):
            raise RuleError("There's nothing to hit.")
        enemy = content.npc(state["combat"]["enemy"])
        roll = make_attack_roll(state, enemy, action.get("damage", "1d6+2"), _wants_advantage(state, action))
        if roll["hit"]:
            state["combat"]["hp"] = max(0, state["combat"]["hp"] - roll["damage"])
            events.append(f"{enemy['name']} takes {roll['damage']} damage ({state['combat']['hp']}/{state['combat']['max_hp']} HP)")
        outcome = pick_outcome(content, action, roll["tier"])
        seed = format_text(outcome.get("text", ""), state, content, enemy=enemy["name"])
        events += apply_effects(state, content, outcome.get("apply", []))
        if state["combat"]["hp"] <= 0:
            text_after, end_events = end_combat(state, content, "defeated")
            seed = f"{seed} {text_after}".strip()
            events += end_events
    elif action_kind == "none":
        seed = ""
    else:
        base_dc = effective_dc(state, action)
        roll = make_check(state, action["skill"], base_dc, _wants_advantage(state, action))
        outcome = pick_outcome(content, action, roll["tier"])
        seed = format_text(outcome.get("text", ""), state, content)
        events += apply_effects(state, content, outcome.get("apply", []))
        if state.get("combat"):
            enemy = content.npc(state["combat"]["enemy"])
            resolved = action.get("id") == "combat_intimidate" or action.get("treat_as") == "combat_intimidate"
            fleeing = action.get("id") == "combat_flee" or action.get("treat_as") == "combat_flee"
            if roll["tier"] in ("crit_success", "success", "partial") and resolved:
                text_after, end_events = end_combat(state, content, "yield")
                seed = f"{seed} {text_after}".strip()
                events += end_events
            elif roll["tier"] in ("crit_success", "success", "partial") and fleeing:
                destination = enemy["combat"].get("flee_to", "square")
                state["combat"] = None
                move_to(state, content, destination)
                events.append(f"You got away to {content.scene(destination)['name']}.")

    if roll and roll.get("goodwill"):
        events.append("Suspicion -1 (a Nat 20 buys goodwill)")

    if action.get("once_per_scene"):
        state["scene_uses"].append(f"{action['id']}:{state['scene']}")

    if state.get("combat") and state["combat"]["hp"] > 0:
        enemy_result = enemy_turn(state, content)
        if enemy_result["hit"]:
            events.append(f"{enemy_result['enemy']} hits you for {enemy_result['damage']} ({state['pc']['hp']}/{state['pc']['max_hp']} HP)")
        else:
            events.append(f"{enemy_result['enemy']} misses")
        if state["pc"]["hp"] <= 0:
            seed = f"{seed} {knocked_out(state, content)}".strip()
            events.append("You were knocked out and woke up in the Square.")
            enemy_result = None

    result = {
        "action": _public_action(action, text),
        "roll": roll,
        "enemy_turn": enemy_result,
        "seed": seed,
        "events": events,
        "npc_lines": [],
        "you_recorded": you_recorded,
    }
    result["moved_to"] = state["scene"] if state["scene"] != scene["id"] else None
    settings = getattr(llm, "settings", {}) if llm else {}
    # The NPCs who react are the ones who were present where the action happened,
    # even if the action moved the player elsewhere (fleeing, being knocked out).
    result["npc_lines"] = _actor_lines(state, content, llm, settings, result, scene)
    if action_kind == "none" and result["npc_lines"] and not state.get("combat"):
        # Conversation without a roll: the NPC's line is the whole reply, no narrator.
        result["narrate"] = False
        return result
    result["dialogue_policy"] = "actor" if getattr(llm, "actor_online", False) else "narrator"
    result["messages"] = prompts.narrator_messages(settings, state, content, content.scene(state["scene"]), result)
    return result


def post_turn(state: dict, content) -> list[str]:
    """Consequences that land after the narration: the Grinkle hearing."""
    events = []
    if state.get("phase") == "epilogue" or state.get("ending"):
        return events
    if state["suspicion"] >= 10 and not state.get("forced"):
        scene = content.scene(state["scene"])
        if state["scene"] != "square" and not scene.get("safe_from_hearing"):
            move_to(state, content, "square")
            events.append("The Cheer Patrol escorts you back to the Town Square.")
        if state["scene"] == "square":
            state["forced"] = "hearing"
            events.append("Grinkle hearing convened.")
    return events


def record_npc_lines(state: dict, content, lines: list[dict]) -> None:
    """Improvised NPC lines go into the log and into the actor's anti-repetition memory."""
    for line in lines or []:
        if line.get("npc") == "buddy":
            state["buddy_turn"] = state["turn"]
        speaker = content.npc(line["npc"])["name"] if line.get("npc") in content.npcs else line.get("npc", "")
        state["history"].append({"turn": state["turn"], "kind": "npc", "speaker": speaker, "npc": line.get("npc", ""), "text": line.get("text", ""),
                                 "lines": [{"text": line.get("text", ""), "action": line.get("action", "")}]})
        state["recent_npc_lines"].append(f"{line.get('npc')}: {line.get('text', '')}")
    del state["recent_npc_lines"][:-6]


def finish_turn(state: dict, content, result: dict, narration: str, source: str, window: int = 3) -> list[str]:
    if narration:
        state["history"].append({
            "turn": state["turn"],
            "kind": "narration",
            "text": narration,
            "action": result["action"].get("raw") or result["action"].get("label"),
            "roll": result["roll"],
            "enemy_turn": result["enemy_turn"],
            "source": source,
        })
        push_narration(state, narration, window)
    elif not result.get("you_recorded"):
        state["history"].append({"turn": state["turn"], "kind": "you", "text": result["action"].get("raw") or result["action"].get("label", ""), "roll": result.get("roll")})
    record_npc_lines(state, content, result.get("npc_lines"))
    for event in result["events"]:
        log(state, event)
    extra = post_turn(state, content)
    for event in extra:
        log(state, event)
    if result.get("moved_to") and state["scene"] == result["moved_to"]:
        arrival = content.scene(result["moved_to"])
        state["history"].append({
            "turn": state["turn"],
            "kind": "scene",
            "scene": arrival["name"],
            "text": arrival.get("intro", ""),
            "audio": f"scenes/{arrival['id']}",
        })
    if extra:
        scene = content.scene(state["scene"])
        text = scene.get("forced_texts", {}).get(state.get("forced"), " ".join(extra))
        state["history"].append({"turn": state["turn"], "kind": "system", "text": text})
    sync_act(state, content)
    return extra


# -------------------------------------------------------------------- talking

def _clammed(state: dict, npc: dict) -> bool:
    return bool(npc.get("clam", True)) and state["suspicion"] >= 6


def dialogue_options(state: dict, content, npc_id: str) -> dict:
    npc = content.npc(npc_id)
    clammed = _clammed(state, npc)
    topics = []
    if npc_id == "tilly":
        topics = [{"id": "talk", "label": "Listen", "skill": None}] if state.get("tilly_fresh", True) else []
    else:
        for topic in npc.get("topics", []):
            if topic.get("info") and clammed:
                continue
            if topic.get("once") and has_flag(state, topic["once"]):
                continue
            if not meets(state, topic.get("requires")) or (topic.get("hide_if") and meets(state, topic["hide_if"])):
                continue
            topics.append({
                "id": topic["id"],
                "label": topic["label"],
                "skill": (topic.get("roll") or {}).get("skill"),
            })
    return {
        "npc": {"id": npc_id, "name": npc["name"], "voice": npc.get("voice", "")},
        "topics": topics,
        "clammed": clammed,
        "clam_line": npc.get("clam_line") if clammed else None,
    }


def tilly_entry(state: dict, content) -> dict:
    chosen = None
    for entry in content.secrets.get("tilly_lines", []):
        if meets(state, entry.get("requires")):
            chosen = entry
    return chosen or {"lines": ["'Hi,' Tilly says, bored."]}


def _perform_topic(state: dict, content, llm, npc_id: str, topic_id: str, lines: list[str], roll) -> list[dict]:
    """The actor performs a topic's scripted lines: same facts, its own darker, funnier voice.

    Skipped when a pre-baked voice line exists for the topic, so the audio and
    the text on screen always agree. Empty when no actor is configured.
    """
    if llm is None or not getattr(llm, "actor_online", False):
        return []
    if audio.static_url(f"topics/{npc_id}/{topic_id}"):
        return []
    scene = content.scene(state["scene"])
    if npc_id not in _present_npcs(state, scene):
        return []
    topic_label = next((t.get("label", topic_id) for t in content.npc(npc_id).get("topics", []) if t.get("id") == topic_id), topic_id)
    result = {
        "action": {"id": f"topic:{npc_id}:{topic_id}", "label": f"{content.npc(npc_id)['name']}: {topic_label}", "skill": (roll or {}).get("skill"), "target": npc_id, "raw": None},
        "roll": roll,
        "enemy_turn": None,
        "seed": "\n".join(lines),
        "events": [],
        "npc_lines": [],
        "topic_performance": True,
        "dialogue_policy": "actor",
    }
    try:
        performed = llm.act(prompts.actor_messages(getattr(llm, "settings", {}), state, content, scene, result), [npc_id])
    except Exception:  # noqa: BLE001 - the scripted lines stand on their own when the actor fails
        return []
    spoken_text = "\n".join(line["text"] for line in performed)
    if performed and not _retains_facts("\n".join(lines), spoken_text, speaker=content.npc(npc_id)["name"]):
        gm_log.warning("Topic %s/%s performance dropped most facts; using the scripted lines.", npc_id, topic_id)
        return []
    return performed


def _retains_facts(script: str, performed: str, speaker: str = "") -> bool:
    """Cheap guard: a performance must keep most of the script's proper nouns and numbers."""
    tokens = {token.lower() for token in _KEY_TOKEN_RE.findall(script)} - {w.lower() for w in _KEY_STOPWORDS}
    tokens -= set(speaker.lower().split())
    if len(tokens) < 3:
        return True
    text = performed.lower()
    kept = sum(1 for token in tokens if token in text)
    return kept / len(tokens) >= 0.4


def resolve_topic(state: dict, content, npc_id: str, topic_id: str, llm=None, perform: bool = False) -> dict:
    if state.get("forced"):
        raise RuleError("Not now. The podium has the floor.")
    npc = content.npc(npc_id)
    if npc_id == "tilly":
        entry = tilly_entry(state, content)
        lines = entry["lines"]
        entries = content.secrets.get("tilly_lines", [])
        index = next((i for i, e in enumerate(entries) if e is entry), 0)
        events = apply_effects(state, content, entry.get("apply", []))
        state["tilly_spot"] = None
        state["tilly_fresh"] = False
        state["history"].append({"turn": state["turn"], "kind": "npc", "speaker": npc["name"], "npc": "tilly", "text": "\n".join(lines), "audio": f"tilly/line-{index}"})
        for event in events:
            log(state, event)
        return {"npc": npc["name"], "lines": lines, "roll": None, "events": events, "reaction": [],
                "spoken": [{"npc": npc_id, "name": npc["name"], "text": line} for line in lines]}

    topic = next((t for t in npc.get("topics", []) if t["id"] == topic_id), None)
    if topic is None or not meets(state, topic.get("requires")) or (topic.get("hide_if") and meets(state, topic["hide_if"])):
        raise RuleError("They have nothing to say about that.")
    if topic.get("once") and has_flag(state, topic["once"]):
        raise RuleError("Nothing more to add there.")
    if topic.get("info") and _clammed(state, npc):
        return {"npc": npc["name"], "lines": [npc.get("clam_line", "They have nothing to say.")], "roll": None, "events": [], "clammed": True}

    if topic.get("dynamic"):
        dynamic = buddy_lines(state, content, topic["dynamic"])
        lines = [format_text(line, state, content) for line in dynamic["lines"]]
        state["buddy_turn"] = state["turn"]
        state["history"].append({"turn": state["turn"], "kind": "npc", "speaker": npc["name"], "npc": npc_id, "text": "\n".join(lines), "audio": dynamic.get("audio")})
        return {"npc": npc["name"], "lines": lines, "roll": None, "events": [], "reaction": [],
                "spoken": [{"npc": npc_id, "name": npc["name"], "text": line} for line in lines]}

    roll = None
    key = None
    if topic.get("roll"):
        roll_spec = topic["roll"]
        base_dc = effective_dc(state, {**roll_spec, "dc_mod_if": topic.get("dc_mod_if", [])})
        roll = make_check(state, roll_spec["skill"], base_dc, _wants_advantage(state, topic))
        key = {"crit_success": "success", "success": "success", "partial": "partial", "fail": "fail", "crit_fail": "fail"}[roll["tier"]]

    if key:
        lines = topic.get(f"{key}_lines") or topic.get("lines")
        effects = topic.get(f"{key}_apply", [])
    else:
        lines = topic.get("lines", [])
        effects = topic.get("apply", [])
    if lines is None:
        lines = [content.fallbacks.get(roll["skill"], {}).get(roll["tier"], "They say nothing useful.")]
        effects = []
    state["turn"] += 1
    events = apply_effects(state, content, effects)
    if roll and roll.get("goodwill"):
        events.append("Suspicion -1 (a Nat 20 buys goodwill)")
    performed = _perform_topic(state, content, llm, npc_id, topic_id, lines, roll) if perform else []
    shown = [line["text"] for line in performed] if performed else lines
    shown_lines = [{"text": line["text"], "action": line.get("action", "")} for line in performed] if performed else None
    for line in performed:
        state["recent_npc_lines"].append(f"{line['npc']}: {line['text']}")
    del state["recent_npc_lines"][:-6]
    state["history"].append({
        "turn": state["turn"],
        "kind": "npc",
        "speaker": npc["name"],
        "npc": npc_id,
        "text": "\n".join(shown),
        "roll": roll,
        "audio": f"topics/{npc_id}/{topic_id}",
        "lines": shown_lines,
    })
    for event in events:
        log(state, event)
    extra = post_turn(state, content)
    sync_act(state, content)
    return {"npc": npc["name"], "lines": shown, "roll": roll, "events": events + extra, "reaction": [],
            "scripted": lines,
            "spoken": [{"npc": npc_id, "name": npc["name"], "text": line["text"], "action": line.get("action", "")} for line in (shown_lines or [{"text": t} for t in shown])]}


# ---------------------------------------------------------------------- items

def use_item(state: dict, content, item_id: str, use_id: str) -> dict:
    if not has_item(state, item_id):
        raise RuleError("You don't have that.")
    item = content.items[item_id]
    use = next((u for u in item.get("uses", []) if u["id"] == use_id), None)
    if use is None:
        raise RuleError("You can't use it that way.")
    if use.get("damage") and state.get("combat"):
        raise RuleError("Use the Throw action during a fight.")
    remove_item(state, item_id, 1)
    events = []
    if "heal" in use:
        heal = use["heal"]
        amount = dice.roll_expression(heal)["total"] if "d" in str(heal) else int(heal)
        before = state["pc"]["hp"]
        state["pc"]["hp"] = min(state["pc"]["max_hp"], before + amount)
        events.append(f"{item['name']}: +{state['pc']['hp'] - before} HP (now {state['pc']['hp']}/{state['pc']['max_hp']})")
        if item_id == "cookie":
            state["stats"]["cookies"] += 1
    if use.get("effect") == "advantage":
        state["advantage_next"] = True
        events.append("Advantage on your next check here")
    enemy_result = None
    if state.get("combat"):
        enemy_result = enemy_turn(state, content)
        events.append(
            f"{enemy_result['enemy']} hits you for {enemy_result['damage']}" if enemy_result["hit"] else f"{enemy_result['enemy']} misses"
        )
        if state["pc"]["hp"] <= 0:
            events.append(knocked_out(state, content))
            enemy_result = None
    state["turn"] += 1
    text = format_text(use.get("text", ""), state, content)
    state["history"].append({"turn": state["turn"], "kind": "system", "text": text, "enemy_turn": enemy_result})
    for event in events:
        log(state, event)
    extra = post_turn(state, content)
    sync_act(state, content)
    return {"text": text, "events": events + extra, "enemy_turn": enemy_result}


# ---------------------------------------------------------------------- props

def resolve_prop(state: dict, content, pin_id: str) -> dict:
    """Clickable scenery. May carry one-shot effects (the pepernoten bowl)."""
    scene = content.scene(state["scene"])
    prop = (scene.get("props") or {}).get(pin_id)
    if prop is None:
        raise RuleError("There's nothing there.")
    if state.get("forced"):
        raise RuleError("Not now.")
    once = prop.get("once")
    if once and has_flag(state, once):
        return {"text": prop.get("after", prop.get("text", "")), "events": [], "already": True}
    events = apply_effects(state, content, prop.get("apply", []))
    if once:
        set_flag(state, once)
    for event in events:
        log(state, event)
    state["history"].append({"turn": state["turn"], "kind": "prop", "text": prop.get("text", "")})
    return {"text": prop.get("text", ""), "events": events, "already": False}
