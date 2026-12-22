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
