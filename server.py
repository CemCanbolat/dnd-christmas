"""The Yule Files: a mandatory-cheer holiday one-shot with an AI GM.

    uv run python server.py    (or: uv run uvicorn server:app --port 8000)
    cp .env.example .env       (fill in base URL, key, model, or use Settings)

Then open http://127.0.0.1:8000. With no API key the game runs on authored
outcome text only, which is a good way to test the engine for free.
"""
import json
import logging

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine import audio
from engine import content as content_module
from engine import llm as llm_module
from engine import rules, state as state_module
from engine import settings as settings_module
from engine import view

log = logging.getLogger("yule.gm")

ROOT = content_module.ROOT
WEB = ROOT / "web"

content = content_module.Content()
llm = llm_module.LLM(settings_module.load_settings())

app = FastAPI(title="The Yule Files")
app.mount("/static", StaticFiles(directory=str(WEB)), name="static")


@app.middleware("http")
async def always_revalidate_static(request, call_next):
    """Local dev: never let the browser serve a stale script, style or image."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/") or request.url.path.startswith("/api/audio/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class NewGameRequest(BaseModel):
    name: str = ""


class TurnRequest(BaseModel):
    kind: str = "action"
    action_id: str | None = None
    text: str | None = None
    skill: str | None = None


class MoveRequest(BaseModel):
    pin_id: str


class ItemRequest(BaseModel):
    item: str
    use: str


class SettingsRequest(BaseModel):
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    narrator_temp: float | None = None
    narrator_max_tokens: int | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    history_window: int | None = None
    arbiter_temp: float | None = None
    arbiter_max_tokens: int | None = None
    arbiter_json_mode: bool | None = None
    arbiter_model: str | None = None
    actor_model: str | None = None
    actor_base_url: str | None = None
    actor_api_key: str | None = None
    actor_temp: float | None = None
    actor_max_tokens: int | None = None
    actor_json_mode: bool | None = None
    tts_enabled: bool | None = None
    tts_provider: str | None = None
    elevenlabs_api_key: str | None = None
    elevenlabs_model: str | None = None
    tts_narrator_voice: str | None = None
    tts_npc_voices: str | None = None
    tts_max_chars: int | None = None
    tts_timeout: int | None = None
    tts_stability: float | None = None
    tts_similarity: float | None = None
    forget_api_key: bool = False
    forget_actor_api_key: bool = False
    forget_elevenlabs_api_key: bool = False


def _load_or_404() -> dict:
    state = state_module.load_game()
    if state is None:
        raise HTTPException(status_code=404, detail="No audit in progress.")
    return state


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _record_scene_arrival(state: dict, result: dict) -> None:
    if result.get("text"):
        state["history"].append({
            "turn": state["turn"],
            "kind": "scene",
            "scene": content.scene(state["scene"])["name"],
            "text": result["text"],
            "audio": f"scenes/{state['scene']}" + ("" if result.get("first", True) else "-return"),
        })
    for event in result.get("events", []):
        state_module.log(state, event)
    for event in rules.post_turn(state, content):
        state_module.log(state, event)
    if state.get("forced"):
        scene = content.scene(state["scene"])
        state["history"].append({
            "turn": state["turn"],
            "kind": "system",
            "text": scene.get("forced_texts", {}).get(state["forced"], "Something official happens."),
        })
    rules.sync_act(state, content)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/bootstrap")
def bootstrap():
    settings = llm.settings
    return {
        "has_save": state_module.load_game() is not None,
        "online": llm.online,
        "tts_enabled": bool(settings.get("tts_enabled")),
        "actor_online": llm.actor_online,
        "actor_model": settings.get("actor_model"),
        "model": settings.get("model"),
        "base_url": settings.get("base_url"),
        "settings": settings_module.public_settings(settings),
        "last_error": llm.last_error,
    }


@app.post("/api/new")
def new_game(req: NewGameRequest):
    state = state_module.new_game(content, req.name)
    info = rules.move_to(state, content, state["scene"])
    _record_scene_arrival(state, rules._arrival(state, content, info))
    state_module.save_game(state)
    return {"view": view.build_view(state, content, llm.settings)}


@app.get("/api/state")
def get_state():
    state = _load_or_404()
    return {"view": view.build_view(state, content, llm.settings)}


@app.post("/api/move")
def move(req: MoveRequest):
    state = _load_or_404()
    try:
        result = rules.try_move(state, content, req.pin_id)
    except rules.RuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if result.get("ok"):
        _record_scene_arrival(state, result)
        state_module.save_game(state)
    return {
        "ok": result.get("ok", False),
        "reason": result.get("reason"),
        "text": result.get("text"),
        "first": result.get("first"),
        "view": view.build_view(state, content, llm.settings),
    }


@app.get("/api/dialogue")
def dialogue(npc: str, topic: str | None = None):
    state = _load_or_404()
    current = view.build_view(state, content, llm.settings)
    if not any(pin.get("npc") == npc for pin in current["scene"]["pins"]):
        raise HTTPException(status_code=400, detail="Nobody by that description is here.")
    if topic is None:
        options = rules.dialogue_options(state, content, npc)
        for entry in options["topics"]:
            entry["audio_url"] = audio.static_url(f"topics/{npc}/{entry['id']}")
        return options
    try:
        result = rules.resolve_topic(state, content, npc, topic, llm=llm, perform=True)
    except rules.RuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    state_module.save_game(state)
    result["view"] = view.build_view(state, content, llm.settings)
    result["options"] = rules.dialogue_options(state, content, npc)
    for entry in result["options"]["topics"]:
        entry["audio_url"] = audio.static_url(f"topics/{npc}/{entry['id']}")
    return result


@app.get("/api/audio/text")
def audio_text(text: str, voice: str = "narrator"):
    """A cached voice line for dynamic text. 404 until a TTS provider is wired in."""
    path = audio.cached_tts_path(text, voice)
    if path is None and llm.settings.get("tts_enabled"):
        data = audio.synthesize(text, voice, llm.settings)
        if data:
            path = audio.store_tts(text, voice, data)
    if path is None:
        raise HTTPException(status_code=404, detail="No voice line cached.")
    return FileResponse(path, media_type="audio/mpeg")

@app.get("/api/prop")
def prop(pin: str):
    state = _load_or_404()
    try:
        result = rules.resolve_prop(state, content, pin)
    except rules.RuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    state_module.save_game(state)
    result["view"] = view.build_view(state, content, llm.settings)
    return result


@app.post("/api/item")
def use_item(req: ItemRequest):
    state = _load_or_404()
    try:
        result = rules.use_item(state, content, req.item, req.use)
    except rules.RuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    state_module.save_game(state)
    result["view"] = view.build_view(state, content, llm.settings)
    return result


@app.post("/api/turn")
def turn(req: TurnRequest):
    state = _load_or_404()
    if req.kind == "free" and not (req.text or "").strip():
        raise HTTPException(status_code=400, detail="Type something first.")
    try:
        result = rules.resolve_turn(state, content, llm, req.kind, req.action_id, req.text, chosen_skill=req.skill)
    except rules.RuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    window = int(llm.settings.get("history_window", 3) or 3)

    def stream():
        if result.get("needs_skill"):
            # Nothing happened and nothing was saved: the player names the skill first.
            yield _sse("notice", {"message": result["hint"], "skill": result["needs_skill"], "text": req.text or ""})
            yield _sse("done", {"view": view.build_view(state, content, llm.settings), "source": "none", "events": []})
            return
        yield _sse("roll", {
            "action": result["action"],
            "roll": result["roll"],
            "enemy_turn": result["enemy_turn"],
            "events": result["events"],
        })
        if result.get("narrate") is False:
            # Free text routed to a scripted topic: authored lines, the roll, an
            # optional actor follow-up, and no narrator call.
            if result.get("topic_lines"):
                yield _sse("topic", {"lines": result["topic_lines"]})
            if result.get("npc_lines"):
                yield _sse("lines", {"lines": [
                    {"npc": line["npc"], "name": content.npc(line["npc"])["name"], "text": line["text"], "action": line.get("action", "")}
                    for line in result["npc_lines"]
                ]})
            events = rules.finish_turn(state, content, result, "", "topic" if result.get("topic_lines") else "actor", window)
            state_module.save_game(state)
            yield _sse("done", {"view": view.build_view(state, content, llm.settings), "source": "topic" if result.get("topic_lines") else "actor", "events": events})
            return
        if result.get("npc_lines"):
            yield _sse("lines", {"lines": [
                {"npc": line["npc"], "name": content.npc(line["npc"])["name"], "text": line["text"], "action": line.get("action", "")}
                for line in result["npc_lines"]
            ]})
        narration = ""
        source = "offline"
        if llm.online:
            try:
                for chunk in llm.narrate(result["messages"]):
                    narration += chunk
                    yield _sse("delta", {"text": chunk})
                source = "llm"
            except Exception as exc:  # noqa: BLE001 - fall back to authored text
                llm.last_error = f"{exc.__class__.__name__}: {exc}"
                log.warning("Narrator call failed: %s", llm.last_error)
                reason = " ".join(str(exc).split())[:160] or exc.__class__.__name__
                yield _sse("reset", {})
                yield _sse("warning", {"message": f"GM call failed: {reason}. Using the authored text instead."})
                narration = ""
        if not narration.strip():
            narration = result["seed"] or "Nothing happens. The town watches you not do it."
            yield _sse("delta", {"text": narration})
        events = rules.finish_turn(state, content, result, narration.strip(), source, window)
        state_module.save_game(state)
        yield _sse("done", {"view": view.build_view(state, content, llm.settings), "source": source, "events": events})

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/settings")
def get_settings():
    return settings_module.public_settings(llm.settings)


@app.post("/api/settings")
def update_settings(req: SettingsRequest):
    settings = settings_module.save_settings(req.model_dump())
    llm.reload(settings)
    return {"settings": settings_module.public_settings(settings), "online": llm.online, "actor_online": llm.actor_online}


if __name__ == "__main__":
    # Dev server with auto-reload: restarts when Python or game content changes.
    # saves/ is excluded because it is written after every turn.
    uvicorn.run(
        "server:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_dirs=[str(ROOT)],
        reload_includes=["*.py", "*.json"],
        reload_excludes=["saves/*.json"],
    )
