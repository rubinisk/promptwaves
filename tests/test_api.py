import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer

from api.analyze import handler as analyze_handler
from api.speak import handler as speak_handler
from tests.helpers import offline


def serve(h):
    class Quiet(h):
        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}"


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class ApiTests(unittest.TestCase):
    def test_health_and_analyze(self):
        srv, url = serve(analyze_handler)
        try:
            with urllib.request.urlopen(url) as r:
                self.assertEqual(json.loads(r.read())["status"], "ok")
            with offline():
                code, body = post(url, {"tickers": ["TCS"], "language": "en"})
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(body)["tickers"][0]["ticker"], "TCS.NS")
            code, body = post(url, {"mode": "ask", "question": "What is beta?", "context": {}})
            self.assertIn("Beta", json.loads(body)["answer"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_bad_requests_are_rejected_safely(self):
        srv, url = serve(analyze_handler)
        try:
            self.assertEqual(post(url, {"tickers": ["RELIANCE; DROP"]})[0], 400)
            self.assertEqual(post(url, {"mode": "admin"})[0], 400)
            req = urllib.request.Request(url, data=b"{not json", headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 400)
            self.assertEqual(ctx.exception.headers["X-Content-Type-Options"], "nosniff")
            big = urllib.request.Request(url, data=b"{}", headers={"Content-Length": str(10**8)})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(big, timeout=10)
            self.assertEqual(ctx.exception.code, 413)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_speak_without_key_returns_501(self):
        srv, url = serve(speak_handler)
        try:
            code, body = post(url, {"text": "hello"})
            self.assertEqual(code, 501)
            code, body = post(url, {"text": "hello", "language": "kn"})
            self.assertEqual(code, 422)  # browser speech is used for this language
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
