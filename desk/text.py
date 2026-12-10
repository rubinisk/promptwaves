"""Small text utilities shared by the guard and the agents: negation-aware keyword counting and similarity."""

import re

NEGATORS = frozenset(
    {"not", "no", "never", "without", "nor", "denies", "denied", "deny", "dismisses", "dismissed", "refutes",
     "refuted", "rejects", "rejected", "unlikely", "fails", "failed", "neither", "none", "rules", "ruled"}
)  # fmt: skip
NEGATION_WINDOW = 4  # words before a term that can negate it
WORD = re.compile(r"[a-z0-9']+")


def is_negated(text: str, start: int) -> bool:
    """Return True if one of the few words before position `start` negates what follows."""
    before = WORD.findall(text[:start].lower())[-NEGATION_WINDOW:]
    return any(w in NEGATORS or w.endswith("n't") for w in before)


def count_terms(text: str, terms: tuple[str, ...]) -> int:
    """Count terms present in the text, ignoring a term when every occurrence of it is negated.

    "Profit did not jump" and "company denies fraud" then score as neutral rather than as good or bad news.
    """
    t = text.lower()
    hits = 0
    for term in terms:
        positions = [m.start() for m in re.finditer(re.escape(term), t)]
        if positions and not all(is_negated(t, p) for p in positions):
            hits += 1
    return hits


def tokens(text: str) -> frozenset[str]:
    """Content words (3+ letters) used to compare headlines."""
    return frozenset(w for w in WORD.findall(text.lower()) if len(w) >= 3)


def similarity(a: frozenset[str], b: frozenset[str]) -> float:
    """Jaccard similarity of two word sets (0 = nothing shared, 1 = same words)."""
    return len(a & b) / len(a | b) if a and b else 0.0
