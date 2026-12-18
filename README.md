# timelyfiling

**Codifyre AI** · filing and appeal deadlines per payer, in calendar or business days.

`timelyfiling` turns a list of claims and a small rules file into the one thing a
billing team checks every morning: which claims are late, which are about to be,
and which still have time on the clock. Business-day rules skip weekends and US
federal holidays, including the days the holiday is observed.

Pure Python standard library. No dependencies, no database, no network.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-timelyfiling.git
cd codifyre-ai-timelyfiling

python3 -m timelyfiling examples/claims.csv --rules examples/rules.json --today 2026-12-18
```

Real output:

```
timelyfiling 0.1.0
today: 2026-12-18  rules: examples/rules.json
6 claims: 2 late, 1 due soon, 3 open

late (2)
  C-1004  Aetna  service 2025-09-01  deadline 2025-12-30  353 days late  (120 calendar days)
  C-1006  Medicare  service 2025-06-10  deadline 2026-06-10  191 days late  (365 calendar days)

due soon (1)
  C-1005  Cigna  service 2026-09-25  deadline 2026-12-24  6 days left  (90 calendar days)

open (3)
  C-1002  Medicare  service 2026-01-15  deadline 2027-01-15  28 days left  (365 calendar days)
  C-1003  UnitedHealthcare  service 2026-11-02  deadline 2027-02-01  45 days left  (60 business days)
  C-1001  Aetna  service 2026-11-20  deadline 2027-03-20  92 days left  (120 calendar days)
```

Add an HTML dashboard for the morning huddle:

```bash
python3 -m timelyfiling examples/claims.csv --rules examples/rules.json --html report.html
```

`report.html` is one file: cards for claims, late, due soon and open, then a
table of every claim with its rule, deadline, days left and a status badge.
Light by default with a dark toggle remembered in `localStorage` inside a
`try/catch`. All CSS and JavaScript is inline; the only external request is the
Geist font from Google Fonts, which falls back to the system sans stack offline.

## The input files

**Claims** (CSV, header required):

```csv
claim_id,payer,service_date,billed
C-1001,Aetna,2026-11-20,4800.00
```

`claim_id`, `payer` and `service_date` are required; `billed` is optional and
only carried through. Dates may be `YYYY-MM-DD`, `MM/DD/YYYY`, `MM-DD-YYYY`,
`18 Dec 2026` or `Dec 18 2026`.

**Rules** (JSON): a default rule plus one rule per payer.

```json
{
  "default": { "days": 90, "basis": "calendar", "kind": "initial" },
  "payers": [
    { "payer": "Aetna", "days": 120, "basis": "calendar", "kind": "initial" },
    { "payer": "UnitedHealthcare", "days": 60, "basis": "business", "kind": "appeal" }
  ]
}
```

`basis` is `calendar` or `business`. `business` counts only Monday to Friday
days that are not a US federal holiday, with the observed-date rule: a holiday
on a Saturday is observed on the Friday before, one on a Sunday on the Monday
after. A payer with no rule falls back to `default`; with no default either, the
run stops with an error rather than guessing.

Deadline arithmetic: the service date is day zero, the deadline is that date
plus the rule's days.

## Options

| Option | What it does |
| --- | --- |
| `--rules FILE` | JSON rules file (required) |
| `--today YYYY-MM-DD` | date to measure from (default: today) |
| `--due-soon N` | days left that count as due soon (default `14`) |
| `--format text\|json\|markdown` | report on stdout (default `text`) |
| `--html FILE` | also write the single-file HTML dashboard |
| `--limit N` | rows per section in text (default `0` = all) |
| `--fail-on-late` | exit `1` when any claim is past its deadline |
| `--quiet` | print nothing on success |

Exit codes: `0` every claim still has time (or `--fail-on-late` was not passed),
`1` at least one claim is late and `--fail-on-late` was passed, `2` a file could
not be read or an argument was invalid.

## In CI

```bash
python3 -m timelyfiling claims.csv --rules rules.json --fail-on-late
```

The job fails the moment a claim slips past its filing window, and the text
report says which one.

## What is checked

- **Holidays**: the eleven US federal holidays, computed by rule for any year,
  with the observed-date shift.
- **Rules**: missing file, malformed JSON, a non-numeric or negative `days`, an
  unknown `basis`, a payer with no rule and no default.
- **Claims**: missing columns, an unreadable date, a non-numeric `billed`, a row
  with no `claim_id` or `payer`, an empty file.
- **Output**: text, JSON, markdown and the HTML dashboard, including escaping of
  a payer name that contains markup.

## Install

```bash
python3 -m pip install -e .
timelyfiling examples/claims.csv --rules examples/rules.json
```

Python 3.9 or newer.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

51 tests cover the holiday calendar and observed dates, business-day counting
across weekends and holidays, date parsing, rule loading, claim loading, the
late / due soon / open states, the three text formats, the HTML dashboard and
every CLI exit code.

## A note on the dates

This is a planning aid, not legal advice. Payer rules change; confirm the
current timely-filing window with each payer before you rely on a date.

## License

MIT, Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).
