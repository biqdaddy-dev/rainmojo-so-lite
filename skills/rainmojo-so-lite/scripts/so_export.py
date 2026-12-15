"""RSO-065 B37. Build an offline bundle from one checked scalar projection."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import hashlib
import io
import json
import math
import re
import unicodedata
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from so_contract import display_rows, fingerprint
from so_export_template import HEADING_TH, report_html

KEYS = ("metric", "value", "unit", "coverage", "source_ref")
INK = "123941"
PALE = "EDF6F4"
GREEN = "016858"
WHITE = "FFFFFF"
WIDTHS = (3.08, 1.9, 1.85, 2.22, 3.15)


def display(value):
    return "-" if value is None else str(value)


class Grid(HTMLParser):
    """Extract cell text, never load or execute the supplied document."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("th", "td"):
            if not self.rows or self.current is not None:
                raise ValueError("Malformed HTML table")
            self.current = ""

    def handle_data(self, data):
        if self.current is not None:
            self.current += data

    def handle_endtag(self, tag):
        if tag in ("th", "td"):
            if self.current is None:
                raise ValueError("Malformed HTML cell")
            self.rows[-1].append(self.current)
            self.current = None


def validate(report):
    try:
        columns, rows, evidence, digest = (
            report[k] for k in ("columns", "rows", "evidence", "digest")
        )
        if not re.fullmatch("[0-9a-f]{64}", digest) or not rows:
            raise ValueError(
                "Expected a SHA-256 reference and at least one observation"
            )
        if any(not isinstance(v, str) or not v.strip() for v in columns):
            raise ValueError("Provide five translated column names")
        for row in [columns, *rows]:
            if len(row) != 5:
                raise ValueError("Expected five cells per row")
            for v in row:
                if v is not None and type(v) not in (str, int, float, bool):
                    raise ValueError("Only scalar values can be exported")
                if type(v) is float and not math.isfinite(v):
                    raise ValueError("A numeric cell must be finite")
                if type(v) in (int, float) and float(format(v, ".15g")) != v:
                    raise ValueError(
                        "Supply long identifiers or high precision values as text"
                    )
                if re.search(r"[\x00-\x08\x0b-\x1f]", display(v)):
                    raise ValueError("Remove control characters before export")
        if not all(isinstance(r[0], str) and r[0].strip() for r in rows):
            raise ValueError("A named metric is required")
        expected = {r[0]: r[1] for r in rows}

        def canonical(value):
            return json.dumps(
                value, ensure_ascii=False, sort_keys=True, allow_nan=False
            )

        if len(expected) != len(rows) or canonical(expected) != canonical(
            report["card"]
        ):
            raise ValueError("Card values or metric count differ from the table")
        if canonical(rows) != canonical([[r[key] for key in KEYS] for r in evidence]):
            raise ValueError("Evidence and table differ")
        if digest != fingerprint(rows):
            raise ValueError("Table digest mismatch")
        source = Grid()
        source.feed(report["html"])
        source.close()
        lang = report.get("display_language")
        if lang is not None:
            if lang not in ("th", "en") or (lang == "th") != (columns[0] == "รายการ"):
                raise ValueError("Unexpected display language")
            rows = display_rows(rows, lang)
        if source.rows != [[display(v) for v in row] for row in [columns, *rows]]:
            raise ValueError("HTML cells differ from the table")
    except (TypeError, KeyError, IndexError) as exc:
        raise ValueError(
            "Expected the complete local so_contract.render result"
        ) from exc
    return columns, rows, digest


def markup(columns, rows, digest, thai):
    lang = "th" if thai else "en"
    heading = HEADING_TH if thai else "Measurement evidence"

    def cells(row, tag):
        return (
            "<tr>"
            + "".join(f"<{tag}>" + escape(display(v)) + f"</{tag}>" for v in row)
            + "</tr>"
        )

    return report_html(
        lang,
        heading,
        digest,
        cells(columns, "th"),
        "".join(cells(r, "td") for r in rows),
        INK,
        GREEN,
        PALE,
    )


def pdf(document):
    from playwright.sync_api import Error, sync_playwright

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                channel=os.getenv("SO_EXPORT_BROWSER", "chrome")
            )
            try:
                page = browser.new_page(
                    java_script_enabled=False, service_workers="block", offline=True
                )
                page.route("**/*", lambda route: route.abort())
                page.set_content(document)
                return page.pdf(prefer_css_page_size=True, print_background=True)
            finally:
                browser.close()
    except Error as exc:
        raise RuntimeError(
            "PDF requires a local Chrome browser and Playwright. Set SO_EXPORT_BROWSER to an installed Chromium channel."
        ) from exc


def lines(value, width):
    """Conservative line allowance for Latin, Thai and unbroken references."""
    total = 0
    for part in display(value).split("\n"):
        weight = sum(
            0 if unicodedata.category(c).startswith("M") else 1 if ord(c) > 127 else 0.7
            for c in part
        )
        total += max(1, math.ceil(weight / width))
    return total


