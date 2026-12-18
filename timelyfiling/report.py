"""Render deadline assessments as text, JSON, markdown or a single-file HTML dashboard."""

from __future__ import annotations

import datetime as dt
import html
import json
from typing import Dict, List, Optional, Sequence

from . import __version__
from .deadline import Assessment

STATE_ORDER = ("late", "due soon", "open")

_CSS = """
*{box-sizing:border-box}
body{margin:0}
.brand{display:flex;align-items:center;gap:12px}
.logo{display:flex;align-items:center;justify-content:center}
.spacer{flex:1}
.toggle{font-family:inherit}
.scroll{overflow-x:auto}
table{width:100%}
th,td{text-align:left}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.num{font-variant-numeric:tabular-nums}

/* ---- Codifyre AI · craft pass ---------------------------------------------
   Light-first craft layer. Off-white canvas, flat white surfaces with no
   border and no shadow (separation is the surface step alone), one accent,
   Geist type with tracking that tightens as size grows, a 4/8/16/24/32/48
   spacing rhythm, pill controls, tabular numerals, visible focus.
   Codifyre name, logo and data stay as they are; only the craft changes.
   Appended after each dashboard's own CSS so it wins on equal specificity.
   -------------------------------------------------------------------------- */
:root{
  color-scheme:light;
  --canvas:#f6f6f4; --surface:#ffffff; --fill:#f0f0ee;
  --text:#0e0e0e; --secondary:#6b6b6b; --border:#e4e4e2;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.18);
  --ok:#1a7f37; --warn:#9a6700; --bad:#c02b1d;
  /* aliases: the dashboard CSS and markup already speak these names */
  --bg:var(--canvas); --panel:var(--surface); --panel2:var(--fill); --panel-2:var(--fill);
  --border-subtle:var(--border); --muted:var(--secondary);
  --high:#c02b1d; --medium:#9a6700; --low:#6b6b6b;
  --brand:var(--accent); --brand-2:var(--accent);
  --radius-card:24px; --radius-pill:999px; --radius-sm:12px;
  --space-1:4px; --space-2:8px; --space-3:16px; --space-4:24px; --space-5:32px; --space-6:48px;
  --shadow:none;
  --font-sans:"Geist",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
body.dark{
  color-scheme:dark;
  --canvas:#0e0e0e; --surface:#161616; --fill:#1e1e1c;
  --text:#f6f6f4; --secondary:#9b9b96; --border:#2a2a28;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.2);
  --ok:#5fbf7a; --warn:#e0b341; --bad:#f2726a;
  --high:#f2726a; --medium:#e0b341; --low:#9b9b96;
  --shadow:none;
}
html,body{background:var(--canvas);}
body{
  font-family:var(--font-sans); font-size:16px; line-height:24px; letter-spacing:-.16px;
  color:var(--text); -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  transition:background-color .2s ease,color .2s ease;
}
.wrap{max-width:1200px; margin:0 auto; padding:0 20px 96px;}
/* top bar: one hairline, generous air */
.topbar{display:flex; align-items:center; gap:12px; padding:28px 0 24px; border-bottom:1px solid var(--border); margin-bottom:48px;}
.brand{gap:12px;}
.logo{width:36px; height:36px; border-radius:12px; background:var(--accent); color:var(--accent-ink);
  font-size:16px; font-weight:600; letter-spacing:-.03em; box-shadow:none;}
.brand-name{font-size:16px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
.brand-sub{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px;}
/* controls: pill, quiet hover, visible focus */
.toggle,.btn,button.toggle{
  border:1px solid var(--border); background:var(--surface); color:var(--text);
  border-radius:var(--radius-pill); padding:8px 16px; font-size:14px; line-height:20px;
  font-weight:500; letter-spacing:-.14px; font-family:inherit; cursor:pointer;
  transition:background-color .18s ease,border-color .18s ease,color .18s ease;
}
.toggle:hover,.btn:hover{background:var(--fill); border-color:var(--border);}
:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:12px;}
/* display and section type: weight 500, tracking tightens with size */
h1{font-size:clamp(2rem,4.4vw,3.25rem); line-height:1.05; font-weight:500; letter-spacing:-.04em; margin:0 0 12px;}
.sub{color:var(--secondary); font-size:16px; line-height:24px; letter-spacing:-.16px; margin:0 0 32px; font-variant-numeric:tabular-nums;}
section{margin-bottom:48px;}
section>h2,section h2{font-size:1.5rem; line-height:1.15; font-weight:500; letter-spacing:-.03em;
  text-transform:none; color:var(--text); margin:0 0 20px;}
h3{font-size:17px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
a{color:inherit; text-decoration:underline; text-underline-offset:3px; text-decoration-thickness:1px;
  text-decoration-color:var(--border);}
a:hover{text-decoration-color:var(--text);}
/* stat cards: flat white on off-white, no border, no shadow */
.grid{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin-bottom:48px;}
@media (max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));}}
.card,.panel,.group,.issue,.day,.stat{
  background:var(--surface); border:none; border-radius:var(--radius-card); box-shadow:none;
}
.card{padding:24px 24px 22px;}
.card .k{font-size:11px; line-height:16px; font-weight:600; text-transform:uppercase; letter-spacing:.09em; color:var(--secondary);}
.card .v{font-size:2rem; line-height:1.1; font-weight:500; letter-spacing:-.03em; margin:12px 0 4px; font-variant-numeric:tabular-nums;}
.card .n{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px; overflow-wrap:anywhere;}
/* panels */
.panel{overflow:hidden; margin-bottom:16px;}
.panel h3{margin:0; padding:20px 24px; background:transparent; border-bottom:1px solid var(--border);
  display:flex; gap:12px; align-items:center; flex-wrap:wrap;}
.panel h3 .muted{color:var(--secondary); font-weight:400; font-size:13px; line-height:20px; letter-spacing:-.13px;}
/* tables: hairline rows, tabular figures, no vertical rules */
table{width:100%; border-collapse:collapse; font-size:14px; line-height:22px;}
th,td{text-align:left; padding:12px 24px; border-bottom:1px solid var(--border); white-space:nowrap;
  font-variant-numeric:tabular-nums;}
th{background:transparent; color:var(--secondary); font-size:11px; line-height:16px; font-weight:600;
  text-transform:uppercase; letter-spacing:.09em; border-bottom:1px solid var(--border);}
tbody tr{transition:background-color .15s ease;}
tbody tr:hover td{background:var(--fill);}
tbody tr:last-child td{border-bottom:none;}
.mono,code,pre{font-family:var(--font-mono);}
td.mono{font-size:13px; letter-spacing:-.1px;}
.note{padding:12px 24px; color:var(--secondary); font-size:13px; line-height:20px; letter-spacing:-.13px;
  border-top:1px solid var(--border);}
.panel>.note:first-child{border-top:none;}
.sample{border-top:1px solid var(--border);}
/* pills */
.tag,.badge,.chip{display:inline-flex; align-items:center; height:22px; padding:0 10px;
  border-radius:var(--radius-pill); border:none; background:var(--fill); color:var(--text);
  font-size:11px; line-height:16px; font-weight:500; letter-spacing:.02em; text-transform:none;}
.tag.pk{background:var(--accent); color:var(--accent-ink); font-weight:600; letter-spacing:.04em;}
.badge.high{background:rgba(192,43,29,.12); color:var(--high);}
.badge.medium{background:rgba(154,103,0,.12); color:var(--medium);}
.badge.low{background:var(--fill); color:var(--secondary);}
.chip{background:var(--fill); color:var(--text);}
.null{color:var(--secondary); font-style:normal;}
.scroll{overflow-x:auto;}
.track,.bar,.meter{border-radius:var(--radius-pill); background:var(--fill); overflow:hidden;}
.track>i,.bar>i,.meter>i{border-radius:var(--radius-pill);}
footer{border-top:1px solid var(--border); color:var(--secondary); font-size:13px; line-height:20px;
  letter-spacing:-.13px; padding-top:24px; margin-top:8px;}
.empty,.empty-state{color:var(--secondary); padding:24px;}
@media (max-width:640px){
  .wrap{padding:0 16px 64px;}
  .topbar{padding:20px 0 16px; margin-bottom:32px;}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin-bottom:32px;}
  .card{padding:20px; border-radius:20px;}
  .card .v{font-size:1.65rem; margin:8px 0 2px;}
  .panel{border-radius:20px;}
  .panel h3{padding:16px;}
  th,td{padding:10px 16px;}
  .note{padding:10px 16px;}
  section{margin-bottom:32px;}
}
@media (prefers-reduced-motion:reduce){*{transition:none !important; animation:none !important;}}
"""

