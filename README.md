# weekly-report-automation

[![tests](https://github.com/azametricsai/weekly-report-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/azametricsai/weekly-report-automation/actions/workflows/tests.yml)

Every Monday morning someone exports last week's numbers, pastes them into a spreadsheet, makes the same
charts as last week and emails a PDF around. This project does that job on its own: it reads the week's
order and staff-hours data, works out the numbers a manager actually asks about, and builds the report.

What it does:

- the week's sales, orders, average ticket and labour cost, each next to last week's
- by location, by day and by product, with short notes on what moved
- an HTML report and a PDF of it, with charts
- a scheduled GitHub Action that builds it every Monday and publishes it, with past weeks kept

Live reports: **https://azametricsai.github.io/weekly-report-automation/** (rebuilt every Monday). The data is sample data for a made-up business (see below), never real figures.

![The index of past weeks: latest week's numbers, sales by week, and a table of every week](docs/screenshot-index.png)

![One week's report in the dark theme: headline numbers against last week, what moved, sales by day](docs/screenshot-week.png)

## Try it

```
PYTHONPATH=src python -m weekly_report.sample data/sample --until 2026-12-20 --days 56
PYTHONPATH=src python -m weekly_report data/sample out
```

It picks the latest week in the folder that has its Sunday (or use `--week 2026-12-07` for another one), prints a
summary and writes `out/week_<monday>.json` with every number the report needs, plus `out/week_<monday>.html`: the
report itself, one file with its charts inside (light and dark, works on a phone, hover a bar for the numbers, each
chart can be shown as a table).

Add `--pdf` for `out/week_<monday>.pdf` as well: the same page printed by Chromium, Letter size, light colours,
page numbers in the footer. It needs Playwright: `pip install -e ".[pdf]"` and `python -m playwright install chromium`.

On the sample data:

```
Week of 2026-12-14 to 2026-12-20

Sales                   $30,577.45   last week  $29,824.15   +2.5%
Orders                        2906   last week        2846   +2.1%
Average ticket              $10.52   last week      $10.48   +0.4%
Labour cost             $10,921.88   last week  $10,766.75   +1.4%
Labour % of sales            35.7%   last week       36.1%   -0.4 pts
Sales per labour hour       $55.04   last week      $54.52   +1.0%

- Sales up 2.5% on last week, to $30,577.45.
- Busiest day: Sunday ($6,547.45, 507 orders).
```

Labour % is compared in points, not percent of a percent. A day with no orders file is called out instead of
being counted as a quiet day.

Tests: `pip install -e ".[dev]"` then `pytest`.

## All weeks on one site

```
PYTHONPATH=src python -m weekly_report.site data/sample _site --weeks 8 --pdf
```

Builds the report (HTML, JSON and, with `--pdf`, the PDF) for each of the last 8 full weeks, plus an
`index.html`: the latest week's headline numbers and notes, sales by week, and a table of every week with
sales, change on the week before, orders, average ticket and labour %, each linking to its report and PDF.
Every week page has a link back to the index. A week is only listed when the week before it is in the folder
too, so each one has something to compare with; the current week appears once its Sunday file is in.

**Every Monday** the `weekly report` workflow does this on its own at 7:15 AM Toronto time: it writes the sample
exports up to the Sunday just gone, builds the last 8 weeks with their PDFs and publishes the site to GitHub Pages
(it also runs on every push, and can be started by hand from the Actions tab). With a real business the first step
would copy that week's exports instead of making sample ones.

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
