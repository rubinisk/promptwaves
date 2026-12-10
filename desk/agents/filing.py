"""Filing analyst.

Reads uploaded reports and filings passage by passage and extracts the financial disclosures
that matter, quoting the exact sentence and its page.
"""

import re

from ..data import Document
from ..models import Claim
from ..text import count_terms
from .base import claim, sentences

FINANCIAL = re.compile(
    r"revenue|turnover|income from operations|profit|\bpat\b|ebitda|margin|guidance|order book|order inflow|"
    r"debt|borrowing|dividend|cash flow|\beps\b|capex|impairment|pledge|contingent liabilit|going concern|"
    r"qualified opinion|auditor|write-?off|\bnpa\b|gross npa|attrition|market share",
    re.I,
)
IMPROVING = ("increase", "grew", "growth", "rose", "higher", "improv", "record", "expan", "strong", "reduced debt",
             "debt-free", "declared dividend", "recommended dividend", "robust")  # fmt: skip
WORSENING = ("decline", "decrease", "fell", "lower", "impairment", "write-off", "write off", "pledge",
             "contingent liabilit", "going concern", "qualified opinion", "resign", "net loss", "loss of", "stress",
             "default", "delay", "weak")  # fmt: skip
MAX_CLAIMS_PER_DOCUMENT = 6


def disclosure_tone(sentence: str) -> int:
    """Return +n for improving, -n for worsening, 0 for neutral or non-financial sentences."""
    if not (30 <= len(sentence) <= 400) or not FINANCIAL.search(sentence) or not re.search(r"\d", sentence):
        return 0
    return count_terms(sentence, IMPROVING) - count_terms(sentence, WORSENING)


def filing(docs: list[Document], ticker: str) -> list[Claim]:
    """Extract up to six cited disclosures per uploaded document."""
    out: list[Claim] = []
    per_doc: dict[str, int] = {}
    for d in (d for d in docs if d.kind == "filing"):
        group = d.group or d.doc_id
        for s in sentences(d.text):
            tone = disclosure_tone(s)
            if tone == 0 or per_doc.get(group, 0) >= MAX_CLAIMS_PER_DOCUMENT:
                continue
            per_doc[group] = per_doc.get(group, 0) + 1
            label = "Positive" if tone > 0 else "Negative"
            out.append(
                claim("Filing", 1 if tone > 0 else -1, 0.8, f"{label} disclosure (page {d.page}): {s[:170]}", d, s)
            )
    return out
