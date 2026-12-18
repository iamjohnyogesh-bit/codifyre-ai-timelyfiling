"""Command line entry point for timelyfiling."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from typing import Optional, Sequence

from . import __version__
from .deadline import ClaimError, RuleError, assess, load_claims, load_rules, parse_date
from .report import build_html, render_json, render_markdown, render_text

PROG = "timelyfiling"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Filing and appeal deadlines per payer, in calendar or business days, with holidays.",
        epilog="Example: timelyfiling examples/claims.csv --rules examples/rules.json --today 2026-12-18",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("claims", help="CSV with claim_id, payer, service_date and optional billed")
    parser.add_argument("--rules", required=True, help="JSON rules file: default rule plus per-payer rules")
    parser.add_argument("--today", default=None, metavar="YYYY-MM-DD",
                        help="date to measure from (default: today)")
    parser.add_argument("--due-soon", type=int, default=14, metavar="N",
                        help="days left that count as due soon (default 14)")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text",
                        help="report format on stdout (default text)")
    parser.add_argument("--html", dest="html_path", default=None, metavar="FILE",
                        help="also write a single-file HTML dashboard")
    parser.add_argument("--limit", type=int, default=0, metavar="N",
                        help="rows shown per section in text (default 0 = all)")
    parser.add_argument("--fail-on-late", action="store_true",
                        help="exit 1 when any claim is past its deadline")
    parser.add_argument("--quiet", action="store_true", help="print nothing on success")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    if args.due_soon < 0:
        print("error: --due-soon cannot be negative", file=sys.stderr)
        return 2
    if args.limit < 0:
        print("error: --limit cannot be negative", file=sys.stderr)
        return 2

    try:
        today = parse_date(args.today, "--today") if args.today else dt.date.today()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        rules = load_rules(args.rules)
        claims = load_claims(args.claims)
        results = assess(claims, rules, today, due_soon_days=args.due_soon)
    except (RuleError, ClaimError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        if args.format == "json":
            print(render_json(results, today))
        elif args.format == "markdown":
            print(render_markdown(results, today, args.rules))
        else:
            print(render_text(results, today, args.rules, limit=args.limit))

    if args.html_path:
        try:
            with open(args.html_path, "w", encoding="utf-8") as handle:
                handle.write(build_html(results, today, args.rules))
        except OSError as exc:
            print(f"error: cannot write {args.html_path}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {args.html_path}", file=sys.stderr)

    if args.fail_on_late and any(item.late for item in results):
        return 1
    return 0
