"""Macro analyst: maps market-wide events (rates, crude, crashes) onto each stock's sector sensitivity."""

import re

from ..data import Document
from ..models import Claim
from ..sources import CRUDE_SENSITIVE, RATE_SENSITIVE, sector_of
from .base import claim

EVENT_PATTERNS = {
    "rate_hike": r"(repo|policy|interest|benchmark) rate.{0,60}(hike|raise|increase|up by)|rate hike"
    r"|hikes? (the )?(repo|rates?)|raised? (the )?(repo|rates?)",
    "rate_cut": r"(repo|policy|interest|benchmark) rate.{0,60}(cut|reduc|lower)|rate cut|cuts? (the )?(repo|rates?)",
    "crude_up": r"crude.{0,40}(surge|spike|jump|soar|rise)",
    "market_crash": r"(sensex|nifty|market).{0,30}(crash|plunge|tank)",
}


def macro_events(text: str) -> list[str]:
    """Return the macro events mentioned in a piece of text."""
    t = text.lower()
    return [name for name, pattern in EVENT_PATTERNS.items() if re.search(pattern, t)]


def _impact(event: str, sector: str) -> tuple[int, float, str] | None:
    """Return (stance, weight, explanation) of an event for a sector, or None if it does not apply."""
    sensitive = sector in RATE_SENSITIVE
    if event == "rate_hike":
        if sensitive:
            return -1, 1.2, f"Rate hike hurts {sector}: higher borrowing costs reduce demand and margins."
        if sector == "Banks":
            return -1, 0.3, "Rate hike: loan margins may improve, but credit growth and market sentiment weaken."
        return -1, 0.4, "Rate hike is a market-wide headwind: equities typically re-rate lower."
    if event == "rate_cut":
        return +1, 1.0 if sensitive else 0.4, f"Rate cut supports {'rate-sensitive ' if sensitive else ''}equities."
    if event == "crude_up" and sector in CRUDE_SENSITIVE:
        return -1, 0.8, f"Rising crude raises input costs for {sector}."
    if event == "market_crash":
        return -1, 0.6, "Broad market sell-off drags most stocks."
    return None


def macro(docs: list[Document], ticker: str) -> list[Claim]:
    """Translate macro news into sector-aware claims for this stock."""
    sector, out = sector_of(ticker), []
    for d in docs:
        if d.kind == "price":
            continue
        for event in macro_events(d.text):
            impact = _impact(event, sector)
            if impact:
                stance, weight, text = impact
                out.append(claim("Macro", stance, weight, text, d, d.text[:220]))
    return out
