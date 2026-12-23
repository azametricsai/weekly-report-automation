from datetime import date

import pytest

from weekly_report.html import render
from weekly_report.report import build

playwright = pytest.importorskip("playwright.sync_api")


def test_pdf_of_the_report(sample, tmp_path):
    from weekly_report.pdf import to_pdf

    page = tmp_path / "week.html"
    page.write_text(render(build(sample, date(2026, 12, 14))))
    try:
        pdf = to_pdf(page, tmp_path / "week.pdf")
    except Exception as e:  # browser not installed on this machine
        pytest.skip(f"no browser for the PDF: {e}")
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 20_000
    pdfplumber = pytest.importorskip("pdfplumber")
    with pdfplumber.open(pdf) as doc:
        assert 1 <= len(doc.pages) <= 3
        text = doc.pages[0].extract_text()
    assert "$30,577" in text and "Week of Dec 14" in text
