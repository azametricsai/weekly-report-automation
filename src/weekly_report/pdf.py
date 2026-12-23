"""Print the HTML report to a PDF, the way a browser would.

Uses Playwright's Chromium (pip install -e ".[pdf]" then python -m playwright install chromium),
so the PDF has the same charts and fonts as the page. Letter size, light colours.
"""
from __future__ import annotations

from pathlib import Path


def to_pdf(html: str | Path, pdf: str | Path) -> Path:
    from playwright.sync_api import sync_playwright  # only needed for the PDF

    html, pdf = Path(html).resolve(), Path(pdf)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 1400})
        page.emulate_media(media="print", color_scheme="light")
        page.goto(html.as_uri())
        page.pdf(path=str(pdf), format="Letter", print_background=True, scale=0.78,
                 margin={"top": "0.45in", "bottom": "0.5in", "left": "0.45in", "right": "0.45in"},
                 display_header_footer=True, header_template="<span></span>",
                 footer_template='<div style="width:100%;font:8px system-ui,sans-serif;color:#888;padding:0 0.45in;'
                                 'display:flex;justify-content:space-between"><span class="title"></span>'
                                 '<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>')
        browser.close()
    return pdf