def spreadsheet(columns, rows):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = "ผลการตรวจ" if columns[0] == "รายการ" else "Evidence"
    sheet.freeze_panes = "B2"
    sheet.sheet_view.showGridLines = False
    widths = [34, 21, 23, 26, 42]
    for i, w in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(i)].width = w
    for i, row in enumerate([columns, *rows], 1):
        h = 1
        for j, v in enumerate(row, 1):
            cell = sheet.cell(i, j)
            cell.value = "-" if v is None else v
            if isinstance(cell.value, str):
                # Explicit string cells prevent formulas, DDE and inferred errors without altering visible text.
                cell.data_type = "s"
            cell.font = Font(
                name="Tahoma",
                size=11,
                color=WHITE if i == 1 else GREEN if j == 2 else INK,
                bold=i == 1 or j == 2,
            )
            cell.fill = PatternFill(
                "solid", fgColor=INK if i == 1 else PALE if i % 2 else WHITE
            )
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            h = max(h, lines(v, widths[j - 1] * 0.52))
        sheet.row_dimensions[i].height = 12 + 20 * h
    sheet.auto_filter.ref = sheet.dimensions
    sheet.print_title_rows = "1:1"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    result = io.BytesIO()
    book.save(result)
    book.close()
    return result.getvalue()


def pagination(rows):
    pages = []
    page = []
    height = 0
    for row in rows:
        n = max(
            lines(v, (width - 0.3) * 4) for v, width in zip(row, WIDTHS, strict=True)
        )
        h = 0.25 + 0.30 * n
        if h > 5:
            raise ValueError(
                "A cell exceeds the readable slide area. Use a short source ID or a shorter metric label."
            )
        if height + h > 5:
            pages.append(page)
            page = []
            height = 0
        page.append((row, h))
        height += h
    return [*pages, page]


def slides(columns, rows, digest, thai):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    pages = pagination(rows)
    for index, page in enumerate(pages, 1):
        slide = deck.slides.add_slide(deck.slide_layouts[6])

        def title(text, left, width, size, align, slide=slide):
            box = slide.shapes.add_textbox(
                Inches(left), Inches(0.43), Inches(width), Inches(0.72)
            )
            p = box.text_frame.paragraphs[0]
            p.text = text
            p.alignment = align
            p.font.name = "Tahoma"
            p.font.size = Pt(size)
            p.font.bold = True
            p.font.color.rgb = RGBColor.from_string(INK)

        title(
            HEADING_TH if thai else "Measurement evidence",
            0.48,
            7,
            26,
            PP_ALIGN.LEFT,
        )
        title(
            (f"หน้า {index:02d} จาก {len(pages):02d}" if thai else f"Page {index:02d} of {len(pages):02d}"),
            8.1,
            4.75,
            13,
            PP_ALIGN.RIGHT,
        )
        table = slide.shapes.add_table(
            len(page) + 1,
            5,
            Inches(0.56),
            Inches(1.34),
            Inches(sum(WIDTHS)),
            Inches(5.7),
        ).table
        for j, width in enumerate(WIDTHS):
            table.columns[j].width = Inches(width)
        for i, (row, h) in enumerate([(columns, 0.68), *page]):
            table.rows[i].height = Inches(h)
            for j, value in enumerate(row):
                c = table.cell(i, j)
                c.fill.solid()
                c.fill.fore_color.rgb = RGBColor.from_string(
                    INK if i == 0 else WHITE if i % 2 else PALE
                )
                c.vertical_anchor = MSO_ANCHOR.MIDDLE
                c.margin_left = Inches(0.1)
                c.margin_right = Inches(0.1)
                c.text = display(value)
                c.text_frame.word_wrap = True
                for p in c.text_frame.paragraphs:
                    p.font.name = "Tahoma"
                    p.font.size = Pt(13)
                    p.font.bold = i == 0 or j == 1
                    p.font.color.rgb = RGBColor.from_string(
                        WHITE if i == 0 else GREEN if j == 1 else INK
                    )
    buf = io.BytesIO()
    deck.save(buf)
    return buf.getvalue()


def export(report, directory):
    """Write to one NEW child of the caller's registered local output directory."""
    target = Path(directory)
    if str(directory).startswith(("//", "\\\\")) or not target.parent.is_dir():
        raise ValueError("Select a new child under an existing local report directory")
    if any(
        p.name.casefold() == "uploads"
        or p.is_symlink()
        or getattr(p, "is_junction", lambda: False)()
        for p in target.absolute().parents
    ):
        raise ValueError(
            "Use a registered output outside uploads and linked directories"
        )
    if target.exists() or target.is_symlink():
        raise FileExistsError("Choose a new run directory")
    columns, rows, digest = validate(report)
    thai = bool(re.search(r"[\u0e01-\u0e59]", columns[0]))
    document = markup(columns, rows, digest, thai)
    try:
        content = {
            "report.html": document.encode("utf-8"),
            "slides.pptx": slides(columns, rows, digest, thai),
            "report.xlsx": spreadsheet(columns, rows),
            "report.pdf": pdf(document),
            "card.json": json.dumps(
                report["card"], ensure_ascii=False, allow_nan=False, indent=2
            ).encode("utf-8"),
        }
    except ImportError as exc:
        raise RuntimeError(
            "Local export needs python-pptx, openpyxl and playwright. Provide them in the export environment with Chrome."
        ) from exc
    result = {
        "digest": digest,
        "count": len(rows),
        "sha256": {
            name: hashlib.sha256(blob).hexdigest() for name, blob in content.items()
        },
    }
    target.mkdir()
    for name, blob in content.items():
        with (target / name).open("xb") as f:
            f.write(blob)
    return result
