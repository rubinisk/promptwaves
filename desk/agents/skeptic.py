"""Skeptic: audits the evidence and the model's own track record, and shrinks confidence when warranted."""

from ..data import Document
from ..models import Claim
from .base import claim, price_doc


def _track_note(track: dict | None) -> tuple[float, str | None]:
    """Return (factor, note) from the walk-forward back-test, if there is enough history."""
    if not track or track.get("n", 0) < 20:
        return 1.0, None
    if track["brier"] > 0.25:
        return 0.8, (
            f"Back-test: price signals had no edge on this stock (Brier {track['brier']:.3f} vs 0.250 "
            f"for a coin flip over {track['n']} past forecasts): confidence reduced."
        )
    return 1.0, (
        f"Back-test: price signals beat a coin flip on this stock (Brier {track['brier']:.3f} vs 0.250, "
        f"hit rate {track['hit_rate_pct']}% over {track['n']} past forecasts)."
    )


def skeptic(docs: list[Document], claims: list[Claim], track: dict | None = None) -> tuple[float, list[Claim]]:
    """Return a confidence shrink factor (≤ 1) and the Skeptic's notes as neutral claims."""
    trusted = [d for d in docs if d.kind != "price" and d.credibility >= 0.8]
    bulls = sum(1 for c in claims if c["stance"] > 0)
    bears = sum(1 for c in claims if c["stance"] < 0)
    checks = [
        (len(trusted) < 2, 0.7, f"Only {len(trusted)} trusted news source(s): confidence reduced."),
        (bool(bulls and bears) and min(bulls, bears) / max(bulls, bears) > 0.6, 0.85,
         "Bull and bear evidence are closely balanced: forecast kept near 50%."),
        (price_doc(docs) is None, 0.6, "No price history available: forecast relies on news only."),
    ]  # fmt: skip
    factor, notes = 1.0, []
    for failed, shrink, note in checks:
        if failed:
            factor *= shrink
            notes.append(note)
    track_factor, track_note = _track_note(track)
    factor *= track_factor
    if track_note:
        notes.append(track_note)
    if not notes:
        notes.append(f"Evidence base: {len(trusted)} trusted sources plus price data. No major gaps found.")
    return factor, [claim("Skeptic", 0, 0.0, n, None, "") for n in notes]
