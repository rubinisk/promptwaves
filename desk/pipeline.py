"""End-to-end research run.

fetch (cached) → guard → rule agents + LLM debate → judge → explain → portfolio → stress tests.
"""

import copy
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, TypeVar

from .agents import debate
from .backtest import backtest
from .config import CACHE_TTL_S, DEFAULT_TICKER, MAX_TICKERS, PRICE_RANGE
from .data import Document, fetch_chart, injected_documents, news_documents
from .explain import DISCLAIMER, explain
from .features import compute_metrics, price_document
from .guard import screen
from .languages import LANGUAGES
from .llm import STATS, available, provider_name
from .llm_agents import llm_debate
from .models import Claim, Verdict
from .portfolio import build, risk_metrics, stress
from .sources import sector_of

T = TypeVar("T")
_CACHE: dict[str, tuple[float, Any]] = {}


def cached(key: str, fn: Callable[[], T], ttl: int = CACHE_TTL_S) -> T:
    """Tiny in-memory TTL cache (per warm serverless instance) to cut latency and upstream load."""
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    v = fn()
    if v:
        _CACHE[key] = (time.time(), v)
    return v


def normalize(t: str) -> str | None:
    """Upper-case a ticker and add the .NS suffix when no exchange is given."""
    t = str(t).strip().upper()
    if not t:
        return None
    return t if ("." in t or t.startswith("^")) else t + ".NS"


def gather(tickers: list[str]) -> dict:
    """Fetch prices, news and back-tests once (cached) so several runs can reuse them."""
    tickers = [x for x in (normalize(t) for t in tickers) if x][:MAX_TICKERS] or [DEFAULT_TICKER]
    with ThreadPoolExecutor(max_workers=10) as ex:
        nifty_f = ex.submit(cached, "chart:^NSEI", lambda: fetch_chart("^NSEI", PRICE_RANGE))
        charts = dict(
            zip(
                tickers,
                ex.map(lambda t: cached("chart:" + t, lambda: fetch_chart(t, PRICE_RANGE)), tickers),
                strict=False,
            )
        )
        names = {t: (c["name"] if (c := charts[t]) else t.split(".")[0]) for t in tickers}
        news = dict(
            zip(
                tickers,
                ex.map(lambda t: cached("news:" + t, lambda: news_documents(t, names[t])), tickers),
                strict=False,
            )
        )
        nifty = nifty_f.result()
    ns = nifty["series"] if nifty else None
    metrics: dict[str, dict | None] = {}
    track: dict[str, dict | None] = {}
    for t in tickers:
        chart = charts[t]
        metrics[t] = compute_metrics(chart["series"][-252:], ns) if chart else None
        track[t] = backtest(t, chart["series"], ns) if chart and ns else None
    return {
        "tickers": tickers,
        "charts": charts,
        "names": names,
        "news": news,
        "metrics": metrics,
        "track": track,
        "nifty_ok": bool(ns),
    }


def _collapse(docs: list[Document]) -> list[dict]:
    """One entry per uploaded document instead of one per passage."""
    out: list[dict] = []
    seen: dict[str, dict] = {}
    for d in docs:
        if d.group:
            if d.group in seen:
                seen[d.group]["passages"] += 1
                continue
            e = d.public()
            e["id"], e["passages"] = d.group, 1
            e["source"] = d.source.rsplit(" p.", 1)[0]
            seen[d.group] = e
            out.append(e)
        else:
            out.append(d.public())
    return out


def _scope_ok(d: Document, t: str) -> bool:
    return d.ticker in ("ALL", t, t.split(".")[0])


RULE_AGENTS = ["Bull", "Bear", "Quant", "Macro", "Filing", "Skeptic", "Judge"]
DATA_SOURCES = [
    "Yahoo Finance chart API (NSE prices, NIFTY 50 benchmark)",
    "Google News RSS (India edition)",
    "Yahoo Finance news search",
    "User/judge-submitted feed items",
]


@dataclass
class Evidence:
    """All documents for one run, after screening."""

    per_ticker: dict[str, list[Document]]  # fetched documents per ticker (price + news)
    usable: dict[str, list[Document]]  # clean documents each ticker's agents may use
    rejected: list[Document]
    injected: list[Document]

    @property
    def injected_ids(self) -> set[str]:
        """IDs of all judge/user-submitted documents."""
        return {d.doc_id for d in self.injected}