_JS = """
(function(){var KEY='codifyre-timelyfiling-theme';var btn=document.getElementById('theme-toggle');
try{if(window.localStorage.getItem(KEY)==='dark'){document.body.classList.add('dark');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('dark')?'Light mode':'Dark mode';}
label();
btn.addEventListener('click',function(){var dark=document.body.classList.toggle('dark');
try{window.localStorage.setItem(KEY,dark?'dark':'light');}catch(e){}label();});})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def counts(assessments: Sequence[Assessment]) -> Dict[str, int]:
    """How many claims are late, due soon and open."""

    tally = {state: 0 for state in STATE_ORDER}
    for item in assessments:
        tally[item.state] = tally.get(item.state, 0) + 1
    return tally


def _money(value: Optional[float]) -> str:
    if value is None:
        return ""
    return f"{value:,.2f}"


def _days_label(days: int) -> str:
    if days < 0:
        return f"{-days} days late"
    if days == 0:
        return "due today"
    return f"{days} days left"


def render_text(assessments: Sequence[Assessment], today: dt.date, rules_path: str = "", limit: int = 0) -> str:
    tally = counts(assessments)
    lines = [f"timelyfiling {__version__}"]
    lines.append(f"today: {today.isoformat()}" + (f"  rules: {rules_path}" if rules_path else ""))
    lines.append(
        f"{len(assessments)} claims: {tally.get('late', 0)} late, "
        f"{tally.get('due soon', 0)} due soon, {tally.get('open', 0)} open"
    )
    for state in STATE_ORDER:
        group = [item for item in assessments if item.state == state]
        if not group:
            continue
        lines.append("")
        lines.append(f"{state} ({len(group)})")
        shown = group if limit <= 0 else group[:limit]
        for item in shown:
            lines.append(
                f"  {item.claim.claim_id}  {item.claim.payer}  "
                f"service {item.claim.service_date.isoformat()}  "
                f"deadline {item.deadline.isoformat()}  "
                f"{_days_label(item.days_left)}  ({item.rule.describe()})"
            )
        if limit > 0 and len(group) > limit:
            lines.append(f"  ... {len(group) - limit} more")
    return "\n".join(lines)


def render_json(assessments: Sequence[Assessment], today: dt.date) -> str:
    payload = {
        "tool": "timelyfiling",
        "version": __version__,
        "today": today.isoformat(),
        "counts": {"claims": len(assessments), **counts(assessments)},
        "claims": [
            {
                "claim_id": item.claim.claim_id,
                "payer": item.claim.payer,
                "service_date": item.claim.service_date.isoformat(),
                "deadline": item.deadline.isoformat(),
                "days_left": item.days_left,
                "state": item.state,
                "billed": item.claim.billed,
                "rule": {
                    "payer": item.rule.payer,
                    "days": item.rule.days,
                    "basis": item.rule.basis,
                    "kind": item.rule.kind,
                },
            }
            for item in assessments
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_markdown(assessments: Sequence[Assessment], today: dt.date, rules_path: str = "") -> str:
    tally = counts(assessments)
    lines = [f"# timelyfiling {__version__}", ""]
    lines.append(f"Today **{today.isoformat()}**" + (f", rules `{rules_path}`" if rules_path else "") + ".")
    lines.append("")
    lines.append("| claims | late | due soon | open |")
    lines.append("| ---: | ---: | ---: | ---: |")
    lines.append(
        f"| {len(assessments)} | {tally.get('late', 0)} | {tally.get('due soon', 0)} | {tally.get('open', 0)} |"
    )
    lines.append("")
    lines.append("| claim | payer | service date | rule | deadline | status |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in assessments:
        lines.append(
            f"| {item.claim.claim_id} | {item.claim.payer} | {item.claim.service_date.isoformat()} | "
            f"{item.rule.describe()} | {item.deadline.isoformat()} | {item.state} ({_days_label(item.days_left)}) |"
        )
    return "\n".join(lines)


def _badge(state: str) -> str:
    css = {"late": "high", "due soon": "medium"}.get(state, "low")
    return f'<span class="badge {css}">{_esc(state)}</span>'


def build_html(assessments: Sequence[Assessment], today: dt.date, rules_path: str = "", generated_at: Optional[dt.datetime] = None) -> str:
    """Self-contained HTML dashboard: light by default, dark with a toggle."""

    stamp = generated_at or dt.datetime.now()
    tally = counts(assessments)
    cards = [
        ("Claims", str(len(assessments)), "measured against their payer rule"),
        ("Late", str(tally.get("late", 0)), "past the filing deadline"),
        ("Due soon", str(tally.get("due soon", 0)), "inside the warning window"),
        ("Open", str(tally.get("open", 0)), "time still on the clock"),
    ]
    card_html = "".join(
        '<div class="card"><div class="k">' + _esc(k) + '</div><div class="v">' + _esc(v)
        + '</div><div class="n">' + _esc(n) + "</div></div>"
        for k, v, n in cards
    )

    rows: List[str] = []
    for item in assessments:
        cells = [
            f'<td class="mono">{_esc(item.claim.claim_id)}</td>',
            f"<td>{_esc(item.claim.payer)}</td>",
            f'<td class="num">{_esc(item.claim.service_date.isoformat())}</td>',
            f"<td>{_esc(item.rule.describe())}</td>",
            f'<td class="num">{_esc(item.deadline.isoformat())}</td>',
            f'<td class="num">{_esc(_days_label(item.days_left))}</td>',
            f"<td>{_badge(item.state)}</td>",
        ]
        rows.append("<tr>" + "".join(cells) + "</tr>")
    table = (
        '<div class="panel"><h3>Claims<span class="tag">' + _esc(str(len(assessments))) + "</span></h3>"
        '<div class="scroll sample"><table><thead><tr><th>Claim</th><th>Payer</th><th>Service date</th>'
        "<th>Rule</th><th>Deadline</th><th>Status</th><th></th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div></div>"
    )

    head = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        "<title>timelyfiling - filing deadlines</title>\n"
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400..800&display=swap" rel="stylesheet">\n'
        "<style>" + _CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="wrap">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        '<div><div class="brand-name">Codifyre AI</div>'
        '<div class="brand-sub">timelyfiling ' + _esc(__version__) + "</div></div></div>"
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Dark mode</button></div>'
        "<h1>Filing deadlines</h1>"
        '<p class="sub">today ' + _esc(today.isoformat())
        + (" &middot; rules " + _esc(rules_path) if rules_path else "")
        + " &middot; generated " + _esc(stamp.strftime("%Y-%m-%d %H:%M")) + "</p>"
        '<div class="grid">' + card_html + "</div>"
        "<section><h2>Claims</h2>" + table + "</section>"
        "<footer>Built by Codifyre AI &middot; timelyfiling " + _esc(__version__)
        + " &middot; MIT licensed &middot; a planning aid, not legal advice: confirm each payer's current rule before you rely on a date.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + _JS + "</script>\n</body>\n</html>\n"
