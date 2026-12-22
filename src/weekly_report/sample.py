"""Sample exports for a made-up business, so the report has something to run on.

Cedar Lane Coffee is not a real company. It has two cafes (Port Credit and
Streetsville), sells at the counter, online for pickup and a little catering,
and its point-of-sale system exports one CSV of order lines per day. The
scheduling system exports shifts the same way.

Each day is seeded from its own date, so a given day always comes out the
same no matter when or how many days are generated. That lets the scheduled
build make "last week" fresh every Monday while older weeks stay as they were.

    python -m weekly_report.sample data/sample --until 2026-12-20 --days 56
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

BUSINESS = "Cedar Lane Coffee (sample business)"

# item, category, price
MENU = [
    ("Drip coffee", "Coffee", 2.95),
    ("Latte", "Coffee", 5.25),
    ("Cappuccino", "Coffee", 4.95),
    ("Oat milk latte", "Coffee", 5.95),
    ("Cold brew", "Coffee", 4.75),
    ("Chai latte", "Tea", 5.15),
    ("Loose leaf tea", "Tea", 3.45),
    ("Butter croissant", "Bakery", 3.75),
    ("Blueberry muffin", "Bakery", 3.50),
    ("Cinnamon bun", "Bakery", 4.25),
    ("Breakfast sandwich", "Food", 7.95),
    ("Turkey panini", "Food", 10.95),
    ("Soup of the day", "Food", 6.50),
    ("Beans, 340 g bag", "Retail", 18.00),
]
# how often each item ends up on an order line (same order as MENU)
POPULARITY = [14, 18, 9, 7, 5, 6, 3, 10, 8, 6, 9, 5, 4, 2]
SEASONAL = ("Gingerbread latte", "Coffee", 5.95)  # on the menu from Nov 24

LOCATIONS = {
    # orders on a normal weekday, weekend lift
    "Port Credit": (205, 1.30),
    "Streetsville": (138, 1.18),
}
CHANNELS = [("Counter", 80), ("Online pickup", 19), ("Catering", 1.2)]
OPEN, CLOSE = time(7, 0), time(18, 0)

# staff on shift per location: (role, hourly rate, shifts on a weekday, shifts on a weekend day)
ROLES = [("Barista", 18.25, 4, 5), ("Shift lead", 22.50, 1, 1), ("Baker", 21.00, 1, 1)]

ORDER_COLUMNS = ["order_id", "date", "time", "location", "channel", "item", "category", "qty", "unit_price"]
SHIFT_COLUMNS = ["date", "location", "role", "hours", "hourly_rate"]


def _rng(day: date, location: str) -> random.Random:
    seed = hashlib.sha256(f"{day.isoformat()}|{location}".encode()).hexdigest()
    return random.Random(int(seed, 16))


def _menu(day: date) -> tuple[list, list]:
    if day >= date(2026, 11, 24):
        return MENU + [SEASONAL], POPULARITY + [6]
    return MENU, POPULARITY


def _busyness(day: date, location: str, rng: random.Random) -> float:
    base, weekend = LOCATIONS[location]
    level = base * (weekend if day.weekday() >= 5 else 1.0)
    if date(day.year, 12, 1) <= day <= date(day.year, 12, 23):
        level *= 1.12  # holiday shopping
    if day.month == 12 and day.day in (24, 31):
        level *= 0.7  # close early
    if day.month == 12 and day.day in (25, 26) or day.month == 1 and day.day == 1:
        return 0.0  # closed
    return level * rng.uniform(0.88, 1.12)


def orders_for(day: date, location: str) -> list[dict]:
    rng = _rng(day, location)
    count = round(_busyness(day, location, rng))
    items, weights = _menu(day)
    channels, channel_weights = zip(*CHANNELS)
    online_lift = 1 + (day - date(2026, 9, 1)).days / 400  # online slowly gaining
    channel_weights = [channel_weights[0], channel_weights[1] * online_lift, channel_weights[2]]
    open_minutes = (CLOSE.hour - OPEN.hour) * 60
    prefix = "PC" if location == "Port Credit" else "SV"
    orders = []
    for _ in range(count):
        # mornings are busiest
        minute = min(int(rng.triangular(0, open_minutes, 90)), open_minutes - 1)
        at = (datetime.combine(day, OPEN) + timedelta(minutes=minute)).time().strftime("%H:%M")
        channel = rng.choices(channels, channel_weights)[0]
        basket: dict[tuple, int] = {}
        if channel == "Catering":
            for item in rng.sample(items, rng.randint(3, 6)):
                basket[item] = rng.randint(4, 10)
        else:
            for item in rng.choices(items, weights, k=rng.choices([1, 2, 3], [55, 33, 12])[0]):
                basket[item] = basket.get(item, 0) + 1
        orders.append((at, channel, basket))
    orders.sort(key=lambda o: o[0])  # numbered in the order they were rung in
    rows = []
    for n, (at, channel, basket) in enumerate(orders, start=1):
        for (item, category, price), qty in basket.items():
            rows.append({"order_id": f"{prefix}-{day:%y%m%d}-{n:04d}", "date": day.isoformat(), "time": at,
                         "location": location, "channel": channel, "item": item, "category": category,
                         "qty": qty, "unit_price": f"{price:.2f}"})
    return rows


def shifts_for(day: date, location: str) -> list[dict]:
    if _busyness(day, location, _rng(day, location)) == 0:
        return []
    rng = random.Random(_rng(day, location).random())
    small = location == "Streetsville"
    rows = []
    for role, rate, weekday, weekend in ROLES:
        n = weekend if day.weekday() >= 5 else weekday
        if small and role == "Barista":
            n -= 1
        for _ in range(n):
            hours = rng.choice([4, 5, 6, 7.5, 8, 8]) if role == "Barista" else 8
            rows.append({"date": day.isoformat(), "location": location, "role": role,
                         "hours": hours, "hourly_rate": f"{rate:.2f}"})
    return rows


def write_days(folder: str | Path, until: date, days: int) -> list[Path]:
    """One orders and one shifts file per day, the way the two systems export them."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for i in range(days):
        day = until - timedelta(days=days - 1 - i)
        for kind, columns, make in (("orders", ORDER_COLUMNS, orders_for), ("shifts", SHIFT_COLUMNS, shifts_for)):
            path = folder / f"{kind}_{day.isoformat()}.csv"
            with path.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=columns)
                w.writeheader()
                for location in LOCATIONS:
                    w.writerows(make(day, location))
            written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=f"Write sample exports for {BUSINESS}.")
    ap.add_argument("folder")
    ap.add_argument("--until", type=date.fromisoformat, default=date.today() - timedelta(days=1),
                    help="last day to write (default: yesterday)")
    ap.add_argument("--days", type=int, default=56)
    args = ap.parse_args(argv)
    files = write_days(args.folder, args.until, args.days)
    print(f"{len(files) // 2} days of sample data -> {args.folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
