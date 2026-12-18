"""Payer rules, claim rows and the deadline math that joins them."""

from __future__ import annotations

import csv
import datetime as dt
import json
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from .holidays import Date, holiday_calendar, is_business_day

CALENDAR = "calendar"
BUSINESS = "business"
BASES = (CALENDAR, BUSINESS)

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%d %b %Y", "%b %d %Y")


class RuleError(ValueError):
    """The rules file is missing or malformed."""


class ClaimError(ValueError):
    """The claims file is missing, malformed, or has a bad row."""


@dataclass
class Rule:
    """How long a payer gives you to file or appeal."""

    payer: str
    days: int
    basis: str = CALENDAR
    kind: str = "initial"
    notes: str = ""

    def describe(self) -> str:
        unit = "calendar days" if self.basis == CALENDAR else "business days"
        return f"{self.days} {unit}"


@dataclass
class Claim:
    """One claim, as read from the input file."""

    claim_id: str
    payer: str
    service_date: Date
    billed: Optional[float] = None
    row: int = 0


@dataclass
class Assessment:
    """A claim measured against its payer rule."""

    claim: Claim
    rule: Rule
    deadline: Date
    days_left: int
    state: str
    due_soon_days: int = 14

    @property
    def late(self) -> bool:
        return self.state == "late"


def parse_date(text: str, what: str = "date") -> Date:
    value = (text or "").strip()
    for pattern in DATE_FORMATS:
        try:
            return dt.datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    raise ValueError(f"cannot read {what} {value!r}; use YYYY-MM-DD")


def add_days(start: Date, days: int, basis: str, holidays: Optional[Dict[Date, str]] = None) -> Date:
    """Deadline = start + days. Business days skip weekends and holidays."""

    if days < 0:
        raise ValueError("days cannot be negative")
    if basis not in BASES:
        raise ValueError(f"basis must be one of {', '.join(BASES)}, not {basis!r}")
    if basis == CALENDAR:
        return start + dt.timedelta(days=days)
    current = start
    remaining = days
    while remaining > 0:
        current += dt.timedelta(days=1)
        if is_business_day(current, holidays):
            remaining -= 1
    return current


def load_rules(path: str) -> Dict[str, Rule]:
    """Read a rules JSON file: {"default": {...}, "payers": [{...}, ...]}."""

    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except FileNotFoundError:
        raise RuleError(f"{path}: file not found") from None
    except json.JSONDecodeError as exc:
        raise RuleError(f"{path}: not valid JSON ({exc.msg})") from None
    if not isinstance(payload, dict):
        raise RuleError(f"{path}: expected a JSON object")

    rules: Dict[str, Rule] = {}
    default = payload.get("default")
    if default is not None:
        rules[""] = _rule_from(default, "default", path)
    payers = payload.get("payers", [])
    if not isinstance(payers, list):
        raise RuleError(f"{path}: 'payers' must be a list")
    for index, item in enumerate(payers, start=1):
        rule = _rule_from(item, f"payers[{index}]", path)
        rules[rule.payer.strip().lower()] = rule
    if not rules:
        raise RuleError(f"{path}: no rules found")
    return rules


def _rule_from(item: object, where: str, path: str) -> Rule:
    if not isinstance(item, dict):
        raise RuleError(f"{path}: {where} must be an object")
    name = str(item.get("payer", ""))
    if where != "default" and not name.strip():
        raise RuleError(f"{path}: {where} is missing 'payer'")
    days = item.get("days")
    if not isinstance(days, int) or isinstance(days, bool) or days < 0:
        raise RuleError(f"{path}: {where} needs a whole number of days")
    basis = str(item.get("basis", CALENDAR)).strip().lower()
    if basis not in BASES:
        raise RuleError(f"{path}: {where} basis must be calendar or business")
    return Rule(
        payer=name,
        days=days,
        basis=basis,
        kind=str(item.get("kind", "initial")).strip().lower() or "initial",
        notes=str(item.get("notes", "")),
    )


def rule_for(rules: Dict[str, Rule], payer: str) -> Rule:
    """Exact payer match first, then the default rule."""

    key = (payer or "").strip().lower()
    if key in rules:
        return rules[key]
    if "" in rules:
        return rules[""]
    raise RuleError(f"no rule for payer {payer!r} and no default rule in the rules file")


def load_claims(path: str) -> List[Claim]:
    """Read claims: claim_id, payer, service_date, optional billed."""

    try:
        handle = open(path, "r", encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        raise ClaimError(f"{path}: file not found") from None
    except IsADirectoryError:
        raise ClaimError(f"{path}: is a directory") from None
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ClaimError(f"{path}: file is empty")
        fields = [name.strip() for name in reader.fieldnames]
        reader.fieldnames = fields
        missing = [name for name in ("claim_id", "payer", "service_date") if name not in fields]
        if missing:
            raise ClaimError(f"{path}: missing column(s) {', '.join(missing)}")
        claims: List[Claim] = []
        for number, row in enumerate(reader, start=2):
            if not any((value or "").strip() for value in row.values() if isinstance(value, str)):
                continue
            claim_id = (row.get("claim_id") or "").strip()
            payer = (row.get("payer") or "").strip()
            if not claim_id:
                raise ClaimError(f"{path}: row {number} has no claim_id")
            if not payer:
                raise ClaimError(f"{path}: row {number} has no payer")
            try:
                service_date = parse_date(row.get("service_date") or "", "service_date")
            except ValueError as exc:
                raise ClaimError(f"{path}: row {number}: {exc}") from None
            billed: Optional[float] = None
            raw_billed = (row.get("billed") or "").strip()
            if raw_billed:
                try:
                    billed = float(raw_billed.replace(",", "").replace("$", ""))
                except ValueError:
                    raise ClaimError(f"{path}: row {number}: billed {raw_billed!r} is not a number") from None
            claims.append(Claim(claim_id=claim_id, payer=payer, service_date=service_date, billed=billed, row=number))
    if not claims:
        raise ClaimError(f"{path}: no claims found")
    return claims


def assess(
    claims: Sequence[Claim],
    rules: Dict[str, Rule],
    today: Date,
    due_soon_days: int = 14,
    holidays: Optional[Dict[Date, str]] = None,
) -> List[Assessment]:
    """Measure every claim against its rule and today's date."""

    if due_soon_days < 0:
        raise ValueError("due_soon_days cannot be negative")
    years = {claim.service_date.year for claim in claims} | {today.year}
    calendar = holidays if holidays is not None else holiday_calendar(range(min(years) - 1, max(years) + 2))
    results: List[Assessment] = []
    for claim in claims:
        rule = rule_for(rules, claim.payer)
        deadline = add_days(claim.service_date, rule.days, rule.basis, calendar)
        days_left = (deadline - today).days
        if days_left < 0:
            state = "late"
        elif days_left <= due_soon_days:
            state = "due soon"
        else:
            state = "open"
        results.append(
            Assessment(claim=claim, rule=rule, deadline=deadline, days_left=days_left, state=state, due_soon_days=due_soon_days)
        )
    results.sort(key=lambda item: (item.deadline, item.claim.claim_id))
    return results
