"""The swappable OpenAI-compatible clients.

Three roles, each with its own prompt and temperature and, optionally, model:

  narrator  warm and streaming. Writes the prose.
  arbiter   cold, JSON only. Classifies free text, judges difficulty, routes topics.
  actor     optional second model. Writes only the NPCs' spoken lines.

By default all three run on the narrator's model and endpoint. The arbiter can
name another model; the actor can name another model and another endpoint.
Any provider error degrades gracefully, so the game is always playable.
"""
import json
import logging
import re

try:
    from openai import OpenAI
except ImportError:  # offline mode still works without the package
    OpenAI = None

from . import prompts

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```[a-zA-Z]*|```")
NON_SPEAKING = {"dog"}
MAX_LINE_CHARS = 420
log = logging.getLogger("yule.gm")


def _parse_json(text: str):
    """First parseable JSON object or array in the reply.

    Reasoning models wrap the answer in <think> blocks or prose; the greedy
    regex used before grabbed from the first bracket to the last and failed.
    """
    cleaned = _FENCE_RE.sub("", _THINK_RE.sub("", text or ""))
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\{\[]", cleaned):
        try:
            value, _ = decoder.raw_decode(cleaned, match.start())
        except json.JSONDecodeError:
            continue
        if isinstance(value, (dict, list)):
            return value
    return None


def _raw(response) -> str:
    return (response.choices[0].message.content or "") if getattr(response, "choices", None) else ""


def _clean_lines(data, allowed: list[str]) -> list[dict]:
    """Keep up to three well-formed lines from NPCs that are actually present."""
    if isinstance(data, dict):
        data = data.get("lines", [])
    if not isinstance(data, list):
        return []
    lines = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        npc = str(entry.get("npc", "")).strip().lower()
        text = str(entry.get("text", "")).strip().strip('"').strip()
        action = " ".join(str(entry.get("action", "")).split())[:120]
        if npc in allowed and npc not in NON_SPEAKING and text:
            line = {"npc": npc, "text": text[:MAX_LINE_CHARS]}
            if action:
                line["action"] = action
            lines.append(line)
        if len(lines) == 3:
            break
    return lines


def _clean_verdict(data, topics: list[dict], actions: list[dict], props: list[dict]) -> dict | None:
    """Normalise the arbiter's reply; drop any topic, action or prop that isn't available."""
    if not isinstance(data, dict):
        return None
    verdict = dict(data)
    topic = verdict.get("topic")
    if isinstance(topic, dict) and any(t["npc"] == topic.get("npc") and t["id"] == topic.get("id") for t in topics):
        verdict["topic"] = {"npc": topic.get("npc"), "id": topic.get("id")}
    else:
        verdict["topic"] = None
    verdict["action"] = verdict.get("action") if verdict.get("action") in {a["id"] for a in actions} else None
    verdict["prop"] = verdict.get("prop") if verdict.get("prop") in {p["id"] for p in props} else None
    return verdict


class LLM:
    def __init__(self, settings: dict):
        self.settings = settings
        self.last_error = ""
        self._clients = {}
        self.reload(settings)

    def reload(self, settings: dict) -> None:
        self.settings = settings
        self._clients = {}

    def _client(self, base_url: str, api_key: str):
        if OpenAI is None or not api_key:
            return None
        cache_key = (base_url, api_key)
        if cache_key not in self._clients:
            self._clients[cache_key] = OpenAI(base_url=base_url or None, api_key=api_key)
        return self._clients[cache_key]

    def _role(self, role: str):
        """(client, model) for a role, or (None, None) when it isn't configured."""
        s = self.settings
        base_url, api_key, model = s.get("base_url"), s.get("api_key"), s.get("model")
        if role == "arbiter":
            model = s.get("arbiter_model") or model
        elif role == "actor":
            model = s.get("actor_model") or ""
            base_url = s.get("actor_base_url") or base_url
            api_key = s.get("actor_api_key") or api_key
        client = self._client(base_url, api_key)
        return (client, model) if client and model else (None, None)

    @property
    def online(self) -> bool:
        return self._role("narrator")[0] is not None

    @property
    def actor_online(self) -> bool:
        return self._role("actor")[0] is not None

    @property
    def arbiter_online(self) -> bool:
        return self._role("arbiter")[0] is not None

    def _json_attempts(self, json_mode: bool) -> list[dict]:
        return [{"response_format": {"type": "json_object"}}, {}] if json_mode else [{}]

    def classify(self, text: str, present: list[str], scene_name: str, content, topics: list[dict], actions: list[dict], props: list[dict], chosen_skill, suspicion: int):
        client, model = self._role("arbiter")
        if client is None or not text.strip():
            return None
        kwargs = {
            "model": model,
            "messages": prompts.arbiter_messages(text, present, scene_name, content, topics, actions, props, chosen_skill, suspicion),
            "temperature": float(self.settings["arbiter_temp"]),
            "max_tokens": int(self.settings["arbiter_max_tokens"]),
        }
        attempts = self._json_attempts(bool(self.settings.get("arbiter_json_mode")))
        for index, extra in enumerate(attempts):
            try:
                response = client.chat.completions.create(**kwargs, **extra)
                raw = _raw(response)
                verdict = _clean_verdict(_parse_json(raw), topics, actions, props)
                if verdict:
                    return verdict
            except Exception as exc:  # noqa: BLE001 - provider quirks fall through to the next attempt
                self.last_error = f"{exc.__class__.__name__}: {exc}"
                log.warning("Arbiter call failed (attempt %d/%d): %s", index + 1, len(attempts), self.last_error)
                if index == len(attempts) - 1:
                    break
        log.warning("Arbiter reply was not usable JSON: %r", raw[:200])
        return None

    def narrate(self, messages: list[dict]):
        """Yield narration chunks. Provider errors propagate; the server falls back."""
        client, model = self._role("narrator")
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=float(self.settings["narrator_temp"]),
            max_tokens=int(self.settings["narrator_max_tokens"]),
            presence_penalty=float(self.settings["presence_penalty"]),
            frequency_penalty=float(self.settings["frequency_penalty"]),
            stream=True,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def act(self, messages: list[dict], present: list[str]) -> list[dict]:
        """NPC actor: one to three spoken lines for the NPCs present. Empty on any failure."""
        client, model = self._role("actor")
        if client is None:
            return []
        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": float(self.settings["actor_temp"]),
            "max_tokens": int(self.settings["actor_max_tokens"]),
            "presence_penalty": float(self.settings["presence_penalty"]),
        }
        attempts = self._json_attempts(bool(self.settings.get("actor_json_mode")))
        for index, extra in enumerate(attempts):
            try:
                response = client.chat.completions.create(**kwargs, **extra)
                raw = _raw(response)
                data = _parse_json(raw)
                if data is not None:
                    lines = _clean_lines(data, present)
                    if not lines and isinstance(data, dict) and data.get("lines"):
                        log.warning("Actor lines rejected (speaker ids must be one of %s): %r", present, raw[:200])
                    return lines
                log.warning("Actor reply was not usable JSON: %r", raw[:200])
            except Exception as exc:  # noqa: BLE001 - the narrator voices NPCs when the actor fails
                self.last_error = f"{exc.__class__.__name__}: {exc}"
                log.warning("Actor call failed (attempt %d/%d): %s", index + 1, len(attempts), self.last_error)
                if index == len(attempts) - 1:
                    break
        return []
