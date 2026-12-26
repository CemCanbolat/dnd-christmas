"""Runtime settings.

Defaults come from DEFAULTS, then .env overrides them, then saves/settings.json
(written by the in-game settings modal) overrides everything. The API key never
leaves the server; the client only ever sees a masked copy.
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
    "narrator_max_tokens": 120,
    "presence_penalty": 0.6,
    "frequency_penalty": 0.3,
    "history_window": 3,
    "arbiter_temp": 0.2,
    "arbiter_max_tokens": 60,
    "arbiter_json_mode": True,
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
    "arbiter_temp": "ARBITER_TEMP",
    "arbiter_max_tokens": "ARBITER_MAX_TOKENS",
    "arbiter_json_mode": "ARBITER_JSON_MODE",
}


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
            if key == "api_key" and str(payload[key]).strip() == "":
                # An empty key in the modal means "clear the stored key".
                stored.pop(key, None)
                continue
            stored[key] = _coerce(DEFAULTS[key], payload[key])
    SETTINGS_FILE.write_text(json.dumps(stored, indent=2), encoding="utf-8")
    return load_settings()


def public_settings(settings: dict) -> dict:
    """What the browser is allowed to see."""
    key = settings.get("api_key") or ""
    return {
        **{k: v for k, v in settings.items() if k != "api_key"},
        "api_key_set": bool(key),
        "api_key_masked": (key[:3] + "…" + key[-3:]) if len(key) > 8 else ("•" * len(key) if key else ""),
    }
