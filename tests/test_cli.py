"""Tests for the command line interface."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from timelyfiling.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.rules = os.path.join(self.tmp.name, "rules.json")
        with open(self.rules, "w", encoding="utf-8") as handle:
            handle.write('{"default": {"days": 90}, "payers": [{"payer": "Aetna", "days": 120}]}')
        self.claims = os.path.join(self.tmp.name, "claims.csv")
        with open(self.claims, "w", encoding="utf-8") as handle:
            handle.write("claim_id,payer,service_date\nC-1,Aetna,2026-11-20\nC-2,Aetna,2025-09-01\n")

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_text_success(self):
        code, out, err = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18")
        self.assertEqual(code, 0)
        self.assertIn("1 late", out)
        self.assertEqual(err, "")

    def test_fail_on_late(self):
        code, _, _ = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18", "--fail-on-late")
        self.assertEqual(code, 1)

    def test_fail_on_late_when_clean(self):
        code, _, _ = self.run_cli(self.claims, "--rules", self.rules, "--today", "2025-11-01", "--fail-on-late")
        self.assertEqual(code, 0)

    def test_json_format(self):
        code, out, _ = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18", "--format", "json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["counts"]["claims"], 2)

    def test_markdown_format(self):
        code, out, _ = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18", "--format", "markdown")
        self.assertEqual(code, 0)
        self.assertIn("# timelyfiling", out)

    def test_html_output(self):
        target = os.path.join(self.tmp.name, "report.html")
        code, _, err = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18", "--html", target)
        self.assertEqual(code, 0)
        self.assertIn("wrote", err)
        with open(target, encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("Filing deadlines", page)

    def test_quiet(self):
        code, out, _ = self.run_cli(self.claims, "--rules", self.rules, "--today", "2026-12-18", "--quiet")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_bad_today(self):
        code, _, err = self.run_cli(self.claims, "--rules", self.rules, "--today", "soon")
        self.assertEqual(code, 2)
        self.assertIn("cannot read --today", err)

    def test_missing_rules_file(self):
        code, _, err = self.run_cli(self.claims, "--rules", os.path.join(self.tmp.name, "nope.json"))
        self.assertEqual(code, 2)
        self.assertIn("file not found", err)

    def test_negative_due_soon(self):
        code, _, err = self.run_cli(self.claims, "--rules", self.rules, "--due-soon", "-1")
        self.assertEqual(code, 2)
        self.assertIn("cannot be negative", err)

    def test_unwritable_html(self):
        code, _, err = self.run_cli(self.claims, "--rules", self.rules, "--html", "/nope/x/report.html")
        self.assertEqual(code, 2)
        self.assertIn("cannot write", err)


if __name__ == "__main__":
    unittest.main()
