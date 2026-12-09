"""Judge: turns cited claims into a calibrated probability, and verifies every citation."""

import math

from .. import config
from ..data import Document
from ..models import CitationCheck, Claim, Verdict


def _confidence_label(conf: float, factor: float) -> str:
    label = "high" if conf > 0.75 else "medium" if conf > 0.45 else "low"
    return "medium" if label == "high" and factor < 0.85 else label  # never "high" when the Skeptic found gaps


def judge(ticker: str, claims: list[Claim], factor: float) -> Verdict:
    """Score claims by stance × weight × credibility, then shrink toward 50% by evidence strength (cap 25-75%)."""
    directional = [c for c in claims if c["stance"]]
    score = sum(c["stance"] * c["weight"] * c["credibility"] for c in directional)
    evidence = sum(c["weight"] * c["credibility"] for c in directional)
    conf = min(evidence / config.EVIDENCE_FOR_FULL_CONFIDENCE, 1.0) * factor
    p = 0.5 + (1 / (1 + math.exp(-config.SIGMOID_SLOPE * score)) - 0.5) * conf
    p = max(config.P_MIN, min(config.P_MAX, p))
    bullish = p >= 0.5
    direction = "outperform" if bullish else "underperform"
    prob = p if bullish else 1 - p
    label = _confidence_label(conf, factor)
    ranked = sorted(directional, key=lambda c: -c["weight"] * c["credibility"])
    drivers = [c for c in ranked if (c["stance"] > 0) == bullish][:3]
    against = next((c for c in ranked if (c["stance"] > 0) != bullish), None)
    return {
        "ticker": ticker,
        "p_outperform": round(p, 3),
        "direction": direction,
        "probability": round(prob, 3),
        "confidence": label,
        "horizon": "4 weeks",
        "benchmark": "NIFTY 50",
        "thesis": f"{prob * 100:.0f}% probability that {ticker} will {direction} the NIFTY 50 over the next 4 weeks "
        f"({label} confidence).",
        "key_drivers": [f"{c['text']} [{c['doc_id']}]" for c in drivers],
        "what_would_change_my_mind": f"Strongest counter-argument: {against['text']} [{against['doc_id']}]"
        if against
        else "A confirmed negative exchange filing or a sharp market-wide sell-off.",
    }


def verify_citations(claims: list[Claim], docs: list[Document]) -> CitationCheck:
    """Check that every cited document exists and contains the quoted passage verbatim."""
    by_id = {d.doc_id: d for d in docs}
    checked = [c for c in claims if c["doc_id"]]
    ok = [c for c in checked if c["doc_id"] in by_id and c["quote"] and c["quote"] in by_id[c["doc_id"]].text]
    return {"claims_checked": len(checked), "passed": len(ok), "all_passed": len(ok) == len(checked)}
