"""Bull, Bear and Quant analysts.

Price-based arguments are declared as rules: each rule says when it fires, how strongly,
what it claims, and which passage of the price document it quotes.
"""

from collections.abc import Callable

from ..data import Document
from ..models import Claim
from .base import claim, news_claims, price_doc
from .macro import macro_events

Metrics = dict
Rule = tuple[Callable[[Metrics], bool], int, Callable[[Metrics], float], Callable[[Metrics], str], str]


def _has(m: Metrics, *keys: str) -> bool:
    return all(m.get(k) is not None for k in keys)


BULL_RULES: list[Rule] = [
    (lambda m: _has(m, "rel3m") and m["rel3m"] > 2, +1, lambda m: min(m["rel3m"] / 8, 1.2),
     lambda m: f"Beating the NIFTY 50 by {m['rel3m']:.1f} points over 3 months.", "relative"),
    (lambda m: bool(m.get("above200")), +1, lambda m: 0.5,
     lambda m: "Trading above its 200-day average: long-term uptrend intact.", "trend"),
]  # fmt: skip

BEAR_RULES: list[Rule] = [
    (lambda m: _has(m, "rel3m") and m["rel3m"] < -2, -1, lambda m: min(abs(m["rel3m"]) / 8, 1.2),
     lambda m: f"Lagging the NIFTY 50 by {abs(m['rel3m']):.1f} points over 3 months.", "relative"),
    (lambda m: m.get("above200") is False, -1, lambda m: 0.5,
     lambda m: "Trading below its 200-day average: long-term trend is weak.", "trend"),
    (lambda m: bool(m.get("vol")) and m["vol"] > 35, -1, lambda m: 0.4,
     lambda m: f"High volatility ({m['vol']:.0f}% a year) means bigger swings.", "risk"),
    (lambda m: _has(m, "maxdd") and m["maxdd"] < -30, -1, lambda m: 0.4,
     lambda m: f"Fell {abs(m['maxdd']):.0f}% from its peak in the past year.", "risk"),
]  # fmt: skip

QUANT_RULES: list[Rule] = [
    (lambda m: _has(m, "rsi") and m["rsi"] > 70, -1, lambda m: 0.5,
     lambda m: f"Overbought (RSI {m['rsi']:.0f}): short-term pullback risk.", "momentum"),
    (lambda m: _has(m, "rsi") and m["rsi"] < 30, +1, lambda m: 0.5,
     lambda m: f"Oversold (RSI {m['rsi']:.0f}): rebound potential.", "momentum"),
    (lambda m: _has(m, "r1m", "r3m") and m["r1m"] > 0 and m["r3m"] > 0, +1, lambda m: 0.5,
     lambda m: "Momentum is positive on both 1-month and 3-month windows.", "returns"),
    (lambda m: _has(m, "r1m", "r3m") and m["r1m"] < 0 and m["r3m"] < 0, -1, lambda m: 0.5,
     lambda m: "Momentum is negative on both 1-month and 3-month windows.", "returns"),
    (lambda m: _has(m, "r1m", "r3m") and (m["r1m"] > 0) != (m["r3m"] > 0), 0, lambda m: 0.0,
     lambda m: "Mixed momentum: short and medium-term trends disagree.", "returns"),
    (lambda m: bool(m.get("sma50") and m.get("sma200")) and m["sma50"] > m["sma200"], +1, lambda m: 0.3,
     lambda m: "50-day average above 200-day (bullish structure).", "trend"),
    (lambda m: bool(m.get("sma50") and m.get("sma200")) and m["sma50"] <= m["sma200"], -1, lambda m: 0.3,
     lambda m: "50-day average below 200-day (bearish structure).", "trend"),
]  # fmt: skip


def apply_rules(agent: str, rules: list[Rule], docs: list[Document]) -> list[Claim]:
    """Evaluate price rules against the price document and return the claims that fire."""
    p = price_doc(docs)
    if not p:
        return []
    m = p.metrics
    return [
        claim(agent, stance, weight(m), text(m), p, p.passages[passage])
        for when, stance, weight, text, passage in rules
        if when(m)
    ]


def bull(docs: list[Document], ticker: str) -> list[Claim]:
    """Make the upside case: relative strength, long-term uptrend, positive news."""
    return apply_rules("Bull", BULL_RULES, docs) + news_claims("Bull", docs, +1)


def bear(docs: list[Document], ticker: str) -> list[Claim]:
    """Make the downside case: relative weakness, downtrend, volatility, drawdown, negative news."""
    rules = apply_rules("Bear", BEAR_RULES, docs)
    return rules + news_claims("Bear", docs, -1, exclude=macro_events)  # macro news is the Macro agent's job


def quant(docs: list[Document], ticker: str) -> list[Claim]:
    """Read the technical picture: RSI regime, momentum consistency and moving-average structure."""
    return apply_rules("Quant", QUANT_RULES, docs)
