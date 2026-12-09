"""Multi-agent debate.

Five analysts with different mandates (Bull, Bear, Quant, Macro, Filing) produce claims, each tied to a
document ID and an exact quoted passage. The Skeptic audits the evidence; the Judge sets a calibrated probability.
"""

from ..data import Document
from ..models import Claim, Verdict
from .analysts import bear, bull, quant
from .base import claim, polarity
from .filing import filing
from .judge import judge, verify_citations
from .macro import macro, macro_events
from .skeptic import skeptic

ANALYSTS = (bull, bear, quant, macro, filing)

__all__ = [
    "ANALYSTS", "bear", "bull", "claim", "debate", "filing", "judge", "macro", "macro_events",
    "polarity", "quant", "skeptic", "verify_citations",
]  # fmt: skip


def debate(
    ticker: str, docs: list[Document], extra: list[Claim] | None = None, track: dict | None = None
) -> tuple[list[Claim], Verdict]:
    """Run every analyst, the Skeptic and the Judge; return (claims incl. Skeptic notes, verdict)."""
    claims = [c for analyst in ANALYSTS for c in analyst(docs, ticker)] + (extra or [])
    factor, notes = skeptic(docs, claims, track)
    verdict = judge(ticker, claims, factor)
    verdict["citation_check"] = verify_citations(claims, docs)
    return claims + notes, verdict
