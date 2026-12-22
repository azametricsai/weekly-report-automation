import csv
from datetime import date

from weekly_report.sample import orders_for, shifts_for, write_days


def test_a_day_comes_out_the_same_every_time(tmp_path):
    write_days(tmp_path / "a", until=date(2026, 12, 20), days=7)
    write_days(tmp_path / "b", until=date(2026, 12, 27), days=14)  # longer run, different end
    for name in ("orders_2026-12-16.csv", "shifts_2026-12-16.csv"):
        assert (tmp_path / "a" / name).read_text() == (tmp_path / "b" / name).read_text()


def test_closed_on_christmas_and_boxing_day():
    for day in (date(2026, 12, 25), date(2026, 12, 26)):
        assert orders_for(day, "Port Credit") == []
        assert shifts_for(day, "Streetsville") == []


def test_weekends_are_busier():
    weekday = len({r["order_id"] for r in orders_for(date(2026, 12, 9), "Port Credit")})
    saturday = len({r["order_id"] for r in orders_for(date(2026, 12, 12), "Port Credit")})
    assert saturday > weekday


def test_order_lines_are_well_formed(sample):
    with (sample / "orders_2026-12-18.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        assert int(r["qty"]) >= 1 and float(r["unit_price"]) > 0
        assert r["order_id"].startswith(("PC-261218-", "SV-261218-"))
    seen = [(r["order_id"], r["item"]) for r in rows]
    assert len(seen) == len(set(seen))  # one line per item on an order
