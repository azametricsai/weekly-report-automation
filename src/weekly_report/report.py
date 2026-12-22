"""Put a week next to the one before it, and say in words what moved."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from .data import read_week
from .metrics import Week, change, summarise

# a move smaller than this is noise for a two-cafe business, not worth a note
NOTE_THRESHOLD = 0.08


def build(folder: str | Path, monday: date) -> dict:
    lines, shifts, missing = read_week(folder, monday)
    now = summarise(monday, lines, shifts)
    before = summarise(monday - timedelta(days=7), *read_week(folder, monday - timedelta(days=7))[:2])
    return {
        "week": {"start": monday.isoformat(), "end": (monday + timedelta(days=6)).isoformat()},
        "missing_days": [d.isoformat() for d in missing],
        "headline": headline(now, before),
        "now": as_dict(now),
        "before": as_dict(before),
        "notes": notes(now, before),
    }


def headline(now: Week, before: Week) -> dict:
    out = {}
    for key in ("sales", "orders", "avg_ticket", "labour_cost", "labour_pct", "sales_per_labour_hour"):
        a, b = getattr(now, key), getattr(before, key)
        places = 4 if key == "labour_pct" else 2
        out[key] = {"now": _r(a, places), "before": _r(b, places), "change": _r(change(a, b), 4)}
    # labour share is already a percentage, so its change is in points, not percent of percent
    a, b = now.labour_pct, before.labour_pct
    out["labour_pct"]["change"] = _r(a - b, 4) if a is not None and b is not None else None
    return out


def as_dict(w: Week) -> dict:
    return {
        "start": w.monday.isoformat(),
        "sales": w.sales, "orders": w.orders, "items": w.items,
        "avg_ticket": _r(w.avg_ticket), "labour_hours": w.labour_hours, "labour_cost": w.labour_cost,
        "labour_pct": _r(w.labour_pct, 4), "sales_per_labour_hour": _r(w.sales_per_labour_hour),
        "by_location": w.by_location,
        "by_day": [{**d, "day": d["day"].isoformat()} for d in w.by_day],
        "by_category": w.by_category,
        "by_channel": w.by_channel,
        "by_hour": {str(h): n for h, n in w.by_hour.items()},
        "top_items": w.top_items,
    }


def notes(now: Week, before: Week) -> list[str]:
    """Short sentences for the things a manager would ask about first."""
    out = []
    c = change(now.sales, before.sales)
    if c is not None:
        out.append(f"Sales {_dir(c)} {abs(c):.1%} on last week, to {_money(now.sales)}.")
    for loc, v in now.by_location.items():
        c = change(v["sales"], before.by_location.get(loc, {}).get("sales"))
        if c is not None and abs(c) >= NOTE_THRESHOLD:
            out.append(f"{loc} {_dir(c)} {abs(c):.0%} ({_money(v['sales'])}).")
    for cat, v in now.by_category.items():
        c = change(v, before.by_category.get(cat))
        if c is not None and abs(c) >= 2 * NOTE_THRESHOLD:
            out.append(f"{cat} sales {_dir(c)} {abs(c):.0%}.")
    if now.labour_pct is not None and before.labour_pct is not None:
        pts = (now.labour_pct - before.labour_pct) * 100
        if abs(pts) >= 1:
            out.append(f"Labour was {now.labour_pct:.1%} of sales, {abs(pts):.1f} points {'higher' if pts > 0 else 'lower'} than last week.")
    best = max(now.by_day, key=lambda d: d["sales"])
    if best["sales"]:
        out.append(f"Busiest day: {best['day']:%A} ({_money(best['sales'])}, {best['orders']} orders).")
    closed = [d["day"] for d in now.by_day if d["orders"] == 0]
    if closed:
        out.append("No sales on " + ", ".join(f"{d:%A %b %-d}" for d in closed) + ".")
    return out


def summary_text(report: dict) -> str:
    h = report["headline"]
    rows = [
        ("Sales", _money, "sales"), ("Orders", str, "orders"), ("Average ticket", _money, "avg_ticket"),
        ("Labour cost", _money, "labour_cost"), ("Labour % of sales", _pct, "labour_pct"),
        ("Sales per labour hour", _money, "sales_per_labour_hour"),
    ]
    out = [f"Week of {report['week']['start']} to {report['week']['end']}", ""]
    for label, fmt, key in rows:
        v = h[key]
        now = fmt(v["now"]) if v["now"] is not None else "-"
        before = fmt(v["before"]) if v["before"] is not None else "-"
        if v["change"] is None:
            delta = ""
        elif key == "labour_pct":
            delta = f"{v['change'] * 100:+.1f} pts"
        else:
            delta = f"{v['change']:+.1%}"
        out.append(f"{label:<22}{now:>12}   last week {before:>11}   {delta}")
    out.append("")
    out += [f"- {n}" for n in report["notes"]]
    if report["missing_days"]:
        out.append(f"! no orders file for {', '.join(report['missing_days'])}: the numbers for those days are missing")
    return "\n".join(out)


def _r(x: float | None, places: int = 2) -> float | None:
    return round(x, places) if x is not None else None


def _dir(c: float) -> str:
    return "up" if c > 0 else "down"


def _money(x: float) -> str:
    return f"${x:,.2f}"


def _pct(x: float) -> str:
    return f"{x:.1%}"
