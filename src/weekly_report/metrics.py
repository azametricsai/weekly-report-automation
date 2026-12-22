"""The numbers in the report, each worked out for a week and the week before."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .data import Line, Shift, days_of


@dataclass
class Week:
    monday: date
    sales: float
    orders: int
    items: int
    labour_hours: float
    labour_cost: float
    by_location: dict[str, dict] = field(default_factory=dict)
    by_day: list[dict] = field(default_factory=list)
    by_category: dict[str, float] = field(default_factory=dict)
    by_channel: dict[str, dict] = field(default_factory=dict)
    by_hour: dict[int, int] = field(default_factory=dict)
    top_items: list[dict] = field(default_factory=list)

    @property
    def avg_ticket(self) -> float | None:
        return self.sales / self.orders if self.orders else None

    @property
    def labour_pct(self) -> float | None:
        """Labour cost as a share of sales, the number most owners watch."""
        return self.labour_cost / self.sales if self.sales else None

    @property
    def sales_per_labour_hour(self) -> float | None:
        return self.sales / self.labour_hours if self.labour_hours else None


def summarise(monday: date, lines: list[Line], shifts: list[Shift], top: int = 5) -> Week:
    orders = {ln.order_id for ln in lines}
    loc_sales, loc_orders = defaultdict(float), defaultdict(set)
    loc_cost, loc_hours = defaultdict(float), defaultdict(float)
    day_sales, day_orders = defaultdict(float), defaultdict(set)
    cat, items_qty, items_sales = defaultdict(float), defaultdict(int), defaultdict(float)
    ch_sales, ch_orders = defaultdict(float), defaultdict(set)
    hour_orders = defaultdict(set)
    for ln in lines:
        loc_sales[ln.location] += ln.amount
        loc_orders[ln.location].add(ln.order_id)
        day_sales[ln.day] += ln.amount
        day_orders[ln.day].add(ln.order_id)
        cat[ln.category] += ln.amount
        items_qty[ln.item] += ln.qty
        items_sales[ln.item] += ln.amount
        ch_sales[ln.channel] += ln.amount
        ch_orders[ln.channel].add(ln.order_id)
        hour_orders[ln.hour].add(ln.order_id)
    for s in shifts:
        loc_cost[s.location] += s.cost
        loc_hours[s.location] += s.hours

    locations = sorted(set(loc_sales) | set(loc_cost))
    return Week(
        monday=monday,
        sales=round(sum(loc_sales.values()), 2),
        orders=len(orders),
        items=sum(ln.qty for ln in lines),
        labour_hours=round(sum(loc_hours.values()), 2),
        labour_cost=round(sum(loc_cost.values()), 2),
        by_location={
            loc: {"sales": round(loc_sales[loc], 2), "orders": len(loc_orders[loc]),
                  "labour_cost": round(loc_cost[loc], 2), "labour_hours": round(loc_hours[loc], 2)}
            for loc in locations
        },
        by_day=[{"day": d, "sales": round(day_sales[d], 2), "orders": len(day_orders[d])} for d in days_of(monday)],
        by_category=dict(sorted(((k, round(v, 2)) for k, v in cat.items()), key=lambda kv: -kv[1])),
        by_channel={k: {"sales": round(ch_sales[k], 2), "orders": len(ch_orders[k])}
                    for k in sorted(ch_sales, key=lambda k: -ch_sales[k])},
        by_hour={h: len(o) for h, o in sorted(hour_orders.items())},
        top_items=[{"item": k, "qty": items_qty[k], "sales": round(items_sales[k], 2)}
                   for k in sorted(items_sales, key=lambda k: (-items_sales[k], k))[:top]],
    )


def change(now: float | None, before: float | None) -> float | None:
    """Relative change, or None when there is nothing to compare with."""
    if now is None or not before:
        return None
    return (now - before) / before
