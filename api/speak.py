"""Vercel Python serverless function: POST /api/speak {text, language} -> audio/mpeg (ElevenLabs).

The ElevenLabs key never leaves the server.
"""

import os
import sys
from http.server import BaseHTTPRequestHandler

# Make the project root importable on Vercel and locally.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from desk.httputil import SECURITY_HEADERS, RequestTooLargeError, read_json, send_json  # noqa: E402
from desk.validation import LANGS  # noqa: E402
from desk.voice import tts  # noqa: E402

MAX_TEXT = 5000


class handler(BaseHTTPRequestHandler):
    """Vercel entry point for /api/speak."""

    def do_GET(self) -> None:
        """Report whether ElevenLabs is configured."""
        send_json(self, 200, {"elevenlabs_configured": bool(os.environ.get("ELEVENLABS_API_KEY"))})

    def do_POST(self) -> None:
        """Validate the text and return MP3 audio, or a JSON error."""
        try:
            req = read_json(self)
        except RequestTooLargeError as exc:
            send_json(self, 413, {"error": str(exc)})
            return
        except ValueError as exc:
            send_json(self, 400, {"error": str(exc)})
            return
        text, lang = req.get("text"), req.get("language", "en")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT or lang not in LANGS:
            send_json(self, 400, {"error": f"'text' (1-{MAX_TEXT} chars) and a supported 'language' required"})
            return
        audio, err = tts(text, lang)
        if not audio:
            err = err or "voice unavailable"
            status = 501 if "not set" in err else 422 if err.startswith("No ElevenLabs voice") else 502
            send_json(self, status, {"error": err})
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(audio)))
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(audio)
