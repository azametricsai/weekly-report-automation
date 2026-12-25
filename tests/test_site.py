import json
from datetime import date

import pytest

from weekly_report.sample import write_days
from weekly_report.site import build_site, weeks_in


@pytest.fixture(scope="module")
def six_weeks(tmp_path_factory):
    folder = tmp_path_factory.mktemp("six")
    write_days(folder, until=date(2026, 12, 23), days=45)  # Nov 9 to Wed Dec 23
    return folder


def test_only_full_weeks_with_a_week_before(six_weeks):
    weeks = weeks_in(six_weeks, 10)
    assert weeks[-1] == date(2026, 12, 14)          # Dec 21-27 isn't over yet
    assert weeks[0] == date(2026, 11, 16)           # Nov 9 week has nothing before it
    assert all(w.weekday() == 0 for w in weeks)
    assert weeks_in(six_weeks, 2) == [date(2026, 12, 7), date(2026, 12, 14)]


def test_site_has_every_week_and_links_them(six_weeks, tmp_path):
    reports = build_site(six_weeks, tmp_path, weeks=3)
    assert [r["week"]["start"] for r in reports] == ["2026-11-30", "2026-12-07", "2026-12-14"]
    index = (tmp_path / "index.html").read_text()
    for r in reports:
        name = f"week_{r['week']['start']}"
        assert f'href="{name}.html"' in index
        assert json.loads((tmp_path / f"{name}.json").read_text()) == r
        assert 'href="index.html"' in (tmp_path / f"{name}.html").read_text()
    assert index.index("Dec 14 – Dec 20, 2026") < index.index("Nov 30 – Dec 6, 2026")  # newest first
    assert "made-up data" in index and ".pdf" not in index


def test_empty_folder_stops_with_a_message(tmp_path):
    with pytest.raises((SystemExit, FileNotFoundError)):
        build_site(tmp_path, tmp_path / "out")
