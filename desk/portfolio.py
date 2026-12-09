"""Risk-managed paper portfolio.

Position and sector caps, volatility-scaled sizing, correlation control, cash floor, review levels,
VaR/CVaR and stress tests.
"""

import math
from statistics import mean, pstdev
from typing import Any

from .config import (
    CAPITAL_INR as CAPITAL,
)
from .config import (
    CASH_FLOOR,
    DEEP_DRAWDOWN_PCT,
    MAX_CORR,
    MAX_DRAWDOWN,
    MAX_POSITION,
    MAX_POSITION_DEEP_DRAWDOWN,
    MAX_SECTOR,
    MIN_EDGE_P,
)
from .sources import RATE_SENSITIVE, sector_of


def _rets(series: list[tuple[int, float]]) -> dict[int, float]:
    d = dict(series)
    ts = sorted(d)
    return {b: d[b] / d[a] - 1 for a, b in zip(ts, ts[1:], strict=False)}


def corr(s1: list[tuple[int, float]], s2: list[tuple[int, float]]) -> float | None:
    """Return the correlation of daily returns on common dates (None if fewer than 30)."""
    r1, r2 = _rets(s1), _rets(s2)
    common = sorted(set(r1) & set(r2))
    if len(common) < 30:
        return None
    x, y = [r1[t] for t in common], [r2[t] for t in common]
    sx, sy = pstdev(x), pstdev(y)
    if not sx or not sy:
        return None
    mx, my = mean(x), mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=False)) / (len(x) * sx * sy)


Weights = dict[str, float]


def _size_by_edge(cands: list[dict], notes: list[str]) -> Weights:
    """Edge ÷ volatility sizing, scaled to (1 - cash floor), then capped per position."""
    raw = {
        r["ticker"]: (r["verdict"]["p_outperform"] - 0.5) / max(r.get("metrics", {}).get("vol") or 25, 10)
        for r in cands
    }
    total = sum(raw.values())
    weights: Weights = {}
    for r in cands:
        t = r["ticker"]
        cap = MAX_POSITION
        dd = r.get("metrics", {}).get("maxdd")
        if dd is not None and dd < DEEP_DRAWDOWN_PCT:
            cap = MAX_POSITION_DEEP_DRAWDOWN
            notes.append(f"{t}: position capped at 10% (fell {abs(dd):.0f}% from its peak in the past year).")
        target = raw[t] / total * (1 - CASH_FLOOR)
        if target > cap:
            notes.append(f"{t}: trimmed from {target * 100:.0f}% to {cap * 100:.0f}% (position limit).")
        weights[t] = min(target, cap)
    return weights


def _apply_sector_limit(weights: Weights, notes: list[str]) -> None:
    """Trim positions (largest first) so no sector exceeds its limit."""
    used: dict[str, float] = {}
    for t in sorted(weights, key=lambda x: -weights[x]):
        sector = sector_of(t)
        allowed = max(0.0, MAX_SECTOR - used.get(sector, 0))
        if weights[t] > allowed:
            notes.append(f"{t}: trimmed to {allowed * 100:.0f}% ({sector} sector limit {MAX_SECTOR * 100:.0f}%).")
            weights[t] = allowed
        used[sector] = used.get(sector, 0) + weights[t]


def _apply_correlation_limit(weights: Weights, series: dict[str, list], notes: list[str]) -> None:
    """Treat highly correlated pairs as one bet: halve the smaller position."""
    held = sorted([t for t, w in weights.items() if w > 0.001], key=lambda t: -weights[t])
    for i, a in enumerate(held):
        for b in held[i + 1 :]:
            if not (series.get(a) and series.get(b)) or weights[b] <= 0.001:
                continue
            rho = corr(series[a], series[b])
            if rho is not None and rho > MAX_CORR:
                notes.append(
                    f"{a} and {b} move together (correlation {rho:.2f} > {MAX_CORR}): treated as one bet, "
                    f"{b} halved to {weights[b] * 50:.0f}%."
                )
                weights[b] *= 0.5


def _review_level(metrics: dict) -> float | None:
    """Price below which a holding should be reviewed: a 2-sigma fall over the 4-week horizon."""
    if not (metrics.get("last") and metrics.get("vol")):
        return None
    return round(metrics["last"] * (1 - 2 * metrics["vol"] / 100 * math.sqrt(20 / 252)), 2)


