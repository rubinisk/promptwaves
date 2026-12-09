"""Static checks that keep the UI accessible and CSP-safe (run in CI, no browser needed)."""

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
JS = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "static" / "js").glob("*.js")))


class _Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.label_for, self.inline_scripts = [], set(), 0
        self._in_script_without_src = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag == "label" and a.get("for"):
            self.label_for.add(a["for"])
        if tag == "script" and "src" not in a:
            self._in_script_without_src = True

    def handle_data(self, data):
        if self._in_script_without_src and data.strip():
            self.inline_scripts += 1

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script_without_src = False


class FrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _Collect()
        cls.doc.feed(HTML)

    def test_document_language_and_landmarks(self):
        self.assertRegex(HTML, r'<html lang="en">')
        names = [t for t, _ in self.doc.tags]
        for landmark in ("header", "main", "aside", "h1"):
            self.assertIn(landmark, names)
        self.assertIn('href="#out"', HTML, "skip link missing")

    def test_every_form_control_has_a_label(self):
        for tag, a in self.doc.tags:
            if tag in ("input", "select", "textarea") and a.get("type") != "hidden":
                with self.subTest(id=a.get("id")):
                    self.assertTrue(a.get("id") in self.doc.label_for or a.get("aria-label"), f"{tag}#{a.get('id')}")

    def test_buttons_have_explicit_type(self):
        for tag, a in self.doc.tags:
            if tag == "button":
                self.assertEqual(a.get("type"), "button")

    def test_no_inline_scripts_or_handlers(self):
        self.assertEqual(self.doc.inline_scripts, 0)
        self.assertIsNone(re.search(r"\son(click|change|keydown|load|input)=", HTML + JS))

    def test_dynamic_content_is_escaped(self):
        self.assertIn("export const esc", JS)
        self.assertIn('type="module"', HTML)
        self.assertNotIn("eval(", JS)
        self.assertNotIn("document.write", JS)

    def test_csp_forbids_inline_script(self):
        cfg = json.loads((ROOT / "vercel.json").read_text())
        headers = {h["key"]: h["value"] for h in cfg["headers"][0]["headers"]}
        csp = headers["Content-Security-Policy"]
        script_src = re.search(r"script-src ([^;]+)", csp).group(1)
        self.assertNotIn("unsafe-inline", script_src)
        self.assertNotIn("unsafe-eval", script_src)
        self.assertIn("frame-ancestors 'none'", csp)
        for h in ("X-Content-Type-Options", "Referrer-Policy", "Permissions-Policy"):
            self.assertIn(h, headers)


if __name__ == "__main__":
    unittest.main()
