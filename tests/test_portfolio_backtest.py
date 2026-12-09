import unittest

from desk.backtest import backtest
from desk.portfolio import MAX_POSITION, MAX_SECTOR, build, risk_metrics, stress
from tests.helpers import fake_chart


def result(ticker, p, vol=25.0):
    return {
        "ticker": ticker,
        "verdict": {"p_outperform": p},
        "metrics": {"vol": vol, "last": 100.0, "maxdd": -10},
        "_series": fake_chart(ticker)["series"][-252:],
    }


class PortfolioTests(unittest.TestCase):
    def test_limits_are_respected(self):
        res = [result(t, 0.7) for t in ("TCS.NS", "INFY.NS", "RELIANCE.NS", "BAJFINANCE.NS")]
        pf = build(res)
        for h in pf["holdings"]:
            self.assertLessEqual(h["weight_pct"], MAX_POSITION * 100 + 1e-6)
        it = sum(h["weight_pct"] for h in pf["holdings"] if h["sector"] == "IT")
        self.assertLessEqual(it, MAX_SECTOR * 100 + 1e-6)
        self.assertGreaterEqual(pf["cash_pct"], 10)

    def test_no_edge_means_all_cash(self):
        pf = build([result("TCS.NS", 0.45)])
        self.assertEqual(pf["holdings"], [])
        self.assertEqual(pf["cash_pct"], 100)

    def test_risk_metrics_and_stress(self):
        res = [result("TCS.NS", 0.7), result("RELIANCE.NS", 0.65)]
        pf = build(res)
        rm = risk_metrics(pf, res)
        self.assertGreater(rm["var95_1d_pct"], 0)
        self.assertGreaterEqual(rm["cvar95_1d_pct"], rm["var95_1d_pct"])
        self.assertTrue(any(s["scenario"].startswith("Historical") for s in stress(pf, res)))


class BacktestTests(unittest.TestCase):
    def test_walk_forward_produces_scored_forecasts(self):
        bt = backtest("TCS.NS", fake_chart("TCS.NS")["series"], fake_chart("^NSEI")["series"])
        self.assertGreaterEqual(bt["n"], 40)
        self.assertTrue(0 <= bt["brier"] <= 1)
        self.assertEqual(sum(b["n"] for b in bt["buckets"]), bt["n"])

    def test_too_little_history_returns_none(self):
        self.assertIsNone(backtest("X", fake_chart("TCS.NS")["series"][:100], fake_chart("^NSEI")["series"]))


if __name__ == "__main__":
    unittest.main()
