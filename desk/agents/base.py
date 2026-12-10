"""Shared building blocks for all agents: the claim constructor, headline polarity and helpers."""

import re
from collections.abc import Callable

from ..data import Document
from ..models import Claim
from ..text import count_terms

POSITIVE_TERMS = (
    "beats estimate", "beat estimate", "record", "surge", "soar", "jump", "rall", "upgrade", "raises target",
    "order win", "bags order", "wins order", "bags contract", "profit rises", "profit up", "profit jumps",
    "revenue growth", "strong", "outperform", "buyback", "dividend", "expansion", "approval", "acquire",
    "partnership", "rate cut", "margin expansion", "all-time high", "52-week high", "gains", "climbs", "upbeat",
)  # fmt: skip
NEGATIVE_TERMS = (
    "miss", "decline", "falls", "fall ", "slump", "plunge", "tumble", "downgrade", "cuts target", "loss", "probe",
    "penalty", "fine", "rate hike", "weak", "cuts guidance", "concern", "slowdown", "drops", "sell-off", "52-week low",
    "lawsuit", "resign", "fraud", "default", "raid", "ban", "slips", "sinks", "crash", "worries",
)  # fmt: skip

NEWS_KINDS = ("news", "injected")


def polarity(text: str) -> int:
    """Return positive minus negative keyword hits, ignoring negated terms ("did not jump", "denies fraud")."""
    return count_terms(text, POSITIVE_TERMS) - count_terms(text, NEGATIVE_TERMS)


def claim(agent: str, stance: int, weight: float, text: str, doc: Document | None, quote: str) -> Claim:
    """Build one cited argument (stance +1 bullish, -1 bearish, 0 neutral note)."""
    return {
        "agent": agent,
        "stance": stance,
        "weight": round(weight, 2),
        "text": text,
        "doc_id": doc.doc_id if doc else None,
        "quote": quote,
        "credibility": round(doc.credibility, 2) if doc else 1.0,
        "source": doc.source if doc else "",
        "url": doc.url if doc else "",
    }


def price_doc(docs: list[Document]) -> Document | None:
    """Return the price-history document, if the evidence includes one."""
    return next((d for d in docs if d.kind == "price"), None)


def sentences(text: str) -> list[str]:
    """Split text into sentences; each returned sentence is an exact substring of the input."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def news_claims(
    agent: str, docs: list[Document], sign: int, exclude: Callable[[str], object] | None = None
) -> list[Claim]:
    """Turn headlines whose polarity matches `sign` into claims quoting the headline."""
    label = "Positive" if sign > 0 else "Negative"
    out = []
    for d in docs:
        pol = polarity(d.text)
        if d.kind in NEWS_KINDS and pol * sign > 0 and not (exclude and exclude(d.text)):
            weight = min(0.6 + 0.2 * abs(pol), 1.2)
            out.append(claim(agent, sign, weight, f"{label} development: {d.text[:150]}", d, d.text[:220]))
    return out
