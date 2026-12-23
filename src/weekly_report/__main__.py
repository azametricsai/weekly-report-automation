"""Build the report for one week.

    python -m weekly_report data/sample out            # latest full week in the folder
    python -m weekly_report data/sample out --week 2026-12-07
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from .data import latest_full_week, week_start
from .html import render
from .report import build, summary_text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="weekly_report", description="Build the weekly report from daily exports.")
    ap.add_argument("data", help="folder with orders_*.csv and shifts_*.csv")
    ap.add_argument("out", help="folder to write the report to")
    ap.add_argument("--week", type=date.fromisoformat, help="any day in the week (default: latest full week)")
    ap.add_argument("--pdf", action="store_true", help="also print the report to week_<monday>.pdf (needs Playwright)")
    args = ap.parse_args(argv)

    try:
        monday = week_start(args.week) if args.week else latest_full_week(args.data)
    except FileNotFoundError as e:
        print(e)
        return 1
    report = build(args.data, monday)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"week_{monday.isoformat()}.json"
    path.write_text(json.dumps(report, indent=1))
    page = out / f"week_{monday.isoformat()}.html"
    page.write_text(render(report))
    print(summary_text(report))
    print(f"\n-> {path}\n-> {page}")
    if args.pdf:
        from .pdf import to_pdf

        print(f"-> {to_pdf(page, out / f'week_{monday.isoformat()}.pdf')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
