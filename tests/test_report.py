import json
from datetime import date

from weekly_report.__main__ import main
from weekly_report.data import Line
from weekly_report.metrics import summarise
from weekly_report.report import build, notes


def test_report_for_the_sample_week(sample):
    r = build(sample, date(2026, 12, 14))
    assert r["week"] == {"start": "2026-12-14", "end": "2026-12-20"}
    h = r["headline"]
    assert h["sales"]["now"] == r["now"]["sales"] and h["sales"]["before"] == r["before"]["sales"]
    assert abs(h["sales"]["change"] - (r["now"]["sales"] / r["before"]["sales"] - 1)) < 1e-4
    assert abs(h["labour_pct"]["change"] - (h["labour_pct"]["now"] - h["labour_pct"]["before"])) < 1e-3
    assert r["notes"][0].startswith("Sales ")
    json.dumps(r)  # everything in it can be written out


def test_notes_mention_a_closed_day_and_a_big_move():
    mon = date(2026, 12, 21)
    before = summarise(date(2026, 12, 14), [Line("A", date(2026, 12, 14), 8, "Port Credit", "Counter", "Latte", "Coffee", 10, 5.0)], [])
    now = summarise(mon, [Line("B", mon, 8, "Port Credit", "Counter", "Latte", "Coffee", 14, 5.0)], [])
    text = " ".join(notes(now, before))
    assert "Sales up 40.0%" in text
    assert "Port Credit up 40%" in text
    assert "No sales on Tuesday Dec 22, Wednesday Dec 23" in text


def test_command_line(sample, tmp_path, capsys):
    assert main([str(sample), str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Week of 2026-12-14 to 2026-12-20" in out
    assert json.loads((tmp_path / "week_2026-12-14.json").read_text())["week"]["start"] == "2026-12-14"


def test_command_line_without_data(tmp_path, capsys):
    assert main([str(tmp_path / "nothing"), str(tmp_path / "out")]) == 1
    assert "no orders_*.csv files" in capsys.readouterr().out
