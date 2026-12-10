import unittest

from desk import config
from desk.validation import ValidationError, request


class ValidationTests(unittest.TestCase):
    def test_defaults(self):
        req = request({})
        self.assertEqual(req["mode"], "analyze")
        self.assertEqual(req["language"], "en")
        self.assertEqual(req["injected"], [])

    def test_all_indian_languages_accepted(self):
        for lang in ("en", "ta", "hi", "te", "kn", "ml", "bn", "mr"):
            self.assertEqual(request({"language": lang})["language"], lang)

    def test_tickers_are_normalised_and_capped(self):
        req = request({"tickers": [" tcs ", "RELIANCE.NS", "M&M", "BAJAJ-AUTO", "^NSEI", "INFY", "WIPRO", "ITC"]})
        self.assertEqual(len(req["tickers"]), config.MAX_TICKERS)
        self.assertEqual(req["tickers"][0], "TCS")

    def test_rejects_bad_input(self):
        bad = [
            {"tickers": ["RELIANCE; DROP TABLE"]},
            {"tickers": "TCS"},
            {"language": "fr"},
            {"mode": "admin"},
            {"injected": [{"text": ""}]},
            {"injected": [{"text": "x" * (config.MAX_ITEM_CHARS + 1)}]},
            {"injected": [{"pages": []}]},
            {"injected": "not a list"},
            {"mode": "ask"},
            {"mode": "ask", "question": "q" * (config.MAX_QUESTION_CHARS + 1)},
            [],
        ]
        for body in bad:
            with self.subTest(body=str(body)[:60]), self.assertRaises(ValidationError):
                request(body)

    def test_accepts_uploaded_document(self):
        req = request({"injected": [{"ticker": "TCS", "source": "bseindia.com", "pages": ["p1", "p2"]}]})
        self.assertEqual(req["injected"][0]["pages"], ["p1", "p2"])


if __name__ == "__main__":
    unittest.main()
