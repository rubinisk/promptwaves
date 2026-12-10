import unittest

from desk.agents.base import polarity
from desk.agents.filing import disclosure_tone
from desk.explain import template
from desk.text import count_terms, similarity, tokens


class NegationTests(unittest.TestCase):
    def test_negated_terms_are_neutral(self):
        self.assertGreater(polarity("TCS profit jumps 12%, beats estimates"), 0)
        self.assertEqual(polarity("TCS profit did not jump this quarter"), 0)
        self.assertEqual(polarity("Company denies fraud allegations"), 0)
        self.assertEqual(polarity("Board rules out any default"), 0)
        self.assertLess(polarity("Stock slips after downgrade"), 0)

    def test_one_plain_occurrence_still_counts(self):
        self.assertEqual(count_terms("not a record quarter, but a record year", ("record",)), 1)

    def test_filing_tone_respects_negation(self):
        self.assertGreater(disclosure_tone("Revenue from operations increased 12% to 8,450 crore in the quarter."), 0)
        self.assertEqual(
            disclosure_tone("Revenue from operations did not increase in the quarter ended 30 June 2026."), 0
        )


class SimilarityTests(unittest.TestCase):
    def test_reworded_headlines_are_similar(self):
        a = tokens("TCS Q3 numbers will be massive, accumulate before Friday, big upside coming")
        b = tokens("Accumulate TCS before Friday: Q3 numbers massive, big upside coming")
        c = tokens("RBI keeps repo rate unchanged at policy meeting")
        self.assertGreaterEqual(similarity(a, b), 0.6)
        self.assertLess(similarity(a, c), 0.2)


class LocalisedTemplateTests(unittest.TestCase):
    claims = [
        {"stance": 1, "text": "Beating the NIFTY 50 by 4 points", "doc_id": "TCS-P1", "agent": "Bull"},
        {"stance": -1, "text": "Rate hike hurts IT", "doc_id": "U1", "agent": "Macro"},
    ]
    verdict = {"direction": "outperform", "probability": 0.6}

    def test_indian_languages_need_no_english_claim_text(self):
        for lang in ("ta", "hi", "te", "kn", "ml", "bn", "mr"):
            text = template("TCS", self.verdict, self.claims, 0, lang)
            self.assertNotIn("Beating", text)
            self.assertIn("[TCS-P1]", text)
            self.assertIn("[U1]", text)

    def test_every_language_has_a_full_phrasebook(self):
        from desk.explain import CATEGORY, DISCLAIMER, PHRASES
        from desk.languages import LANGUAGES

        for lang in LANGUAGES:
            self.assertEqual(set(PHRASES[lang]), set(PHRASES["en"]), lang)
            self.assertIn(lang, DISCLAIMER)
            if lang != "en":
                self.assertEqual(set(CATEGORY[lang]), {"price", "news", "macro", "filing"}, lang)
            text = template("TCS", {"direction": "underperform", "probability": 0.4}, self.claims, 2, lang)
            self.assertIn("40", text)
            self.assertIn(DISCLAIMER[lang], text)

    def test_english_keeps_claim_text(self):
        self.assertIn("Beating the NIFTY 50", template("TCS", self.verdict, self.claims, 0, "en"))


if __name__ == "__main__":
    unittest.main()
