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
    "arbiter_max_tokens": 200,
    "arbiter_json_mode": True,
    "actor_model": "",
    "actor_base_url": "",
    "actor_api_key": "",
    "actor_temp": 0.9,
    "actor_max_tokens": 250,
    "actor_json_mode": True,
    "tts_enabled": False,
    "tts_provider": "elevenlabs",
    "elevenlabs_api_key": "",
    "elevenlabs_model": "eleven_flash_v2_5",
    # ElevenLabs voice ids chosen for the cast. Override in .env or Settings.
    "tts_narrator_voice": "F6svkGMUN9RE0a49zPkR",
    "tts_npc_voices": {
        "mayor": "3pjR17IzULrAbh8FLK4Q",
        "vex": "h9TnEHEc55O7RAqxvOXj",
        "hilda": "TdPhv92lJ3iKxU8DNqvS",
        "brad": "NL9cMScrrrzQ7ucL5909",
        "buddy": "0bOMzdQDvsUY49hhITh1",
        "tilly": "9zbGZpCfutVvElNWLgh7",
        "nick": "tq158jOUSayl0fSS2R5K",
        "pip": "cn1RM4m4yF68p63glWOz",
        "prancer": "Vep3bcB7LhKa3wfjMiI6",
        "patrol": "pNInz6obpgDQGcFmaJgB",
        "gerald": "p1l8Rn1KTgx7aAAVtpHi",
    },
    "tts_max_chars": 400,
    "tts_timeout": 40,
    "tts_stability": 0.5,
    "tts_similarity": 0.75,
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
    "tts_provider": "TTS_PROVIDER",
    "elevenlabs_api_key": "ELEVENLABS_API_KEY",
    "elevenlabs_model": "ELEVENLABS_MODEL",
    "tts_narrator_voice": "TTS_NARRATOR_VOICE",
    "tts_npc_voices": "TTS_NPC_VOICES",
    "tts_max_chars": "TTS_MAX_CHARS",
    "tts_timeout": "TTS_TIMEOUT",
    "tts_stability": "TTS_STABILITY",
    "tts_similarity": "TTS_SIMILARITY",
}

_KEYS = ("api_key", "actor_api_key", "elevenlabs_api_key")


def _coerce(default, raw):
    if isinstance(default, bool):
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if isinstance(default, int):
        return int(float(raw))
    if isinstance(default, float):
        return float(raw)
    if isinstance(default, dict):
        return _coerce_voices(raw)
    return str(raw).strip()


def _coerce_voices(raw) -> dict:
    """NPC voice map: a JSON object, or 'vex=id, brad=id'."""
    if isinstance(raw, dict):
        return {str(k).strip(): str(v).strip() for k, v in raw.items() if str(v).strip()}
    text = str(raw).strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return {str(k).strip(): str(v).strip() for k, v in data.items() if str(v).strip()}
    except ValueError:
        pass
    voices = {}
    for pair in text.split(","):
        if "=" in pair:
            npc, voice = pair.split("=", 1)
            voices[npc.strip()] = voice.strip()
    return voices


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
    # An empty voice map (a saved "{}" from the modal, or a blank .env) means
    # "use the built-in voices", not "every NPC on the narrator's voice".
    if not settings["tts_npc_voices"]:
        settings["tts_npc_voices"] = dict(DEFAULTS["tts_npc_voices"])
    return settings


def save_settings(payload: dict) -> dict:
    SAVE_DIR.mkdir(exist_ok=True)
    stored = {}
    if SETTINGS_FILE.exists():
        stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    for key in DEFAULTS:
        if key in _KEYS:
            # Keys are never sent back to the browser, so the modal shows them
            # blank. A blank keeps the stored key; "forget_<key>" removes it.
            value = str(payload.get(key) or "").strip()
            if payload.get(f"forget_{key}"):
                stored.pop(key, None)
            elif value:
                stored[key] = value
            continue
        if key in payload and payload[key] is not None:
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
        "elevenlabs_api_key_set": bool(settings.get("elevenlabs_api_key")),
        "elevenlabs_api_key_masked": _mask(settings.get("elevenlabs_api_key") or ""),
    }
