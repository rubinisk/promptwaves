"""Network integrations tested against recorded-shape fake responses (no real network)."""

import io
import json
import os
import unittest
import urllib.error
from unittest import mock

from desk import data, explain, llm, voice
from desk.ask import ask


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def respond(payload):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return mock.patch("urllib.request.urlopen", return_value=FakeResponse(body))


CHART = {
    "chart": {
        "result": [
            {
                "timestamp": [1, 2, 3],
                "meta": {"longName": "Tata Consultancy Services"},
                "indicators": {"quote": [{"close": [10.0, None, 11.0]}]},
            }
        ]
    }
}
RSS = b"""<rss><channel>
<item><title>TCS wins order - Reuters</title><link>https://n/1</link><pubDate>x</pubDate>
<source url="https://www.reuters.com">Reuters</source></item>
<item><title>TCS wins order - Mint</title><link>https://n/2</link><source url="https://livemint.com">Mint</source></item>
</channel></rss>"""


class DataTests(unittest.TestCase):
    def test_fetch_chart_parses_and_drops_missing_closes(self):
        with respond(CHART):
            c = data.fetch_chart("TCS.NS")
        self.assertEqual(c["name"], "Tata Consultancy Services")
        self.assertEqual(c["series"], [(1, 10.0), (3, 11.0)])

    def test_fetch_chart_failure_returns_none(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            self.assertIsNone(data.fetch_chart("TCS.NS"))

    def test_google_news_strips_publisher_and_dedupes(self):
        with respond(RSS):
            items = data.fetch_google_news("TCS")
        self.assertEqual(items[0]["title"], "TCS wins order")
        self.assertEqual(items[0]["publisher"], "Reuters")
        with (
            mock.patch.object(data, "fetch_google_news", return_value=items),
            mock.patch.object(data, "fetch_yahoo_news", return_value=[]),
        ):
            docs = data.news_documents("TCS.NS", "TCS")
        self.assertEqual(len(docs), 1)  # same headline from two outlets counted once
        self.assertEqual(docs[0].doc_id, "TCS-N1")
        self.assertEqual(docs[0].credibility, 0.8)

    def test_yahoo_news(self):
        with respond({"news": [{"title": "T", "publisher": "Yahoo", "link": "https://y", "providerPublishTime": 1}]}):
            self.assertEqual(data.fetch_yahoo_news("TCS.NS")[0]["publisher"], "Yahoo")
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            self.assertEqual(data.fetch_yahoo_news("TCS.NS"), [])
            self.assertEqual(data.fetch_google_news("TCS"), [])


class LlmTests(unittest.TestCase):
    def test_unavailable_without_keys(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(llm.available())
            self.assertIsNone(llm.complete("hi"))

    def test_anthropic_and_gemini_paths(self):
        with (
            mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}, clear=True),
            respond({"content": [{"text": "hello"}]}),
        ):
            self.assertEqual(llm.complete("hi"), "hello")
            self.assertTrue(llm.provider_name().startswith("Anthropic"))
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}, clear=True),
            respond({"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}),
        ):
            self.assertEqual(llm.complete("hi", json_mode=True), "{}")
            self.assertTrue(llm.provider_name().startswith("Google"))

    def test_gemini_request_is_fast_and_bounded(self):
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}, clear=True),
            mock.patch(
                "urllib.request.urlopen",
                return_value=FakeResponse(b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'),
            ) as up,
        ):
            llm.complete("hi", max_tokens=300, json_mode=True)
        req = up.call_args[0][0]
        gen = json.loads(req.data)["generationConfig"]
        self.assertEqual(gen["maxOutputTokens"], 300)
        self.assertEqual(gen["responseMimeType"], "application/json")
        self.assertEqual(gen["thinkingConfig"], {"thinkingBudget": 0})
        self.assertLessEqual(up.call_args[1]["timeout"], 15)

    def test_provider_error_is_contained(self):
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}, clear=True),
            mock.patch("urllib.request.urlopen", side_effect=OSError("boom")),
        ):
            self.assertIsNone(llm.complete("hi"))


class ExplainAndAskLlmTests(unittest.TestCase):
    verdict = {"thesis": "60% probability that TCS.NS will outperform.", "probability": 0.6, "direction": "outperform"}
    claims = [{"stance": 1, "text": "Uptrend", "doc_id": "TCS-P1", "agent": "Bull"}]

    def test_valid_llm_explanation_is_used(self):
        with (
            mock.patch.object(explain, "llm", wraps=explain.llm),
            mock.patch(
                "desk.llm.complete", return_value="Trend is up [TCS-P1]. Education only, not investment advice."
            ),
        ):
            out = explain.explain("TCS", self.verdict, self.claims, 0, "en")
        self.assertIn("[TCS-P1]", out["text"])

    def test_llm_explanation_with_unknown_citation_falls_back(self):
        with mock.patch("desk.llm.complete", return_value="Revenue tripled [FAKE-9]."):
            out = explain.explain("TCS", self.verdict, self.claims, 0, "hi")
        self.assertEqual(out["engine"], "template")
        self.assertIn("निवेश सलाह नहीं", out["text"])

    def test_ask_uses_llm_only_with_valid_citations(self):
        ctx = {
            "ticker": "TCS.NS",
            "verdict": self.verdict,
            "claims": self.claims,
            "evidence": [{"id": "TCS-P1", "source": "Yahoo", "text": "above 200-day"}],
        }
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}),
            mock.patch("desk.ask.complete", return_value="It is in an uptrend [TCS-P1]."),
        ):
            self.assertIn("[TCS-P1]", ask("Why?", ctx)["answer"])
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}),
            mock.patch("desk.ask.complete", return_value="Guaranteed profit [X-1]"),
        ):
            self.assertEqual(ask("Why?", ctx)["engine"], "built-in explainer")


class VoiceTests(unittest.TestCase):
    def test_no_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(voice.tts("hi")[0], None)

    def test_language_without_elevenlabs_voice_falls_back(self):
        with (
            mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}),
            mock.patch("urllib.request.urlopen") as up,
        ):
            audio, err = voice.tts("text", "te")
        self.assertIsNone(audio)
        self.assertIn("No ElevenLabs voice", err or "")
        up.assert_not_called()  # no paid call for a language it cannot speak

    def test_success_strips_citations(self):
        with (
            mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}),
            mock.patch("urllib.request.urlopen", return_value=FakeResponse(b"MP3")) as up,
        ):
            audio, err = voice.tts("Uptrend [TCS-P1] continues", "ta")
        self.assertEqual(audio, b"MP3")
        self.assertIsNone(err)
        sent = json.loads(up.call_args[0][0].data)
        self.assertEqual(sent["text"], "Uptrend continues")

    def test_http_error_is_reported(self):
        err = urllib.error.HTTPError("u", 401, "unauthorized", {}, io.BytesIO(b"bad key"))
        with (
            mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}),
            mock.patch("urllib.request.urlopen", side_effect=err),
        ):
            audio, msg = voice.tts("hi")
        self.assertIsNone(audio)
        self.assertIn("401", msg)


if __name__ == "__main__":
    unittest.main()