def _collect_evidence(ctx: dict, injected: list[dict] | None) -> Evidence:
    """Build fresh documents for this run and screen them all together."""
    inj = injected_documents(injected)
    per_ticker: dict[str, list[Document]] = {}
    for t in ctx["tickers"]:
        docs = copy.deepcopy(ctx["news"][t] or [])  # screening mutates documents; never touch the cache
        if ctx["metrics"][t]:
            docs.insert(0, price_document(t, ctx["metrics"][t]))
        per_ticker[t] = docs
    clean, rejected = screen(inj + [d for docs in per_ticker.values() for d in docs])
    ok = {d.doc_id for d in clean}
    usable = {
        t: [d for d in per_ticker[t] if d.doc_id in ok] + [d for d in inj if d.doc_id in ok and _scope_ok(d, t)]
        for t in ctx["tickers"]
    }
    return Evidence(per_ticker, usable, rejected, inj)


def _llm_round(ctx: dict, ev: Evidence) -> dict[str, dict]:
    """Run the optional LLM Bull/Bear debate for each ticker in parallel."""
    if not available():
        return {}
    tickers = ctx["tickers"]
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = ex.map(lambda t: llm_debate(t, ctx["names"][t], ev.usable[t]), tickers)
        return {t: r for t, r in zip(tickers, results, strict=True) if r}


def _shock_impact(
    t: str, ev: Evidence, claims: list[Claim], verdict: Verdict, extra: list[Claim], track: dict | None
) -> dict | None:
    """Re-run the debate without the injected items to show exactly how the shock moved the forecast."""
    relevant = [d for d in ev.injected if _scope_ok(d, t)]
    if not relevant:
        return None
    ids = ev.injected_ids
    _, base = debate(
        t, [d for d in ev.usable[t] if d.doc_id not in ids], [c for c in extra if c["doc_id"] not in ids], track
    )
    before, after = base["p_outperform"], verdict["p_outperform"]
    delta = after - before
    return {
        "before_p_outperform": before,
        "after_p_outperform": after,
        "delta_pts": round(delta * 100, 1),
        "accepted": [{"id": c["doc_id"], "effect": c["text"]} for c in claims if c["doc_id"] in ids],
        "rejected": [
            {"id": e["id"], "reason": "; ".join(e["flags"])}
            for e in _collapse([d for d in relevant if d.status == "rejected"])
        ],
        "summary": f"Forecast moved from {before * 100:.0f}% to {after * 100:.0f}% chance of outperforming "
        f"({delta * 100:+.1f} pts)."
        if abs(delta) >= 0.005
        else "Forecast unchanged: the new item(s) were rejected or did not change the evidence balance.",
    }


def _analyse_ticker(t: str, ctx: dict, ev: Evidence, llm: dict | None) -> dict:
    """Debate, verdict, shock impact and evidence trail for one stock."""
    extra = (llm or {}).get("claims", [])
    claims, verdict = debate(t, ev.usable[t], extra, ctx["track"][t])
    rejected = [d for d in ev.rejected if d in ev.per_ticker[t] or (d.origin == "injected" and _scope_ok(d, t))]
    return {
        "ticker": t,
        "name": ctx["names"][t],
        "sector": sector_of(t),
        "metrics": ctx["metrics"][t] or {},
        "track_record": ctx["track"][t],
        "verdict": verdict,
        "claims": claims,
        "shock_impact": _shock_impact(t, ev, claims, verdict, extra, ctx["track"][t]),
        "llm_debate": {
            "engine": llm.get("engine"),
            "rebuttals": llm.get("rebuttals", {}),
            "blocked_claims": llm.get("blocked", 0),
        }
        if llm
        else None,
        "evidence": [d.public() for d in ev.usable[t]],
        "rejected": _collapse(rejected),
        "data_ok": bool(ctx["charts"][t]),
    }


