"""Tests for the text, JSON, markdown and HTML reports."""

import datetime as dt
import json
import os
import re
import tempfile
import unittest

from timelyfiling.deadline import assess, load_claims, load_rules
from timelyfiling.report import build_html, counts, render_json, render_markdown, render_text


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        rules = os.path.join(self.tmp.name, "rules.json")
        with open(rules, "w", encoding="utf-8") as handle:
            handle.write('{"default": {"days": 90}, "payers": [{"payer": "Aetna", "days": 120}]}')
        claims = os.path.join(self.tmp.name, "claims.csv")
        with open(claims, "w", encoding="utf-8") as handle:
            handle.write(
                "claim_id,payer,service_date\n"
                "C-1,Aetna,2026-11-20\n"
                "C-2,<script>alert(1)</script>,2026-09-25\n"
                "C-3,Aetna,2025-09-01\n"
            )
        self.claims = load_claims(claims)
        self.rules = load_rules(rules)
        self.results = assess(self.claims, self.rules, dt.date(2026, 12, 18))
        self.today = dt.date(2026, 12, 18)

    def test_counts(self):
        tally = counts(self.results)
        self.assertEqual(tally["late"], 1)
        self.assertEqual(tally["due soon"], 1)
        self.assertEqual(tally["open"], 1)

    def test_text_report(self):
        text = render_text(self.results, self.today, "rules.json")
        self.assertIn("timelyfiling", text)
        self.assertIn("3 claims: 1 late, 1 due soon, 1 open", text)
        self.assertIn("353 days late", text)
        self.assertIn("6 days left", text)
        self.assertIn("120 calendar days", text)

    def test_text_due_today(self):
        on_the_day = assess(self.claims, self.rules, dt.date(2026, 12, 24))
        self.assertIn("due today", render_text(on_the_day, dt.date(2026, 12, 24)))

    def test_text_limit(self):
        text = render_text(self.results, self.today, limit=1)
        self.assertIn("late (1)", text)
        self.assertIn("open (1)", text)

    def test_json_report(self):
        payload = json.loads(render_json(self.results, self.today))
        self.assertEqual(payload["tool"], "timelyfiling")
        self.assertEqual(payload["counts"]["claims"], 3)
        self.assertEqual(payload["claims"][0]["state"], "late")
        self.assertEqual(payload["claims"][0]["rule"]["days"], 120)

    def test_markdown_report(self):
        markdown = render_markdown(self.results, self.today, "rules.json")
        self.assertIn("| claims | late | due soon | open |", markdown)
        self.assertIn("| C-1 | Aetna |", markdown)

    def test_html_shell(self):
        page = build_html(self.results, self.today, "rules.json", generated_at=dt.datetime(2026, 12, 18, 9, 30))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", page)
        self.assertIn("2026-12-18 09:30", page)
        self.assertIn("MIT licensed", page)
        self.assertIn("not legal advice", page)

    def test_html_theme_toggle(self):
        page = build_html(self.results, self.today)
        self.assertIn('id="theme-toggle"', page)
        self.assertIn("localStorage", page)
        self.assertIn("classList.toggle", page)
        self.assertNotIn('<body class="dark"', page)

    def test_html_escapes_payer(self):
        page = build_html(self.results, self.today)
        self.assertNotIn("<script>alert(1)", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_html_external_assets_are_fonts_only(self):
        page = build_html(self.results, self.today)
        self.assertNotIn("@import", page)
        self.assertNotIn('src="http', page)
        for href in re.findall(r'<link[^>]+href="([^"]+)"', page):
            host = href.split("//")[-1].split("/")[0]
            self.assertIn(host, ("fonts.googleapis.com", "fonts.gstatic.com"), href)

    def test_html_badges(self):
        page = build_html(self.results, self.today)
        self.assertIn('badge high', page)
        self.assertIn('badge medium', page)
        self.assertIn('badge low', page)


if __name__ == "__main__":
    unittest.main()
