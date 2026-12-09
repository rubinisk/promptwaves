import unittest

from desk.agents import debate, judge, macro, verify_citations
from desk.features import compute_metrics, price_document
from tests.helpers import doc, fake_chart


class AgentTests(unittest.TestCase):
    def setUp(self):
        nifty = fake_chart("^NSEI")["series"]
        self.price = price_document("TCS.NS", compute_metrics(fake_chart("TCS.NS")["series"][-252:], nifty))

    def test_every_claim_quote_exists_in_its_document(self):
        news = doc("TCS-N1", "TCS profit jumps 12%, beats estimates", source="Reuters")
        news.text = news.raw
        claims, verdict = debate("TCS.NS", [self.price, news])
        self.assertTrue(verdict["citation_check"]["all_passed"])
        self.assertGreater(verdict["citation_check"]["claims_checked"], 0)

    def test_probability_is_bounded_and_has_confidence(self):
        many = [{"stance": 1, "weight": 5, "credibility": 1, "text": "x", "doc_id": "A"}] * 10
        v = judge("TCS.NS", many, 1.0)
        self.assertLessEqual(v["p_outperform"], 0.75)
        self.assertIn(v["confidence"], {"low", "medium", "high"})

    def test_no_evidence_means_fifty_percent(self):
        self.assertEqual(judge("TCS.NS", [], 1.0)["p_outperform"], 0.5)

    def test_rate_hike_hurts_rate_sensitive_sector_more(self):
        hike = doc("U1", "RBI raised the repo rate by 50 basis points", source="rbi.org.in")
        hike.text = hike.raw
        nbfc = sum(c["weight"] for c in macro([hike], "BAJFINANCE.NS"))
        it = sum(c["weight"] for c in macro([hike], "TCS.NS"))
        self.assertGreater(nbfc, it)

    def test_fabricated_quote_fails_citation_check(self):
        fake = [{"doc_id": self.price.doc_id, "quote": "revenue tripled this year"}]
        self.assertFalse(verify_citations(fake, [self.price])["all_passed"])


if __name__ == "__main__":
    unittest.main()
