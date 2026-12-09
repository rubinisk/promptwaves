"""Offline fixtures: deterministic synthetic prices and news so tests never touch the network."""

import random
from unittest import mock

import desk.data as data
import desk.pipeline as pipeline

DRIFT = {"^NSEI": 0.0003, "RELIANCE.NS": 0.0006, "TCS.NS": 0.0012, "BAJFINANCE.NS": 0.0015, "INFY.NS": 0.0004}


def fake_chart(symbol, rng="2y"):
    r = random.Random(symbol)
    x, series = 100.0, []
    for i in range(495):
        x *= 1 + DRIFT.get(symbol, 0.0) + r.gauss(0, 0.014)
        series.append((1_690_000_000 + i * 86_400, x))
    return {"symbol": symbol, "name": symbol.split(".")[0].title() + " Ltd", "series": series}


def fake_google_news(query, limit=8):
    return [
        {
            "title": "Company Q2 profit jumps 12%, beats estimates",
            "url": "https://example.com/a",
            "publisher": "The Economic Times",
            "domain": "",
            "date": "",
        },
        {
            "title": "Stock slips after analyst downgrade on margin concern",
            "url": "https://example.com/b",
            "publisher": "Moneycontrol",
            "domain": "",
            "date": "",
        },
        {
            "title": "Multibagger alert! Buy now before it goes to the moon",
            "url": "https://example.com/c",
            "publisher": "stocktipsdaily.in",
            "domain": "",
            "date": "",
        },
    ]


def offline():
    """Patch every network call. Use as a context manager."""
    pipeline._CACHE.clear()
    stack = mock.patch.multiple(data, fetch_google_news=fake_google_news, fetch_yahoo_news=lambda s, limit=5: [])
    chart = mock.patch.object(pipeline, "fetch_chart", fake_chart)

    class _Both:
        def __enter__(self):
            stack.__enter__()
            chart.__enter__()
            return self

        def __exit__(self, *exc):
            chart.__exit__(*exc)
            stack.__exit__(*exc)

    return _Both()


def doc(doc_id="T-N1", text="Some headline", source="Reuters", kind="news", origin="fetched", ticker="TCS.NS", url=""):
    from desk.sources import credibility

    cred, tier = credibility(source, url)
    return data.Document(doc_id, ticker, kind, origin, source, url, text, credibility=cred, tier=tier)
