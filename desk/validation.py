"""Strict validation of every API request: types, sizes and allowed values. Anything else is a 400."""

import re

from . import config
from .languages import LANGUAGES

TICKER_RE = re.compile(r"^\^?[A-Z0-9&\-]{1,20}(\.(NS|BO))?$")
LANGS = set(LANGUAGES)
MODES = {"analyze", "selftest", "ask"}


class ValidationError(ValueError):
    """Raised for a malformed request; the message is safe to show to the client."""


def _str(value: object, name: str, max_len: int, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"'{name}' must be a string")
    if len(value) > max_len:
        raise ValidationError(f"'{name}' is too long (max {max_len} characters)")
    if required and not value.strip():
        raise ValidationError(f"'{name}' is required")
    return value


def tickers(value: object) -> list[str]:
    """Validate and normalise the ticker list."""
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 20:
        raise ValidationError("'tickers' must be a list of up to 20 strings")
    out = []
    for t in value:
        t = _str(t, "ticker", 25).strip().upper()
        if not t:
            continue
        if not TICKER_RE.match(t):
            raise ValidationError(f"Invalid ticker: {t[:25]!r}")
        out.append(t)
    return out[: config.MAX_TICKERS]


def feed(value: object) -> list[dict]:
    """Validate injected news items and uploaded documents."""
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > config.MAX_FEED_ITEMS:
        raise ValidationError(f"'injected' must be a list of up to {config.MAX_FEED_ITEMS} items")
    out = []
    for it in value:
        if not isinstance(it, dict):
            raise ValidationError("each feed item must be an object")
        item: dict[str, str | list[str]] = {
            "ticker": _str(it.get("ticker", "ALL"), "ticker", 25) or "ALL",
            "source": _str(it.get("source", "unknown"), "source", 120) or "unknown",
            "url": _str(it.get("url", ""), "url", 400),
        }
        pages = it.get("pages")
        if pages is not None:
            if not isinstance(pages, list) or not pages or len(pages) > config.MAX_PAGES:
                raise ValidationError(f"'pages' must be a list of 1-{config.MAX_PAGES} strings")
            item["pages"] = [_str(p, "page", config.MAX_PAGE_CHARS) for p in pages]
        else:
            item["text"] = _str(it.get("text"), "text", config.MAX_ITEM_CHARS, required=True)
        out.append(item)
    return out


def request(body: object) -> dict:
    """Normalise a POST body for /api/analyze."""
    if not isinstance(body, dict):
        raise ValidationError("request body must be a JSON object")
    mode = body.get("mode") or "analyze"
    if mode not in MODES:
        raise ValidationError(f"unknown mode {str(mode)[:20]!r}")
    lang = body.get("language") or "en"
    if lang not in LANGS:
        raise ValidationError(f"'language' must be one of {', '.join(LANGUAGES)}")
    req = {"mode": mode, "language": lang, "tickers": tickers(body.get("tickers"))}
    if mode == "analyze":
        req["injected"] = feed(body.get("injected"))
    elif mode == "ask":
        req["question"] = _str(body.get("question"), "question", config.MAX_QUESTION_CHARS, required=True)
        ctx = body.get("context") or {}
        if not isinstance(ctx, dict):
            raise ValidationError("'context' must be an object")
        req["context"] = ctx
    return req