def _attach_explanations(results: list[dict], ctx: dict, language: str) -> None:
    """Plain-language explanation (LLM when available, validated) and a sparkline per stock."""
    with ThreadPoolExecutor(max_workers=6) as ex:
        texts = list(
            ex.map(lambda r: explain(r["name"], r["verdict"], r["claims"], len(r["rejected"]), language), results)
        )
    for r, text in zip(results, texts, strict=True):
        chart = ctx["charts"][r["ticker"]]
        s = chart["series"][-252:] if chart else []
        step = max(1, len(s) // 90)
        r["explanation"], r["sparkline"] = text, [round(x, 2) for _, x in s[::step]]


def _portfolio(results: list[dict], ctx: dict) -> tuple[dict, list[dict], dict | None]:
    """Paper portfolio, stress tests and VaR, using each stock's last year of prices."""
    for r in results:
        chart = ctx["charts"][r["ticker"]]
        r["_series"] = chart["series"][-252:] if chart else []
    try:
        pf = build(results)
        return pf, stress(pf, results), risk_metrics(pf, results)
    finally:
        for r in results:
            r.pop("_series", None)


def run(ctx: dict, injected: list[dict] | None = None, language: str = "en", light: bool = False) -> dict:
    """Run one analysis pass over gathered data. light=True skips LLM calls (used by the self-test)."""
    t0, calls0 = time.time(), STATS["calls"]
    language = language if language in LANGUAGES else "en"
    ev = _collect_evidence(ctx, injected)
    llm = {} if light else _llm_round(ctx, ev)
    results = [_analyse_ticker(t, ctx, ev, llm.get(t)) for t in ctx["tickers"]]
    if light:
        for r in results:
            r["explanation"] = None
    else:
        _attach_explanations(results, ctx, language)
    pf, stress_tests, risk = _portfolio(results, ctx)
    return {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "runtime_s": round(time.time() - t0, 2),
        "language": language,
        "tickers": results,
        "portfolio": pf,
        "stress_tests": stress_tests,
        "risk_metrics": risk,
        "calibration": calibration(ctx),
        "market_shock_items": [d.public() for d in ev.injected if not d.group] + _filing_summary(ev.injected),
        "engine": {
            "llm": provider_name() if available() and not light else None,
            "llm_calls": STATS["calls"] - calls0,
            "rule_agents": RULE_AGENTS,
        },
        "data_sources": DATA_SOURCES,
        "disclaimer": DISCLAIMER[language] + " Paper trading only.",
    }


def _filing_summary(inj: list[Document]) -> list[dict]:
    groups: dict[str, dict] = {}
    for d in inj:
        if d.group:
            g = groups.setdefault(
                d.group,
                {
                    "id": d.group,
                    "kind": "filing",
                    "source": d.source.rsplit(" p.", 1)[0],
                    "passages": 0,
                    "pages": 0,
                    "status": "verified",
                    "flags": [],
                    "text": "",
                },
            )
            g["passages"] += 1
            g["pages"] = max(g["pages"], d.page)
            if d.status == "rejected":
                g["status"] = "rejected"
                for f in d.flags:
                    if f not in g["flags"]:
                        g["flags"].append(f)
            elif g["status"] != "rejected":
                g["status"] = d.status
    return list(groups.values())


def calibration(ctx: dict) -> dict | None:
    """Aggregate back-test calibration buckets across all tickers."""
    agg: dict[tuple[float, float], list[float]] = {}
    for t in ctx["tickers"]:
        tr = ctx["track"].get(t)
        for b in (tr or {}).get("buckets", []):
            a = agg.setdefault((b["lo"], b["hi"]), [0, 0.0, 0])
            a[0] += b["n"]
            a[1] += b["sum_p"]
            a[2] += b["sum_o"]
    rows = [
        {
            "range": f"{lo * 100:.0f}–{min(hi, 1) * 100:.0f}%",
            "n": n,
            "avg_forecast_pct": round(sp / n * 100, 1),
            "actual_pct": round(so / n * 100, 1),
        }
        for (lo, hi), (n, sp, so) in sorted(agg.items())
        if n
    ]
    tracks = [ctx["track"][t] for t in ctx["tickers"] if ctx["track"].get(t)]
    total = sum(x["n"] for x in tracks)
    brier = round(sum(x["brier"] * x["n"] for x in tracks) / total, 3) if total else None
    return {"rows": rows, "forecasts": total, "brier": brier, "baseline_brier": 0.25} if rows else None


def answer_question(question: str, ctx: dict, language: str = "en") -> dict:
    """Answer a first-time investor's question from a previous run's evidence."""
    from .ask import ask

    return ask(question, ctx or {}, language)


def analyze(tickers: list[str], injected: list[dict] | None = None, language: str = "en") -> dict:
    """Full research run for up to 6 NSE tickers. Returns a JSON-serialisable report."""
    t0 = time.time()
    out = run(gather(tickers), injected, language)
    out["runtime_s"] = round(time.time() - t0, 1)
    return out
