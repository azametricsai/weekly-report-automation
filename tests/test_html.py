import re
from datetime import date
from html.parser import HTMLParser

from weekly_report.__main__ import main
from weekly_report.html import render
from weekly_report.report import build


class Tags(HTMLParser):
    """Fails on a closing tag that doesn't match the open one."""

    VOID = {"meta", "br", "input", "img", "line", "path", "rect", "circle", "link"}

    def __init__(self):
        super().__init__()
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        assert self.stack and self.stack[-1] == tag, f"</{tag}> closes <{self.stack[-1] if self.stack else None}>"
        self.stack.pop()


def test_page_has_the_week_and_its_numbers(sample):
    page = render(build(sample, date(2026, 12, 14)))
    assert "Week of Dec 14 – Dec 20, 2026" in page
    assert "$30,577" in page and "35.7%" in page
    assert "made-up data" in page
    assert page.count('class="chart"') == 6  # three charts, each drawn wide and narrow
    checker = Tags()
    checker.feed(page)
    assert checker.stack == []


def test_labour_going_up_is_shown_as_bad(sample):
    page = render(build(sample, date(2026, 12, 14)))
    tile = re.search(r"Labour cost</div>.*?<span class=\"delta (\w+)\"", page).group(1)
    assert tile == "bad"  # labour cost rose 1.4%


def test_single_file_with_no_outside_links(sample):
    page = render(build(sample, date(2026, 12, 14)))
    # the tab icon is a data: URI, still inside the file
    assert not re.search(r"<(script|link)[^>]+(src|href)=\"(?!data:)", page)


def test_missing_day_is_called_out(sample, tmp_path):
    for f in sample.iterdir():
        if "2026-12-16" not in f.name or not f.name.startswith("orders"):
            (tmp_path / f.name).write_bytes(f.read_bytes())
    page = render(build(tmp_path, date(2026, 12, 14)))
    assert "no orders file for Wednesday Dec 16" in page


def test_command_line_writes_the_page(sample, tmp_path):
    assert main([str(sample), str(tmp_path)]) == 0
    assert (tmp_path / "week_2026-12-14.html").read_text().startswith("<!doctype html>")
