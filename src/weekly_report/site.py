"""Build the reports site: one page (and PDF) per full week, and an index of all of them.

    python -m weekly_report.site data/sample _site --weeks 8 [--pdf]

_site/index.html               every week with sales, change, orders and labour, newest first
_site/week_<monday>.html/.json the report for that week (and .pdf with --pdf)
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

from .data import latest_full_week
from .html import CSS, ICON, JS, TILES, _delta, bar_chart, fmt, money
from .report import build


def weeks_in(folder: str | Path, limit: int) -> list[date]:
    """Mondays of the full weeks in the folder, newest last. A week needs the week before it
    in the folder too, so it has something to be compared with."""
    newest = latest_full_week(folder)
    days = {p.stem.split("_", 1)[1] for p in Path(folder).glob("orders_*.csv")}
    out = []
    monday = newest
    while len(out) < limit and (monday - timedelta(days=7)).isoformat() in days:
        out.append(monday)
        monday -= timedelta(days=7)
    return out[::-1]


def build_site(folder: str | Path, out: str | Path, weeks: int = 8, pdf: bool = False,
               business: str = "Cedar Lane Coffee") -> list[dict]:
    from .html import render

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    reports = []
    for monday in weeks_in(folder, weeks):
        report = build(folder, monday)
        name = f"week_{monday.isoformat()}"
        (out / f"{name}.json").write_text(json.dumps(report, indent=1))
        page = out / f"{name}.html"
        page.write_text(render(report, business=business, back="index.html"))
        if pdf:
            from .pdf import to_pdf
            to_pdf(page, out / f"{name}.pdf")
        reports.append(report)
    if not reports:
        raise SystemExit(f"no full week with a week before it in {folder}")
    (out / "index.html").write_text(index_page(reports, business, pdf))
    return reports


def _range(r: dict) -> str:
    a, b = date.fromisoformat(r["week"]["start"]), date.fromisoformat(r["week"]["end"])
    return f"{a:%b %-d} – {b:%b %-d, %Y}"


def _change(c: float | None) -> str:
    if c is None:
        return '<span class="delta flat">–</span>'
    cls = "flat" if abs(c) < 0.005 else "good" if c > 0 else "bad"
    return f'<span class="delta {cls}">{c:+.1%}</span>'


def index_page(reports: list[dict], business: str, pdf: bool) -> str:
    latest = reports[-1]
    h = latest["headline"]
    start = latest["week"]["start"]
    tiles = "".join(
        f'<div class="tile"><div class="tlabel">{label}</div><div class="tvalue">{fmt(h[key]["now"], kind)}</div>'
        f'{_delta(key, h)}</div>' for key, label, kind in TILES)
    groups = [{"label": f"{date.fromisoformat(r['week']['start']):%b %-d}",
               "tip": f"Week of {_range(r)}", "values": {"now": r["now"]["sales"]}} for r in reports]
    # on a phone every other week is labelled, so the dates don't run into each other
    narrow = [{**g, "label": g["label"] if (len(groups) - 1 - i) % 2 == 0 else ""} for i, g in enumerate(groups)]
    chart = (f'<div class="wide">{bar_chart(groups, [("now", "Sales")], "money", "Sales by week", height=230, width=1040, max_bar=44)}</div>'
             f'<div class="narrow" aria-hidden="true">{bar_chart(narrow, [("now", "Sales")], "money", "Sales by week", height=230, width=360)}</div>')
    rows = []
    for r in reversed(reports):
        n, hd = r["now"], r["headline"]
        name = f"week_{r['week']['start']}"
        links = f'<a href="{name}.html">Report</a>' + (f' · <a href="{name}.pdf">PDF</a>' if pdf else "")
        flag = ' <span class="miss" title="Some days had no orders file">missing days</span>' if r["missing_days"] else ""
        rows.append(f'<tr><td><a href="{name}.html">{escape(_range(r))}</a>{flag}</td>'
                    f'<td class="num">{money(n["sales"])}</td><td class="num">{_change(hd["sales"]["change"])}</td>'
                    f'<td class="num">{n["orders"]:,}</td><td class="num">{money(n["avg_ticket"], True)}</td>'
                    f'<td class="num">{fmt(n["labour_pct"], "pct")}</td><td>{links}</td></tr>')
    notes = "".join(f"<li>{escape(x)}</li>" for x in latest["notes"][:3])
    pdf_link = f' <a class="btn ghost" href="week_{start}.pdf">PDF</a>' if pdf else ""
    return INDEX.format(
        business=escape(business), css=CSS + EXTRA_CSS, js=JS, tiles=tiles, chart=chart, rows="".join(rows),
        latest=escape(_range(latest)), latest_href=f"week_{start}.html", pdf_link=pdf_link, notes=notes,
        count=len(reports), icon=ICON,
    )


EXTRA_CSS = """
.hero{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:12px}
.hero h2{font-size:19px}.hero p{margin:2px 0 0;color:var(--ink2);font-size:13.5px}
.btn{display:inline-flex;align-items:center;min-height:36px;padding:7px 14px;border-radius:8px;background:var(--now);color:#fff;
text-decoration:none;font-size:13.5px;font-weight:600}.btn.ghost{background:var(--card);color:var(--ink);box-shadow:0 0 0 1px var(--line)}
.weeks a{color:var(--now)}.weeks td:first-child a{font-weight:600;text-decoration:none}
.miss{font-size:11px;padding:1px 7px;border-radius:99px;background:var(--warnbg);border:1px solid var(--warnline);margin-left:6px}
.how{color:var(--ink2);font-size:13.5px}.how li{margin:3px 0}
"""

INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{business} · Weekly reports (sample)</title>
<meta name="description" content="Weekly sales and labour reports for {business}, a made-up two-cafe business, built automatically every Monday.">
<meta property="og:type" content="website">
<meta property="og:title" content="{business} · Weekly reports (sample)">
<meta property="og:description" content="Sales, orders and labour for every week, rebuilt each Monday morning from the week's exports.">
<link rel="icon" href="{icon}">
<script>try{{var t=localStorage.getItem("wr-theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<style>{css}</style>
</head>
<body>
<a class="skip" href="#main">Skip to the reports</a>
<header class="top">
  <div>
    <p class="eyebrow">{business} · Weekly reports</p>
    <h1>Every week's numbers, ready on Monday morning</h1>
    <span class="tag">Sample business · made-up data</span>
  </div>
  <button class="theme" type="button" id="theme" aria-label="Switch colour theme"><svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 1.8a6.2 6.2 0 0 1 0 12.4z" fill="currentColor"/></svg><span>Theme</span></button>
</header>
<main id="main">
  <section class="card">
    <div class="hero">
      <div><p>Latest week</p><h2>{latest}</h2></div>
      <div><a class="btn" href="{latest_href}">Open the report</a>{pdf_link}</div>
    </div>
    <div class="tiles" aria-label="Latest week, headline numbers">{tiles}</div>
    <ul class="how">{notes}</ul>
  </section>
  <section class="card">
    <div class="chead"><h2>Sales by week</h2></div>
    <p class="sub">The last {count} weeks, Monday to Sunday, both cafes.<span class="screen"> Hover or tap a week for the total.</span></p>
    {chart}
  </section>
  <section class="card">
    <h2>All weeks</h2>
    <p class="sub">Newest first. Change is against the week before.</p>
    <div class="scroll"><table class="weeks"><thead><tr><th>Week</th><th class="num">Sales</th><th class="num">Change</th><th class="num">Orders</th><th class="num">Avg ticket</th><th class="num">Labour %</th><th>Open</th></tr></thead><tbody>{rows}</tbody></table></div>
  </section>
  <section class="card">
    <h2>How this is made</h2>
    <ul class="how">
      <li>The till and the scheduling app each export one CSV a day (here, sample files for a made-up business).</li>
      <li>Every Monday a scheduled job reads the last full week, compares it with the week before and writes the report, a PDF and this index.</li>
      <li>Nobody copies numbers into a spreadsheet; the same rules run every week.</li>
    </ul>
  </section>
</main>
<footer><p>Cedar Lane Coffee is a made-up business; every order and shift here is sample data. Built by <a href="https://azametricsai.com">Azametrics AI</a>.</p></footer>
<div class="tip" id="tip" role="status" aria-live="polite" hidden></div>
<script>{js}</script>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="weekly_report.site", description="Build every week's report and an index page.")
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("--weeks", type=int, default=8, help="how many recent weeks (default 8)")
    ap.add_argument("--pdf", action="store_true", help="also make a PDF of each week (needs Playwright)")
    args = ap.parse_args(argv)
    reports = build_site(args.data, args.out, args.weeks, args.pdf)
    print(f"{len(reports)} weeks, {reports[0]['week']['start']} to {reports[-1]['week']['end']} -> {args.out}/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
