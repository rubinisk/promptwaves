"""Supported explanation languages: one table used by validation, the LLM prompts and the voice."""

# code -> language name as given to the LLM ("Write in simple <name>")
LANGUAGES: dict[str, str] = {
    "en": "English",
    "ta": "Tamil",
    "hi": "Hindi",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "bn": "Bengali",
    "mr": "Marathi",
}

# Languages ElevenLabs eleven_multilingual_v2 speaks; the rest fall back to browser speech.
ELEVENLABS_LANGS = frozenset({"en", "ta", "hi"})


def llm_name(code: str) -> str:
    """Return the prompt phrase for a language code, defaulting to English."""
    return f"simple {LANGUAGES.get(code, 'English')}"
