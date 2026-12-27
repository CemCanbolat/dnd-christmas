"""Voice lines: a pre-baked audio lookup and a cache hook for live TTS later.

Nothing here calls a provider. Static lines ship as web/audio/<key>.mp3, where
<key> is attached to history entries by the engine:

    scenes/<background>            the scene's introduction narration
    topics/<npc>/<topic>           a topic's scripted lines
    buddy/hint-<n>, buddy/comment-<pool>-<n>, buddy/quip-<tier>-<n>
    tilly/line-<n>

Dynamic text (free-text narration, improvised NPC lines) can later be
synthesised once through synthesize() and cached at web/audio/tts/<hash>.mp3,
keyed by sha1(voice_id + text), so the same line is never paid for twice.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "web" / "audio"


def static_url(key):
    """URL of a pre-baked line, or None when that file hasn't been produced yet."""
    if not key:
        return None
    return f"/static/audio/{key}.mp3" if (AUDIO_DIR / f"{key}.mp3").exists() else None


def cache_key(text: str, voice_id: str) -> str:
    return hashlib.sha1(f"{voice_id}|{text}".encode("utf-8")).hexdigest()[:16]


def cached_tts_path(text: str, voice_id: str):
    tts_dir = Path(AUDIO_DIR) / "tts"
    path = tts_dir / f"{cache_key(text, voice_id)}.mp3"
    return path if path.exists() else None


def store_tts(text: str, voice_id: str, audio_bytes: bytes) -> Path:
    """Save a synthesised line so it is never requested twice."""
    tts_dir = Path(AUDIO_DIR) / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    path = tts_dir / f"{cache_key(text, voice_id)}.mp3"
    path.write_bytes(audio_bytes)
    return path


def synthesize(text: str, voice_id: str):
    """Hook for a live provider (ElevenLabs or similar). Returns audio bytes, or None."""
    return None
