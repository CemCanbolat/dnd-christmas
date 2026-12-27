"""Voice lines: pre-baked audio, a live TTS provider (ElevenLabs), and a cache.

Fallback chain for any spoken line, strongest first:
  1. a pre-baked file at web/audio/<key>.mp3 (scenes/<bg>, topics/<npc>/<topic>,
     buddy/..., tilly/line-<n>); the engine attaches the key to history entries
  2. a previously synthesised line cached at web/audio/tts/<sha1(voice|text)>.mp3
  3. a live call to the provider, only when TTS_ENABLED and a voice are set
  4. silence
Nothing here ever blocks the game: the client asks /api/audio/text after the
text is already on screen, and a failure is logged and swallowed.
"""
import hashlib
import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "web" / "audio"
ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/"
log = logging.getLogger("yule.gm")


def static_url(key):
    """URL of a pre-baked line, or None when that file hasn't been produced yet."""
    if not key:
        return None
    return f"/static/audio/{key}.mp3" if (Path(AUDIO_DIR) / f"{key}.mp3").exists() else None


def cache_key(text: str, voice_id: str) -> str:
    return hashlib.sha1(f"{voice_id}|{text}".encode("utf-8")).hexdigest()[:16]


def cached_tts_path(text: str, voice_id: str):
    path = Path(AUDIO_DIR) / "tts" / f"{cache_key(text, voice_id)}.mp3"
    return path if path.exists() else None


def store_tts(text: str, voice_id: str, audio_bytes: bytes) -> Path:
    """Save a synthesised line so it is never requested twice."""
    tts_dir = Path(AUDIO_DIR) / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    path = tts_dir / f"{cache_key(text, voice_id)}.mp3"
    path.write_bytes(audio_bytes)
    return path


def voice_for(kind: str, npc_id: str, settings: dict) -> str:
    """The voice id a line should be spoken with. Empty means 'do not speak'."""
    narrator = (settings.get("tts_narrator_voice") or "").strip()
    if kind == "npc" and npc_id:
        voices = settings.get("tts_npc_voices") or {}
        return (voices.get(npc_id) or narrator).strip()
    return narrator


def speakable(entry: dict, settings: dict):
    """What the client should ask TTS for, given a history entry. None = silent."""
    if not settings.get("tts_enabled"):
        return None
    kind = entry.get("kind")
    if kind not in ("narration", "npc", "scene"):
        return None
    text = (entry.get("text") or "").strip()
    # Scene introductions are the one long-form line worth hearing; give them room.
    limit = int(settings.get("tts_max_chars", 400) or 400) * (3 if kind == "scene" else 1)
    if not text or len(text) > limit:
        return None
    voice = voice_for(kind, entry.get("npc", ""), settings)
    if not voice:
        return None
    return {"text": text, "voice": voice}


def _elevenlabs(text: str, voice_id: str, settings: dict):
    body = json.dumps({
        "text": text,
        "model_id": settings.get("elevenlabs_model") or "eleven_flash_v2_5",
        "voice_settings": {
            "stability": float(settings.get("tts_stability", 0.5)),
            "similarity_boost": float(settings.get("tts_similarity", 0.75)),
        },
    }).encode("utf-8")
    request = urllib.request.Request(
        ELEVENLABS_URL + voice_id,
        data=body,
        method="POST",
        headers={"xi-api-key": settings.get("elevenlabs_api_key", ""), "Content-Type": "application/json", "Accept": "audio/mpeg"},
    )
    timeout = float(settings.get("tts_timeout", 40) or 40)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:200]
        log.warning("ElevenLabs HTTP %s: %s", exc.code, detail)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        log.warning("ElevenLabs unreachable: %s", exc)
    return None


def synthesize(text: str, voice_id: str, settings: dict):
    """Live provider dispatch. Returns audio bytes, or None to stay silent."""
    if not settings.get("tts_enabled") or not voice_id or not text.strip():
        return None
    provider = (settings.get("tts_provider") or "elevenlabs").lower()
    if provider == "elevenlabs" and settings.get("elevenlabs_api_key"):
        return _elevenlabs(text, voice_id, settings)
    log.warning("TTS enabled but no provider credentials for %r.", provider)
    return None
