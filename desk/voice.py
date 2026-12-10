"""ElevenLabs text-to-speech for the plain-language explanation (English, Tamil, Hindi; others use browser speech).

The API key stays server-side (ELEVENLABS_API_KEY env var); the browser never sees it.
"""

import json
import logging
import os
import re
import urllib.error
import urllib.request

from .config import ELEVENLABS_MODEL, ELEVENLABS_VOICE_ID
from .languages import ELEVENLABS_LANGS

log = logging.getLogger(__name__)


def tts(text: str, language: str = "en") -> tuple[bytes | None, str | None]:
    """Return (mp3 bytes, None) or (None, error message); citation IDs are removed before speaking."""
    if language not in ELEVENLABS_LANGS:
        return None, f"No ElevenLabs voice for language '{language}'"
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return None, "ELEVENLABS_API_KEY not set"
    voice, model = ELEVENLABS_VOICE_ID, ELEVENLABS_MODEL  # multilingual v2 supports English, Hindi, Tamil
    clean = re.sub(r"\[[^\]]+\]", "", text)  # drop citation IDs before speaking
    clean = re.sub(r"\s+", " ", clean).strip()[:1500]  # cap length to control cost
    body = {"text": clean, "model_id": model, "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
        data=json.dumps(body).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read(), None
    except urllib.error.HTTPError as e:
        log.warning("ElevenLabs HTTP %s", e.code)
        return None, f"ElevenLabs error {e.code}: {e.read()[:200].decode(errors='ignore')}"
    except Exception as e:  # network errors fall back to browser speech on the client
        log.warning("ElevenLabs request failed: %s", e)
        return None, f"ElevenLabs request failed: {e}"
