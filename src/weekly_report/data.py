"""Read the daily exports into memory.

The two systems export one CSV per day. A week is Monday to Sunday, so the
report only needs the files for the week asked about and the one before it.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Line:
    order_id: str
    day: date
    hour: int
    location: str
    channel: str
    item: str
    category: str
    qty: int
    unit_price: float

    @property
    def amount(self) -> float:
        return self.qty * self.unit_price


@dataclass(frozen=True)
class Shift:
    day: date
    location: str
    role: str
    hours: float
    hourly_rate: float

    @property
    def cost(self) -> float:
        return self.hours * self.hourly_rate


def week_start(day: date) -> date:
    """The Monday of the week that `day` falls in."""
    return day - timedelta(days=day.weekday())


def days_of(monday: date) -> list[date]:
    return [monday + timedelta(days=i) for i in range(7)]


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def read_orders(folder: Path, day: date) -> list[Line]:
    return [
        Line(r["order_id"], date.fromisoformat(r["date"]), int(r["time"][:2]), r["location"], r["channel"],
             r["item"], r["category"], int(r["qty"]), float(r["unit_price"]))
        for r in _rows(folder / f"orders_{day.isoformat()}.csv")
    ]


def read_shifts(folder: Path, day: date) -> list[Shift]:
    return [
        Shift(date.fromisoformat(r["date"]), r["location"], r["role"], float(r["hours"]), float(r["hourly_rate"]))
        for r in _rows(folder / f"shifts_{day.isoformat()}.csv")
    ]


def read_week(folder: str | Path, monday: date) -> tuple[list[Line], list[Shift], list[date]]:
    """Order lines and shifts for the week, plus the days that had no orders file at all."""
    folder = Path(folder)
    lines, shifts, missing = [], [], []
    for day in days_of(monday):
        if not (folder / f"orders_{day.isoformat()}.csv").exists():
            missing.append(day)
        lines += read_orders(folder, day)
        shifts += read_shifts(folder, day)
    return lines, shifts, missing


def latest_full_week(folder: str | Path) -> date:
    """Monday of the last week whose Sunday file is in the folder."""
    days = sorted(date.fromisoformat(p.stem.split("_", 1)[1]) for p in Path(folder).glob("orders_*.csv"))
    if not days:
        raise FileNotFoundError(f"no orders_*.csv files in {folder}")
    last = days[-1]
    sunday = last if last.weekday() == 6 else last - timedelta(days=last.weekday() + 1)
    return week_start(sunday)
