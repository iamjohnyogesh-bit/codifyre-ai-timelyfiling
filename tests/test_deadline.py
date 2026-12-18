"""Tests for holidays, rules, claims and the deadline math."""

import datetime as dt
import json
import os
import tempfile
import unittest

from timelyfiling.deadline import (
    ClaimError,
    RuleError,
    add_days,
    assess,
    load_claims,
    load_rules,
    parse_date,
    rule_for,
)
from timelyfiling.holidays import holiday_calendar, is_business_day, nth_weekday, observed, us_federal_holidays

D = dt.date


class HolidayTests(unittest.TestCase):
    def test_nth_weekday(self):
        self.assertEqual(nth_weekday(2026, 11, 3, 4), D(2026, 11, 26))  # Thanksgiving
        self.assertEqual(nth_weekday(2026, 5, 0, -1), D(2026, 5, 25))  # Memorial Day
        self.assertEqual(nth_weekday(2026, 1, 0, 3), D(2026, 1, 19))  # MLK Day
        self.assertEqual(nth_weekday(2026, 9, 0, 1), D(2026, 9, 7))  # Labor Day

    def test_observed_shifts_weekend_holidays(self):
        self.assertEqual(observed(D(2026, 7, 4)), D(2026, 7, 3))  # Saturday to Friday
        self.assertEqual(observed(D(2027, 6, 19)), D(2027, 6, 18))  # Saturday to Friday
        self.assertEqual(observed(D(2026, 12, 25)), D(2026, 12, 25))
        self.assertEqual(observed(D(2027, 1, 2)), D(2027, 1, 1))  # Saturday to Friday

    def test_calendar_marks_observed_days(self):
        calendar = us_federal_holidays(2026)
        self.assertIn(D(2026, 7, 3), calendar)
        self.assertIn("observed", calendar[D(2026, 7, 3)])
        self.assertIn(D(2026, 11, 26), calendar)
        self.assertEqual(len(calendar), 11)

    def test_business_days(self):
        calendar = holiday_calendar([2026])
        self.assertFalse(is_business_day(D(2026, 12, 19), calendar))  # Saturday
        self.assertFalse(is_business_day(D(2026, 12, 25), calendar))  # Christmas
        self.assertTrue(is_business_day(D(2026, 12, 24), calendar))


class DateMathTests(unittest.TestCase):
    def setUp(self):
        self.calendar = holiday_calendar([2025, 2026, 2027])

    def test_calendar_days(self):
        self.assertEqual(add_days(D(2026, 11, 20), 120, "calendar"), D(2027, 3, 20))

    def test_business_days_skip_weekend(self):
        self.assertEqual(add_days(D(2026, 12, 18), 1, "business", self.calendar), D(2026, 12, 21))

    def test_business_days_skip_holiday(self):
        self.assertEqual(add_days(D(2026, 12, 23), 2, "business", self.calendar), D(2026, 12, 28))

    def test_zero_days(self):
        self.assertEqual(add_days(D(2026, 12, 18), 0, "business", self.calendar), D(2026, 12, 18))

    def test_bad_basis_and_negative_days(self):
        with self.assertRaises(ValueError):
            add_days(D(2026, 1, 1), 5, "fortnights")
        with self.assertRaises(ValueError):
            add_days(D(2026, 1, 1), -1, "calendar")

    def test_parse_date_formats(self):
        self.assertEqual(parse_date("2026-12-18"), D(2026, 12, 18))
        self.assertEqual(parse_date("12/18/2026"), D(2026, 12, 18))
        self.assertEqual(parse_date("18 Dec 2026"), D(2026, 12, 18))
        with self.assertRaises(ValueError):
            parse_date("next tuesday")


class RulesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def write(self, name, payload):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            if isinstance(payload, str):
                handle.write(payload)
            else:
                json.dump(payload, handle)
        return path

    def test_load_rules(self):
        path = self.write("rules.json", {
            "default": {"days": 90, "basis": "calendar"},
            "payers": [{"payer": "Aetna", "days": 120, "basis": "calendar"},
                       {"payer": "United", "days": 60, "basis": "business", "kind": "appeal"}],
        })
        rules = load_rules(path)
        self.assertEqual(rules["aetna"].days, 120)
        self.assertEqual(rules["united"].basis, "business")
        self.assertEqual(rules["united"].kind, "appeal")
        self.assertEqual(rule_for(rules, "AETNA").days, 120)
        self.assertEqual(rule_for(rules, "Unknown").days, 90)

    def test_rule_describe(self):
        path = self.write("rules.json", {"payers": [{"payer": "X", "days": 30, "basis": "business"}]})
        self.assertEqual(rule_for(load_rules(path), "x").describe(), "30 business days")

    def test_missing_file(self):
        with self.assertRaises(RuleError):
            load_rules(os.path.join(self.dir, "nope.json"))

    def test_bad_json(self):
        path = self.write("bad.json", "{not json")
        with self.assertRaises(RuleError):
            load_rules(path)

    def test_bad_days(self):
        path = self.write("rules.json", {"payers": [{"payer": "X", "days": "lots"}]})
        with self.assertRaises(RuleError):
            load_rules(path)

    def test_bad_basis(self):
        path = self.write("rules.json", {"payers": [{"payer": "X", "days": 30, "basis": "moon"}]})
        with self.assertRaises(RuleError):
            load_rules(path)

    def test_no_rule_for_payer(self):
        path = self.write("rules.json", {"payers": [{"payer": "X", "days": 30}]})
        with self.assertRaises(RuleError):
            rule_for(load_rules(path), "Y")

    def test_empty_rules(self):
        path = self.write("rules.json", {})
        with self.assertRaises(RuleError):
            load_rules(path)


class ClaimsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def write(self, text, name="claims.csv"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_load_claims(self):
        path = self.write("claim_id,payer,service_date,billed\nC-1,Aetna,2026-11-20,\"4,800.00\"\n")
        claims = load_claims(path)
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0].claim_id, "C-1")
        self.assertEqual(claims[0].service_date, D(2026, 11, 20))
        self.assertEqual(claims[0].billed, 4800.0)

    def test_missing_columns(self):
        path = self.write("claim_id,payer\nC-1,Aetna\n")
        with self.assertRaises(ClaimError) as caught:
            load_claims(path)
        self.assertIn("service_date", str(caught.exception))

    def test_bad_date(self):
        path = self.write("claim_id,payer,service_date\nC-1,Aetna,soon\n")
        with self.assertRaises(ClaimError) as caught:
            load_claims(path)
        self.assertIn("row 2", str(caught.exception))

    def test_bad_billed(self):
        path = self.write("claim_id,payer,service_date,billed\nC-1,Aetna,2026-11-20,lots\n")
        with self.assertRaises(ClaimError):
            load_claims(path)

    def test_missing_claim_id(self):
        path = self.write("claim_id,payer,service_date\n,Aetna,2026-11-20\n")
        with self.assertRaises(ClaimError):
            load_claims(path)

    def test_empty_file(self):
        path = self.write("")
        with self.assertRaises(ClaimError):
            load_claims(path)

    def test_missing_file(self):
        with self.assertRaises(ClaimError):
            load_claims(os.path.join(self.dir, "nope.csv"))


class AssessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name
        rules_path = os.path.join(self.dir, "rules.json")
        with open(rules_path, "w", encoding="utf-8") as handle:
            json.dump({"default": {"days": 90}, "payers": [
                {"payer": "Aetna", "days": 120},
                {"payer": "United", "days": 60, "basis": "business"},
            ]}, handle)
        claims_path = os.path.join(self.dir, "claims.csv")
        with open(claims_path, "w", encoding="utf-8") as handle:
            handle.write(
                "claim_id,payer,service_date\n"
                "C-1,Aetna,2026-11-20\n"
                "C-2,United,2026-11-02\n"
                "C-3,Cigna,2026-09-25\n"
                "C-4,Aetna,2025-09-01\n"
            )
        self.rules = load_rules(rules_path)
        self.claims = load_claims(claims_path)

    def test_states(self):
        results = assess(self.claims, self.rules, D(2026, 12, 18))
        states = {item.claim.claim_id: item.state for item in results}
        self.assertEqual(states["C-1"], "open")
        self.assertEqual(states["C-3"], "due soon")
        self.assertEqual(states["C-4"], "late")

    def test_days_left(self):
        results = {item.claim.claim_id: item for item in assess(self.claims, self.rules, D(2026, 12, 18))}
        self.assertEqual(results["C-4"].days_left, (D(2025, 12, 30) - D(2026, 12, 18)).days)
        self.assertTrue(results["C-4"].late)

    def test_sorted_by_deadline(self):
        results = assess(self.claims, self.rules, D(2026, 12, 18))
        deadlines = [item.deadline for item in results]
        self.assertEqual(deadlines, sorted(deadlines))

    def test_due_soon_window(self):
        results = {item.claim.claim_id: item for item in assess(self.claims, self.rules, D(2026, 12, 18), due_soon_days=0)}
        self.assertEqual(results["C-3"].state, "open")


if __name__ == "__main__":
    unittest.main()
