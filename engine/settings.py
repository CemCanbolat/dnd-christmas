"""Runtime settings.

Defaults come from DEFAULTS, then .env overrides them, then saves/settings.json
(written by the in-game settings modal) overrides everything. API keys never
leave the server; the client only ever sees masked copies.
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SAVE_DIR = ROOT / "saves"
SETTINGS_FILE = SAVE_DIR / "settings.json"

DEFAULTS = {
    "base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "",
    "narrator_temp": 0.85,
    "narrator_max_tokens": 170,
    "presence_penalty": 0.6,
    "frequency_penalty": 0.3,
    "history_window": 3,
    "arbiter_model": "",
    "arbiter_temp": 0.2,
    "arbiter_max_tokens": 90,
    "arbiter_json_mode": True,
    "actor_model": "",
    "actor_base_url": "",
    "actor_api_key": "",
    "actor_temp": 0.9,
    "actor_max_tokens": 250,
    "actor_json_mode": True,
    "tts_enabled": False,
}

_ENV_KEYS = {
    "base_url": "LLM_BASE_URL",
    "api_key": "LLM_API_KEY",
    "model": "LLM_MODEL",
    "narrator_temp": "NARRATOR_TEMP",
    "narrator_max_tokens": "NARRATOR_MAX_TOKENS",
    "presence_penalty": "PRESENCE_PENALTY",
    "frequency_penalty": "FREQUENCY_PENALTY",
    "history_window": "HISTORY_WINDOW",
    "arbiter_model": "ARBITER_MODEL",
    "arbiter_temp": "ARBITER_TEMP",
    "arbiter_max_tokens": "ARBITER_MAX_TOKENS",
    "arbiter_json_mode": "ARBITER_JSON_MODE",
    "actor_model": "ACTOR_MODEL",
    "actor_base_url": "ACTOR_BASE_URL",
    "actor_api_key": "ACTOR_API_KEY",
    "actor_temp": "ACTOR_TEMP",
    "actor_max_tokens": "ACTOR_MAX_TOKENS",
    "actor_json_mode": "ACTOR_JSON_MODE",
    "tts_enabled": "TTS_ENABLED",
}

_KEYS = ("api_key", "actor_api_key")


def _coerce(default, raw):
    if isinstance(default, bool):
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if isinstance(default, int):
        return int(float(raw))
    if isinstance(default, float):
        return float(raw)
    return str(raw).strip()


def load_settings() -> dict:
    load_dotenv(ROOT / ".env")
    settings = dict(DEFAULTS)
    for key, env_name in _ENV_KEYS.items():
        raw = os.environ.get(env_name)
        if raw not in (None, ""):
            settings[key] = _coerce(DEFAULTS[key], raw)
    if SETTINGS_FILE.exists():
        stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        for key in DEFAULTS:
            if stored.get(key) not in (None, ""):
                settings[key] = _coerce(DEFAULTS[key], stored[key])
    return settings


def save_settings(payload: dict) -> dict:
    SAVE_DIR.mkdir(exist_ok=True)
    stored = {}
    if SETTINGS_FILE.exists():
        stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    for key in DEFAULTS:
        if key in payload and payload[key] is not None:
            if key in _KEYS and str(payload[key]).strip() == "":
                # An empty key in the modal means "clear the stored key".
                stored.pop(key, None)
                continue
            stored[key] = _coerce(DEFAULTS[key], payload[key])
    SETTINGS_FILE.write_text(json.dumps(stored, indent=2), encoding="utf-8")
    return load_settings()


def _mask(key: str) -> str:
    return (key[:3] + "…" + key[-3:]) if len(key) > 8 else ("•" * len(key) if key else "")


def public_settings(settings: dict) -> dict:
    """What the browser is allowed to see."""
    return {
        **{k: v for k, v in settings.items() if k not in _KEYS},
        "api_key_set": bool(settings.get("api_key")),
        "api_key_masked": _mask(settings.get("api_key") or ""),
        "actor_api_key_set": bool(settings.get("actor_api_key")),
        "actor_api_key_masked": _mask(settings.get("actor_api_key") or ""),
    }
