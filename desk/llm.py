"""Thin LLM client (Anthropic Claude or Google Gemini) using only the standard library."""

import json
import logging
import os
import threading
import urllib.request

from .config import ANTHROPIC_MODEL, GEMINI_MODEL, LLM_TIMEOUT_S

log = logging.getLogger(__name__)

_lock = threading.Lock()
STATS = {"calls": 0, "failures": 0}


def available() -> bool:
    """Return True if an LLM API key is configured."""
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("GEMINI_API_KEY"))


def provider_name() -> str | None:
    """Return a display name for the configured LLM provider and model."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "Anthropic " + ANTHROPIC_MODEL
    if os.environ.get("GEMINI_API_KEY"):
        return "Google " + GEMINI_MODEL
    return None


def _post(url: str, body: dict, headers: dict[str, str], timeout: int) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def complete(prompt: str, max_tokens: int = 900, timeout: int = LLM_TIMEOUT_S, json_mode: bool = False) -> str | None:
    """One completion from whichever provider is configured; None if unavailable or on error."""
    if not available():
        return None
    with _lock:
        STATS["calls"] += 1
    try:
        if os.environ.get("ANTHROPIC_API_KEY"):
            d = _post(
                "https://api.anthropic.com/v1/messages",
                {"model": ANTHROPIC_MODEL, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]},
                {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                timeout,
            )
            return "".join(b.get("text", "") for b in d.get("content", []))
        model = GEMINI_MODEL
        generation: dict[str, object] = {"maxOutputTokens": max_tokens}
        if json_mode:
            generation["responseMimeType"] = "application/json"
        if model.startswith("gemini-2.5-flash"):
            generation["thinkingConfig"] = {"thinkingBudget": 0}  # no hidden reasoning tokens: faster, cheaper
        body: dict[str, object] = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": generation}
        d = _post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={os.environ['GEMINI_API_KEY']}",
            body,
            {},
            timeout,
        )
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    except Exception as exc:  # network/provider errors must never break a research run
        log.warning("LLM call failed: %s", exc)
        with _lock:
            STATS["failures"] += 1
        return None
