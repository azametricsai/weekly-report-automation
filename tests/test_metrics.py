from datetime import date

import pytest

from weekly_report.data import Line, Shift, latest_full_week, read_week, week_start
from weekly_report.metrics import change, summarise

MON = date(2026, 12, 14)


def line(order, item, qty, price, day=MON, location="Port Credit", channel="Counter", hour=8, category="Coffee"):
    return Line(order, day, hour, location, channel, item, category, qty, price)


def test_totals_on_a_small_week():
    lines = [line("A", "Latte", 2, 5.25), line("A", "Muffin", 1, 3.50, category="Bakery"),
             line("B", "Latte", 1, 5.25, day=date(2026, 12, 20), location="Streetsville", channel="Online pickup")]
    shifts = [Shift(MON, "Port Credit", "Barista", 8, 18.25), Shift(MON, "Streetsville", "Barista", 4, 18.25)]
    w = summarise(MON, lines, shifts)
    assert (w.sales, w.orders, w.items) == (19.25, 2, 4)
    assert w.avg_ticket == pytest.approx(9.625)
    assert w.labour_cost == 219.0
    assert w.labour_pct == pytest.approx(219.0 / 19.25)
    assert w.by_location["Streetsville"] == {"sales": 5.25, "orders": 1, "labour_cost": 73.0, "labour_hours": 4}
    assert [d["sales"] for d in w.by_day] == [14.0, 0, 0, 0, 0, 0, 5.25]
    assert w.top_items[0] == {"item": "Latte", "qty": 3, "sales": 15.75}
    assert w.by_channel["Online pickup"]["orders"] == 1


def test_empty_week_has_no_ratios():
    w = summarise(MON, [], [])
    assert w.sales == 0 and w.avg_ticket is None and w.labour_pct is None
    assert len(w.by_day) == 7


def test_change():
    assert change(110, 100) == pytest.approx(0.10)
    assert change(5, 0) is None
    assert change(None, 3) is None


def test_week_start():
    assert week_start(date(2026, 12, 20)) == MON  # Sunday belongs to the week before it
    assert week_start(MON) == MON


def test_latest_full_week_skips_a_half_week(sample, tmp_path):
    assert latest_full_week(sample) == MON
    for p in sample.glob("*_2026-12-1[4-9].csv"):
        (tmp_path / p.name).write_bytes(p.read_bytes())  # Mon-Sat only, Sunday not exported yet
    for p in sample.glob("*_2026-12-13.csv"):
        (tmp_path / p.name).write_bytes(p.read_bytes())
    assert latest_full_week(tmp_path) == date(2026, 12, 7)


def test_sample_week_adds_up(sample):
    lines, shifts, missing = read_week(sample, MON)
    w = summarise(MON, lines, shifts)
    assert missing == []
    assert w.sales == pytest.approx(sum(d["sales"] for d in w.by_day))
    assert w.sales == pytest.approx(sum(v["sales"] for v in w.by_location.values()))
    assert w.sales == pytest.approx(sum(w.by_category.values()))
    assert w.orders == sum(d["orders"] for d in w.by_day)
    assert 0.25 < w.labour_pct < 0.45  # a believable cafe, not a broken generator


def test_missing_day_is_reported(sample, tmp_path):
    for p in sample.glob("*_2026-12-*.csv"):
        if "2026-12-16" not in p.name:
            (tmp_path / p.name).write_bytes(p.read_bytes())
    _, _, missing = read_week(tmp_path, MON)
    assert missing == [date(2026, 12, 16)]
