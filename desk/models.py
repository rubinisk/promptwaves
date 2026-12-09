"""Typed shapes of the objects passed between agents, the judge and the API (documentation + type checking)."""

from typing import TypedDict


class Claim(TypedDict):
    """One cited argument made by an agent."""

    agent: str  # Bull, Bear, Quant, Macro, Filing, Skeptic, "Bull (LLM)", ...
    stance: int  # +1 bullish, -1 bearish, 0 neutral note
    weight: float
    text: str
    doc_id: str | None  # ID of the cited document (None only for Skeptic notes)
    quote: str  # exact passage from the cited document
    credibility: float
    source: str
    url: str


class CitationCheck(TypedDict):
    """Result of verifying every claim's quote against its cited document."""

    claims_checked: int
    passed: int
    all_passed: bool


class Verdict(TypedDict, total=False):
    """The Judge's calibrated forecast for one stock."""

    ticker: str
    p_outperform: float  # probability of beating the NIFTY 50 over the horizon
    direction: str  # "outperform" | "underperform"
    probability: float  # probability of the stated direction
    confidence: str  # "low" | "medium" | "high"
    horizon: str
    benchmark: str
    thesis: str
    key_drivers: list[str]
    what_would_change_my_mind: str
    citation_check: CitationCheck