def build(results: list[dict]) -> dict:
    """Size a paper portfolio: edge / volatility, then position, drawdown, sector and correlation limits."""
    cands = [r for r in results if r.get("verdict") and r["verdict"]["p_outperform"] > MIN_EDGE_P]
    notes: list[str] = []
    weights = _size_by_edge(cands, notes)
    _apply_sector_limit(weights, notes)
    _apply_correlation_limit(weights, {r["ticker"]: r.get("_series") or [] for r in cands}, notes)
    metrics = {r["ticker"]: r.get("metrics", {}) for r in cands}
    holdings: list[dict[str, Any]] = [
        {
            "ticker": t,
            "sector": sector_of(t),
            "weight_pct": round(w * 100, 1),
            "paper_value_inr": round(w * CAPITAL),
            "review_below_inr": _review_level(metrics.get(t, {})),
        }
        for t, w in sorted(weights.items(), key=lambda kv: -kv[1])
        if w > 0.001
    ]
    if not holdings:
        notes.append("No stock cleared the bar (probability > 52%): portfolio stays in cash.")
    return {
        "capital_inr": CAPITAL,
        "holdings": holdings,
        "cash_pct": round(100 - sum(h["weight_pct"] for h in holdings), 1),
        "notes": notes,
        "review_rule": "Review a holding if it closes below its review level (a 2-sigma 4-week fall) "
        "or its forecast drops below 50%. Rebalance weekly.",
        "limits": {
            "max_position_pct": MAX_POSITION * 100,
            "max_sector_pct": MAX_SECTOR * 100,
            "max_drawdown_pct": MAX_DRAWDOWN * 100,
            "cash_floor_pct": CASH_FLOOR * 100,
        },
    }


def stress(portfolio: dict, results: list[dict]) -> list[dict]:
    """Scenario losses (beta-adjusted market falls, rate hike, single-name shock, historical worst drop)."""
    beta = {r["ticker"]: (r.get("metrics", {}).get("beta") or 1.0) for r in results}
    held_w = [(h["ticker"], h["weight_pct"] / 100, h["sector"]) for h in portfolio["holdings"]]
    scen = [
        ("Market falls 10%", sum(w * beta[t] * 0.10 for t, w, _ in held_w)),
        ("Market crash: falls 20%", sum(w * beta[t] * 0.20 for t, w, _ in held_w)),
        (
            "RBI hikes rates 50 bps",
            sum(w * (beta[t] * 0.04 + (0.08 if s in RATE_SENSITIVE else 0)) for t, w, s in held_w),
        ),
        ("Largest holding falls 30%", max((w for _, w, _ in held_w), default=0) * 0.30),
    ]
    out = [{"scenario": n, "loss_pct": round(loss * 100, 1), "within_limit": loss <= MAX_DRAWDOWN} for n, loss in scen]
    series = {r["ticker"]: dict(r["_series"]) for r in results if r.get("_series")}
    held = [(t, w) for t, w, _ in held_w if t in series]
    if held:
        common = sorted(set.intersection(*[set(series[t]) for t, _ in held]))
        if len(common) > 30:
            val, peak, mdd = 1.0, 1.0, 0.0
            for a, b in zip(common, common[1:], strict=False):
                ret = sum(w * (series[t][b] / series[t][a] - 1) for t, w in held)
                val *= 1 + ret
                peak = max(peak, val)
                mdd = min(mdd, val / peak - 1)
            out.append(
                {
                    "scenario": "Historical: worst drop over the past year (backtest)",
                    "loss_pct": round(abs(mdd) * 100, 1),
                    "within_limit": abs(mdd) <= MAX_DRAWDOWN,
                }
            )
    return out


def risk_metrics(portfolio: dict, results: list[dict]) -> dict | None:
    """Historical 1-day VaR/CVaR (95%) and annualised volatility of the paper portfolio."""
    series = {r["ticker"]: dict(r["_series"]) for r in results if r.get("_series")}
    held = [(h["ticker"], h["weight_pct"] / 100) for h in portfolio["holdings"] if h["ticker"] in series]
    if not held:
        return None
    common = sorted(set.intersection(*[set(series[t]) for t, _ in held]))
    rets = [
        sum(w * (series[t][b] / series[t][a] - 1) for t, w in held) for a, b in zip(common, common[1:], strict=False)
    ]
    if len(rets) < 30:
        return None
    s = sorted(rets)
    k = max(1, int(0.05 * len(s)))
    var = -s[k - 1]
    cvar = -mean(s[:k])
    return {
        "var95_1d_pct": round(var * 100, 2),
        "cvar95_1d_pct": round(cvar * 100, 2),
        "ann_vol_pct": round(pstdev(rets) * math.sqrt(252) * 100, 1),
        "days": len(rets),
        "var95_1d_inr": round(var * CAPITAL),
        "explain": f"On a bad day (worst 1 in 20), history suggests the paper portfolio could lose about "
        f"{var * 100:.1f}% (₹{var * CAPITAL:,.0f}); the average of those bad days is {cvar * 100:.1f}%.",
    }
