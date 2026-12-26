"""Turn a week's report (the JSON from report.build) into one HTML page.

The page is a single file: styles, charts (inline SVG) and the small script
for tooltips and the theme switch are all inside it, so it can be emailed,
opened offline or printed to PDF and still look the same.
"""
from __future__ import annotations

from datetime import date
from html import escape

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# what "better" means for each headline number (labour cost going up is not good news)
GOOD_WHEN = {"sales": 1, "orders": 1, "avg_ticket": 1, "labour_cost": -1, "labour_pct": -1, "sales_per_labour_hour": 1}
TILES = [
    ("sales", "Sales", "money"), ("orders", "Orders", "int"), ("avg_ticket", "Average ticket", "money2"),
    ("labour_cost", "Labour cost", "money"), ("labour_pct", "Labour % of sales", "pct"),
    ("sales_per_labour_hour", "Sales per labour hour", "money2"),
]


def money(x: float | None, cents: bool = False) -> str:
    if x is None:
        return "–"
    return f"${x:,.2f}" if cents else f"${x:,.0f}"


def fmt(x, kind: str) -> str:
    if x is None:
        return "–"
    return {"money": money(x), "money2": money(x, True), "int": f"{x:,}", "pct": f"{x:.1%}"}[kind]


def _nice_max(v: float) -> tuple[float, float]:
    """A round top for the axis and the step between gridlines."""
    if v <= 0:
        return 1, 1
    for step in [1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000]:
        if v / step <= 5:
            return step * -(-v // step), step
    return v, v


def _tick(v: float, kind: str) -> str:
    if kind == "money":
        return f"${v / 1000:g}k" if v >= 1000 else f"${v:g}"
    return f"{v:g}"


def bar_chart(groups: list[dict], series: list[tuple[str, str]], kind: str, label: str, height: int = 240,
              width: int = 640, max_bar: float = 30) -> str:
    """Vertical bars, one group per category, one bar per series, all on one axis.

    groups: [{"label": "Mon", "tip": "Monday Dec 14", "values": {"now": 1.0, "before": 2.0}}]
    series: [("now", "This week"), ("before", "Last week")]
    """
    w, h, left, bottom, top = width, height, 46, 26, 10
    plot_w, plot_h = w - left - 6, h - bottom - top
    top_value, step = _nice_max(max((v or 0) for g in groups for v in g["values"].values()))
    band = plot_w / len(groups)
    bar_w = min(max_bar, (band * 0.72 - 2 * (len(series) - 1)) / len(series))
    parts = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="{escape(label)}">']
    v = 0.0
    while v <= top_value + 1e-9:
        y = top + plot_h - v / top_value * plot_h
        parts.append(f'<line class="grid{" base" if v == 0 else ""}" x1="{left}" x2="{w - 6}" y1="{y:.1f}" y2="{y:.1f}"/>')
        parts.append(f'<text class="tick" x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{_tick(v, kind)}</text>')
        v += step
    for i, g in enumerate(groups):
        cx = left + band * (i + 0.5)
        group_w = bar_w * len(series) + 2 * (len(series) - 1)
        tip = [escape(g["tip"])] + [f"{name}: {fmt(g['values'].get(key), 'money2' if kind == 'money' else 'int')}"
                                    for key, name in series]
        parts.append(f'<g class="hit" data-tip="{"|".join(tip)}"><rect class="hover" x="{cx - band / 2:.1f}" y="{top}" '
                     f'width="{band:.1f}" height="{plot_h}"/>')
        for j, (key, _name) in enumerate(series):
            val = g["values"].get(key) or 0
            bh = max(0.0, val / top_value * plot_h)
            x = cx - group_w / 2 + j * (bar_w + 2)
            y = top + plot_h - bh
            r = min(4, bar_w / 2, bh)
            # rounded top, square bottom on the baseline
            path = (f"M{x:.1f},{top + plot_h}V{y + r:.1f}Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f}H{x + bar_w - r:.1f}"
                    f"Q{x + bar_w:.1f},{y:.1f} {x + bar_w:.1f},{y + r:.1f}V{top + plot_h}Z") if bh else ""
            if path:
                parts.append(f'<path class="s-{key}" d="{path}"/>')
        parts.append(f'<text class="tick" x="{cx:.1f}" y="{h - 8}" text-anchor="middle">{escape(g["label"])}</text></g>')
    parts.append("</svg>")
    return "".join(parts)


def sized(wide: int, narrow: int, *args, **kw) -> str:
    """The same chart drawn twice, so its text stays readable on a laptop and on a phone."""
    return (f'<div class="wide">{bar_chart(*args, width=wide, **kw)}</div>'
            f'<div class="narrow" aria-hidden="true">{bar_chart(*args, width=narrow, **kw)}</div>')


def hbars(rows: list[tuple[str, float, str]], total: float, kind: str) -> str:
    """Horizontal bars as HTML (labels wrap nicely on phones): label, value, extra note."""
    top = max((v for _, v, _ in rows), default=0) or 1
    out = ['<div class="hbars">']
    for name, value, note in rows:
        share = value / total if total else 0
        tip = f"{name}|{fmt(value, kind)} ({share:.0%} of the week)" + (f"|{note}" if note else "")
        out.append(f'<div class="hrow hit" data-tip="{escape(tip)}"><span class="hname">{escape(name)}</span>'
                   f'<span class="htrack"><span class="hfill" style="width:{value / top * 100:.1f}%"></span></span>'
                   f'<span class="hval">{fmt(value, kind)} <small>{share:.0%}</small></span></div>')
    out.append("</div>")
    return "".join(out)


def _delta(key: str, h: dict) -> str:
    c = h[key]["change"]
    if c is None:
        return '<span class="delta flat">no week to compare</span>'
    text = f"{c * 100:+.1f} pts" if key == "labour_pct" else f"{c:+.1%}"
    if abs(c) < 0.005:
        return f'<span class="delta flat">{text} vs last week</span>'
    good = (c > 0) == (GOOD_WHEN[key] > 0)
    arrow = "▲" if c > 0 else "▼"
    return (f'<span class="delta {"good" if good else "bad"}"><span aria-hidden="true">{arrow}</span> {text}'
            f' <span class="sr">{"better" if good else "worse"} than</span> vs last week</span>')


def _table(head: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{escape(c)}</th>" for c in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<details class="as-table"><summary>Show as a table</summary><div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div></details>'


def render(report: dict, business: str = "Cedar Lane Coffee", sample: bool = True, back: str | None = None) -> str:
    now, before, h = report["now"], report["before"], report["headline"]
    start, end = date.fromisoformat(report["week"]["start"]), date.fromisoformat(report["week"]["end"])
    title = f"Week of {start:%b %-d} – {end:%b %-d, %Y}"

    tiles = "".join(
        f'<div class="tile"><div class="tlabel">{label}</div><div class="tvalue">{fmt(h[key]["now"], kind)}</div>'
        f'{_delta(key, h)}<div class="tprev">Last week {fmt(h[key]["before"], kind)}</div></div>'
        for key, label, kind in TILES)
    notes = "".join(f"<li>{escape(n)}</li>" for n in report["notes"])
    missing = ""
    if report["missing_days"]:
        days = ", ".join(f"{date.fromisoformat(d):%A %b %-d}" for d in report["missing_days"])
        missing = f'<p class="warn" role="note"><strong>Missing data:</strong> no orders file for {days}. Those days count as zero here.</p>'

    prev_days = {i: d for i, d in enumerate(before.get("by_day", []))}
    day_groups, day_rows = [], []
    for i, d in enumerate(now["by_day"]):
        day = date.fromisoformat(d["day"])
        last = prev_days.get(i, {})
        day_groups.append({"label": WEEKDAYS[day.weekday()], "tip": f"{day:%A %b %-d}",
                           "values": {"now": d["sales"], "before": last.get("sales")}})
        day_rows.append([f"{day:%a %b %-d}", money(d["sales"], True), str(d["orders"]), money(last.get("sales"), True)])
    day_chart = sized(1040, 360, day_groups, [("now", "This week"), ("before", "Last week")], "money",
                          "Sales by day, this week and last week")

    loc_groups, loc_rows = [], []
    for loc, v in now["by_location"].items():
        b = before["by_location"].get(loc, {})
        pct = v["labour_cost"] / v["sales"] if v["sales"] else None
        loc_groups.append({"label": loc, "tip": f"{loc} · labour {fmt(pct, 'pct')} of sales",
                           "values": {"now": v["sales"], "before": b.get("sales")}})
        loc_rows.append([escape(loc), money(v["sales"], True), f'{v["orders"]:,}', fmt(pct, "pct"), money(b.get("sales"), True)])
    loc_chart = sized(500, 340, loc_groups, [("now", "This week"), ("before", "Last week")], "money",
                      "Sales by location, this week and last week", height=220, max_bar=56)

    hours = sorted(now["by_hour"].items(), key=lambda kv: int(kv[0]))
    hour_groups = [{"label": f"{int(hr) % 12 or 12}{'a' if int(hr) < 12 else 'p'}",
                    "tip": f"{int(hr) % 12 or 12}:00–{int(hr) % 12 or 12}:59 {'AM' if int(hr) < 12 else 'PM'}",
                    "values": {"now": n}} for hr, n in hours]
    hour_chart = sized(500, 340, hour_groups, [("now", "Orders")], "int", "Orders by hour of the day", height=220)

    total = now["sales"]
    cats = sorted(now["by_category"].items(), key=lambda kv: -kv[1])
    cat_bars = hbars([(c, v, _vs(v, before["by_category"].get(c))) for c, v in cats], total, "money")
    chans = sorted(now["by_channel"].items(), key=lambda kv: -kv[1]["sales"])
    chan_bars = hbars([(c, v["sales"], f'{v["orders"]:,} orders · {_vs(v["sales"], before["by_channel"].get(c, {}).get("sales"))}')
                       for c, v in chans], total, "money")
    top_rows = "".join(f'<tr><td>{i}</td><td>{escape(t["item"])}</td><td class="num">{t["qty"]:,}</td>'
                       f'<td class="num">{money(t["sales"], True)}</td></tr>' for i, t in enumerate(now["top_items"], 1))
    tag = '<span class="tag">Sample business · made-up data</span>' if sample else ""
    nav = f'<a class="back" href="{escape(back)}">← All weeks</a>' if back else ""

    return PAGE.format(
        title=escape(f"{business} · {title}"), business=escape(business), heading=escape(title), tag=tag, nav=nav,
        tiles=tiles, notes=notes, missing=missing,
        day_chart=day_chart, day_table=_table(["Day", "Sales", "Orders", "Same day last week"], day_rows),
        loc_chart=loc_chart, loc_table=_table(["Location", "Sales", "Orders", "Labour % of sales", "Last week"], loc_rows),
        hour_chart=hour_chart, hour_table=_table(["Hour", "Orders"], [[g["tip"], str(g["values"]["now"])] for g in hour_groups]),
        cat_bars=cat_bars, chan_bars=chan_bars, top_rows=top_rows,
        hours=f'{now["labour_hours"]:,.1f}', week_start=start.isoformat(),
        css=CSS, js=JS, icon=ICON,
    )


def _vs(a: float | None, b: float | None) -> str:
    if a is None or not b:
        return "new this week"
    c = (a - b) / b
    return f"{c:+.0%} vs last week"


# Tab icon, inline so a report stays one file: last week's bar next to this week's.
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
        "%3Crect width='32' height='32' rx='7' fill='%23257de0'/%3E"
        "%3Crect x='8' y='13' width='6' height='12' rx='1.5' fill='%23fff' opacity='.55'/%3E"
        "%3Crect x='18' y='7' width='6' height='18' rx='1.5' fill='%23fff'/%3E%3C/svg%3E")

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="Weekly sales and labour report for {business}: this week against last week, by day, location, hour and product.">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="This week against last week: sales, orders, labour, by day, location, hour and product.">
<link rel="icon" href="{icon}">
<script>try{{var t=localStorage.getItem("wr-theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<style>{css}</style>
</head>
<body>
<a class="skip" href="#main">Skip to the report</a>
<header class="top">
  <div>
    {nav}
    <p class="eyebrow">{business} · Weekly report</p>
    <h1>{heading}</h1>
    {tag}
  </div>
  <button class="theme" type="button" id="theme" aria-label="Switch colour theme"><svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 1.8a6.2 6.2 0 0 1 0 12.4z" fill="currentColor"/></svg><span>Theme</span></button>
</header>
<main id="main">
  <section class="tiles" aria-label="Headline numbers">{tiles}</section>
  {missing}
  <section class="card notes">
    <h2>What moved</h2>
    <ul>{notes}</ul>
  </section>
  <section class="card">
    <div class="chead"><h2>Sales by day</h2><div class="legend"><span><i class="k s-now"></i>This week</span><span><i class="k s-before"></i>Last week</span></div></div>
    <p class="sub">Each day next to the same weekday last week.<span class="screen"> Hover or tap a day for the numbers.</span></p>
    {day_chart}{day_table}
  </section>
  <div class="two">
    <section class="card">
      <div class="chead"><h2>By location</h2><div class="legend"><span><i class="k s-now"></i>This week</span><span><i class="k s-before"></i>Last week</span></div></div>
      <p class="sub">Sales at each cafe. The tooltip shows labour as a share of that cafe's sales.</p>
      {loc_chart}{loc_table}
    </section>
    <section class="card">
      <div class="chead"><h2>Orders by hour</h2></div>
      <p class="sub">All seven days added together, both locations.</p>
      {hour_chart}{hour_table}
    </section>
  </div>
  <div class="two">
    <section class="card">
      <h2>What sold</h2>
      <p class="sub">Sales by category, with the share of the week and the change on last week.</p>
      {cat_bars}
    </section>
    <section class="card">
      <h2>How people ordered</h2>
      <p class="sub">Counter, online pickup and catering orders.</p>
      {chan_bars}
    </section>
  </div>
  <section class="card">
    <h2>Top items</h2>
    <div class="scroll"><table class="items"><thead><tr><th>#</th><th>Item</th><th class="num">Sold</th><th class="num">Sales</th></tr></thead><tbody>{top_rows}</tbody></table></div>
  </section>
</main>
<footer>
  <p>Built from the daily order and shift exports for the week starting {week_start} ({hours} staff hours). Labour % compares labour cost with sales; its change is in percentage points.</p>
</footer>
<div class="tip" id="tip" role="status" aria-live="polite" hidden></div>
<script>{js}</script>
</body>
</html>
"""

CSS = """
:root{color-scheme:light;--page:#f6f6f4;--card:#fff;--ink:#191919;--ink2:#5f5f5f;--line:#e7e7e7;--base:#c2c2c2;
--now:#257de0;--before:#c9ced6;--good:#006c10;--bad:#c22f30;--hover:rgba(37,125,224,.07);--warnbg:#fff6e0;--warnline:#f2c14e;
--ring:rgba(11,11,11,.08);--tag:#eef3fb;--tagink:#1b4f8f}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme=light])){color-scheme:dark;--page:#0d0d0d;--card:#191919;--ink:#efefef;
--ink2:#a0a0a0;--line:#2c2c2c;--base:#474747;--now:#338ced;--before:#4a4f57;--good:#53c556;--bad:#f07a7a;--hover:rgba(51,140,237,.12);
--warnbg:#2b2310;--warnline:#8a6d1c;--ring:rgba(255,255,255,.08);--tag:#16263a;--tagink:#9cc4f5}}
:root[data-theme=dark]{color-scheme:dark;--page:#0d0d0d;--card:#191919;--ink:#efefef;--ink2:#a0a0a0;--line:#2c2c2c;--base:#474747;
--now:#338ced;--before:#4a4f57;--good:#53c556;--bad:#f07a7a;--hover:rgba(51,140,237,.12);--warnbg:#2b2310;--warnline:#8a6d1c;
--ring:rgba(255,255,255,.08);--tag:#16263a;--tagink:#9cc4f5}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:var(--card);padding:8px 12px;z-index:5}
.top,main,footer{max-width:1120px;margin:0 auto;padding:0 20px}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding-top:28px;padding-bottom:18px}
.back{display:inline-block;font-size:13px;color:var(--now);text-decoration:none;margin-bottom:8px}.back:hover{text-decoration:underline}
.eyebrow{margin:0;color:var(--ink2);font-size:13px;font-weight:600;letter-spacing:.02em}
h1{margin:4px 0 8px;font-size:28px;line-height:1.2}
h2{margin:0;font-size:16px}
.tag{display:inline-block;font-size:12px;padding:2px 9px;border-radius:99px;background:var(--tag);color:var(--tagink)}
.theme{display:inline-flex;align-items:center;gap:7px;font:inherit;font-size:13px;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:7px 12px;cursor:pointer;min-height:36px}
.tiles{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:14px}
.tile,.card{background:var(--card);border-radius:12px;box-shadow:0 0 0 1px var(--ring)}
.tile{padding:14px 14px 12px}
.tlabel{font-size:12.5px;color:var(--ink2)}
.tvalue{font-size:24px;font-weight:650;margin:2px 0 4px;white-space:nowrap}
.delta{display:block;font-size:12.5px;font-weight:600}.delta.good{color:var(--good)}.delta.bad{color:var(--bad)}.delta.flat{color:var(--ink2);font-weight:500}
.tprev{font-size:12px;color:var(--ink2);margin-top:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.card{padding:16px 18px;margin-bottom:14px;min-width:0}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}.two .card{margin-bottom:0}
.chead{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.sub{margin:4px 0 10px;color:var(--ink2);font-size:13px}
.legend{display:flex;gap:14px;font-size:12.5px;color:var(--ink2)}.legend span{display:inline-flex;align-items:center;gap:6px}
.k{display:inline-block;width:10px;height:10px;border-radius:3px}
.k.s-now{background:var(--now)}.k.s-before{background:var(--before)}
.notes ul{margin:8px 0 0;padding-left:18px}.notes li{margin:3px 0}
.warn{background:var(--warnbg);border:1px solid var(--warnline);border-radius:10px;padding:10px 14px;margin:0 0 14px;font-size:14px}
svg.chart{display:block;width:100%;height:auto;overflow:visible}
.narrow{display:none}
@media (max-width:560px){.wide{display:none}.narrow{display:block}}
.grid{stroke:var(--line);stroke-width:1}.grid.base{stroke:var(--base)}
.tick{fill:var(--ink2);font-size:11.5px;font-variant-numeric:tabular-nums}
path.s-now{fill:var(--now)}path.s-before{fill:var(--before)}
.hover{fill:transparent}.hit:hover .hover,.hit.on .hover{fill:var(--hover)}
.hbars{display:flex;flex-direction:column;gap:10px;margin-top:6px}
.hrow{display:grid;grid-template-columns:112px 1fr auto;align-items:center;gap:10px;font-size:13.5px;border-radius:6px;padding:2px 4px;cursor:default}
.hrow:hover,.hrow.on{background:var(--hover)}
.htrack{height:12px;background:transparent;border-radius:0 4px 4px 0;overflow:hidden}
.hfill{display:block;height:100%;background:var(--now);border-radius:0 4px 4px 0}
.hval{font-variant-numeric:tabular-nums;white-space:nowrap}.hval small{color:var(--ink2);margin-left:4px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{font-size:12px;color:var(--ink2);font-weight:600}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.as-table{margin-top:8px;font-size:13px}.as-table summary{cursor:pointer;color:var(--ink2)}
footer p{color:var(--ink2);font-size:12.5px;margin:4px 0 32px}
.tip{position:fixed;z-index:10;pointer-events:none;background:var(--card);color:var(--ink);border-radius:8px;padding:8px 10px;
font-size:12.5px;box-shadow:0 0 0 1px var(--ring),0 6px 18px rgba(0,0,0,.18);max-width:240px}
.tip b{display:block;margin-bottom:2px}
@media (max-width:980px){.tiles{grid-template-columns:repeat(3,1fr)}}
@media (max-width:760px){.two{grid-template-columns:1fr}}
@media (max-width:560px){.top{padding-top:18px}h1{font-size:22px}.tiles{grid-template-columns:1fr 1fr;gap:10px}
.tvalue{font-size:20px}.card{padding:14px}.hrow{grid-template-columns:88px 1fr auto;font-size:13px}.theme span{display:none}}
@media print{:root,:root[data-theme=dark]{color-scheme:light;--page:#fff;--card:#fff;--ink:#191919;--ink2:#5f5f5f;--line:#e7e7e7;
--base:#c2c2c2;--now:#257de0;--before:#c9ced6;--good:#006c10;--bad:#c22f30;--tag:#eef3fb;--tagink:#1b4f8f}
.wide{display:block!important}.screen{display:none}.narrow{display:none!important}:root{color-scheme:light}.theme,.skip,.tip,.as-table,.back{display:none!important}body{background:#fff}
.card,.tile{box-shadow:none;border:1px solid #ddd;break-inside:avoid}.two{break-inside:avoid}.top{padding-top:0}}
"""

JS = """
(function(){
  var root=document.documentElement, btn=document.getElementById("theme");
  function dark(){return root.dataset.theme?root.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches}
  function label(){btn.setAttribute("aria-label",dark()?"Switch to light theme":"Switch to dark theme")}
  btn.addEventListener("click",function(){root.dataset.theme=dark()?"light":"dark";try{localStorage.setItem("wr-theme",root.dataset.theme)}catch(e){}label()});
  label();
  var tip=document.getElementById("tip"), on=null;
  function show(el,x,y){
    if(on&&on!==el)on.classList.remove("on");on=el;el.classList.add("on");
    var p=el.getAttribute("data-tip").split("|");tip.innerHTML="";
    p.forEach(function(t,i){var n=document.createElement(i?"div":"b");n.textContent=t;tip.appendChild(n)});
    tip.hidden=false;var w=tip.offsetWidth,h=tip.offsetHeight;
    var left=Math.min(Math.max(8,x+14),innerWidth-w-8), top=y-h-12<8?y+16:y-h-12;
    tip.style.left=left+"px";tip.style.top=top+"px";
  }
  function hide(){tip.hidden=true;if(on)on.classList.remove("on");on=null}
  document.querySelectorAll(".hit").forEach(function(el){
    el.addEventListener("pointermove",function(e){show(el,e.clientX,e.clientY)});
    el.addEventListener("pointerleave",function(e){if(e.pointerType==="mouse")hide()});
  });
  document.addEventListener("pointerdown",function(e){if(!e.target.closest(".hit"))hide()});
  addEventListener("scroll",hide,{passive:true});
  document.addEventListener("keydown",function(e){if(e.key==="Escape")hide()});
})();
"""
