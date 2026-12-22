# weekly-report-automation

Every Monday morning someone exports last week's numbers, pastes them into a spreadsheet, makes the same
charts as last week and emails a PDF around. This project does that job on its own: it reads the week's
order and staff-hours data, works out the numbers a manager actually asks about, and builds the report.

Planned:

- the week's sales, orders, average ticket and labour cost, each next to last week's
- by location, by day and by product, with short notes on what moved
- an HTML report and a PDF of it, with charts
- a scheduled GitHub Action that builds it every Monday and publishes it, with past weeks kept

Work in progress. The data is sample data for a made-up business (see below), never real figures.

## Sample data

`weekly_report.sample` writes the exports for **Cedar Lane Coffee**, a made-up two-cafe business (Port Credit
and Streetsville). Every name and number in it is invented. Like most point-of-sale and scheduling systems, it
gives one file per day:

- `orders_YYYY-MM-DD.csv`: one row per item on an order (order id, time, location, channel, item, category,
  quantity, unit price)
- `shifts_YYYY-MM-DD.csv`: one row per shift (location, role, hours, hourly rate)

```
PYTHONPATH=src python -m weekly_report.sample data/sample --until 2026-12-20 --days 56
```

Each day is generated from its own date, so a day comes out the same every time. Weekends are busier,
December is busier until the 24th, the cafes are closed on the 25th and 26th, and online pickup orders slowly
take a bigger share.
