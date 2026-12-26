"""The swappable OpenAI-compatible client.

Two calls: a cold arbiter (JSON classification of free text) and a warm
streaming narrator. Any provider error degrades to the authored outcome text,
so the game is always playable.
"""
import json
import re

try:
    from openai import OpenAI
except ImportError:  # offline mode still works without the package
    OpenAI = None

from . import prompts

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_json(text: str):
    match = _JSON_RE.search(text or "")
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


class LLM:
    def __init__(self, settings: dict):
        self.settings = settings
        self.client = None
        self.last_error = ""
        self.reload(settings)

    def reload(self, settings: dict) -> None:
        self.settings = settings
        if OpenAI is not None and settings.get("api_key") and settings.get("model"):
            self.client = OpenAI(base_url=settings.get("base_url") or None, api_key=settings["api_key"])
        else:
            self.client = None

    @property
    def online(self) -> bool:
        return self.client is not None

    def classify(self, text: str, present: list[str], scene_name: str, content):
        if not self.online or not text.strip():
            return None
        kwargs = {
            "model": self.settings["model"],
            "messages": prompts.arbiter_messages(text, present, scene_name, content),
            "temperature": float(self.settings["arbiter_temp"]),
            "max_tokens": int(self.settings["arbiter_max_tokens"]),
        }
        attempts = [{"response_format": {"type": "json_object"}}, {}] if self.settings.get("arbiter_json_mode") else [{}]
        for index, extra in enumerate(attempts):
            try:
                response = self.client.chat.completions.create(**kwargs, **extra)
                verdict = _parse_json(response.choices[0].message.content or "")
                if verdict:
                    return verdict
            except Exception as exc:  # noqa: BLE001 - provider quirks fall through to the next attempt
                self.last_error = f"{exc.__class__.__name__}: {exc}"
                if index == len(attempts) - 1:
                    break
        return None

    def narrate(self, messages: list[dict]):
        """Yield narration chunks. Provider errors propagate; the server falls back."""
        stream = self.client.chat.completions.create(
            model=self.settings["model"],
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
