"""Render the project Markdown report as a compact, printable PDF."""

from __future__ import annotations

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "COMPLETE_PROJECT_REPORT.md"
DESTINATION = ROOT / "generated" / "Complete_Project_Report.pdf"


def register_fonts() -> tuple[str, str, str]:
    """Use Arial/Consolas on Windows and built-in fonts elsewhere."""
    font_dir = Path(r"C:\Windows\Fonts")
    regular = font_dir / "arial.ttf"
    bold = font_dir / "arialbd.ttf"
    mono = font_dir / "consola.ttf"
    if regular.exists() and bold.exists() and mono.exists():
        pdfmetrics.registerFont(TTFont("ReportArial", str(regular)))
        pdfmetrics.registerFont(TTFont("ReportArialBold", str(bold)))
        pdfmetrics.registerFont(TTFont("ReportConsolas", str(mono)))
        return "ReportArial", "ReportArialBold", "ReportConsolas"
    return "Helvetica", "Helvetica-Bold", "Courier"


BODY_FONT, BOLD_FONT, MONO_FONT = register_fonts()
NAVY = colors.HexColor("#15385B")
BLUE = colors.HexColor("#2878B8")
PALE_BLUE = colors.HexColor("#EAF2F8")
GRID = colors.HexColor("#CFD9E3")
TEXT = colors.HexColor("#202A34")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    name="ReportTitle", parent=styles["Title"], fontName=BOLD_FONT,
    fontSize=25, leading=31, alignment=TA_CENTER, textColor=NAVY,
    spaceAfter=20,
))
styles.add(ParagraphStyle(
    name="ProjectTitle", parent=styles["Heading2"], fontName=BOLD_FONT,
    fontSize=16, leading=21, alignment=TA_CENTER, textColor=BLUE,
    spaceBefore=8, spaceAfter=8,
))
styles.add(ParagraphStyle(
    name="CoverSubtitle", parent=styles["Normal"], fontName=BODY_FONT,
    fontSize=12, leading=17, alignment=TA_CENTER, textColor=TEXT,
    spaceAfter=10,
))
styles.add(ParagraphStyle(
    name="ReportH1", parent=styles["Heading1"], fontName=BOLD_FONT,
    fontSize=18, leading=23, textColor=NAVY, spaceBefore=12,
    spaceAfter=10, keepWithNext=True,
))
styles.add(ParagraphStyle(
    name="ReportH2", parent=styles["Heading2"], fontName=BOLD_FONT,
    fontSize=13.5, leading=18, textColor=BLUE, spaceBefore=11,
    spaceAfter=7, keepWithNext=True,
))
styles.add(ParagraphStyle(
    name="ReportH3", parent=styles["Heading3"], fontName=BOLD_FONT,
    fontSize=11.5, leading=15, textColor=NAVY, spaceBefore=8,
    spaceAfter=5, keepWithNext=True,
))
styles.add(ParagraphStyle(
    name="ReportBody", parent=styles["BodyText"], fontName=BODY_FONT,
    fontSize=9.3, leading=13.2, textColor=TEXT, alignment=TA_LEFT,
    spaceAfter=6,
))
styles.add(ParagraphStyle(
    name="ReportSmall", parent=styles["BodyText"], fontName=BODY_FONT,
    fontSize=8.1, leading=10.5, textColor=TEXT,
))
styles.add(ParagraphStyle(
    name="ReportCode", parent=styles["BodyText"], fontName=MONO_FONT,
    fontSize=7.5, leading=10, textColor=TEXT,
    backColor=colors.HexColor("#F4F6F8"), borderColor=GRID,
    borderWidth=0.5, borderPadding=7, spaceBefore=3, spaceAfter=8,
))
styles.add(ParagraphStyle(
    name="ReportCell", parent=styles["BodyText"], fontName=BODY_FONT,
    fontSize=7.7, leading=10.1, textColor=TEXT,
))
styles.add(ParagraphStyle(
    name="ReportCellHeader", parent=styles["BodyText"], fontName=BOLD_FONT,
    fontSize=8, leading=10.5, textColor=colors.white,
))


def inline_markup(value: str) -> str:
    """Escape Markdown text and retain its common inline emphasis."""
    value = html.escape(value, quote=False)
    value = re.sub(r"`([^`]+)`", rf'<font name="{MONO_FONT}" size="8">\1</font>', value)
    value = re.sub(r"\*\*(.+?)\*\*", rf'<font name="{BOLD_FONT}">\1</font>', value)
    return value


def split_table_row(line: str) -> list[str]:
    parts = line.strip().strip("|").split("|")
    return [part.strip() for part in parts]


def make_table(rows: list[list[str]], available_width: float) -> Table:
    column_count = max(len(row) for row in rows)
    normalized = [row + [""] * (column_count - len(row)) for row in rows]
    data = []
    for row_number, row in enumerate(normalized):
        cell_style = styles["ReportCellHeader"] if row_number == 0 else styles["ReportCell"]
        data.append([Paragraph(inline_markup(value), cell_style) for value in row])
    if column_count == 2:
        proportions = [0.28, 0.72]
    elif column_count == 3:
        proportions = [0.24, 0.30, 0.46]
    else:
        proportions = [1 / column_count] * column_count
    table = Table(
        data,
        colWidths=[available_width * weight for weight in proportions],
        repeatRows=1,
        hAlign="LEFT",
        splitByRow=1,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (-1, -1), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE_BLUE]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def page_chrome(canvas, document) -> None:
    canvas.saveState()
    page_width, page_height = A4
    canvas.setStrokeColor(GRID)
    canvas.setLineWidth(0.5)
    canvas.line(document.leftMargin, 0.48 * inch, page_width - document.rightMargin, 0.48 * inch)
    canvas.setFont(BODY_FONT, 8)
    canvas.setFillColor(colors.HexColor("#637180"))
    canvas.drawString(document.leftMargin, 0.31 * inch, "Smart Event Planning Platform | Complete Project Report")
    canvas.drawRightString(page_width - document.rightMargin, 0.31 * inch, f"Page | {document.page}")
    canvas.restoreState()


def render() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    lines = text.splitlines()
    document = SimpleDocTemplate(
        str(DESTINATION),
        pagesize=A4,
        rightMargin=0.62 * inch,
        leftMargin=0.62 * inch,
        topMargin=0.62 * inch,
        bottomMargin=0.68 * inch,
        title="Complete Project Report - Medical Camp Management System",
        author="Project Team",
        subject="Smart Event Planning Platform with Resource Coordination System",
    )
    story = []
    paragraph_lines: list[str] = []
    index = 0
    cover_heading_count = 0

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if paragraph_lines:
            raw = " ".join(line.strip() for line in paragraph_lines)
            if raw:
                story.append(Paragraph(inline_markup(raw), styles["ReportBody"]))
            paragraph_lines = []

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_paragraph()
            index += 1
            code_lines = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(html.escape(lines[index], quote=False))
                index += 1
            code_html = "<br/>".join(code_lines) or " "
            story.append(Paragraph(code_html, styles["ReportCode"]))
            index += 1
            continue

        if stripped.startswith("|"):
            flush_paragraph()
            table_rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                current = lines[index].strip()
                if not re.fullmatch(r"\|?[\s:|\-]+\|?", current):
                    table_rows.append(split_table_row(current))
                index += 1
            if table_rows:
                story.append(make_table(table_rows, document.width))
                story.append(Spacer(1, 7))
            continue

        if stripped == "## Abstract":
            flush_paragraph()
            story.append(PageBreak())
            story.append(Paragraph("Abstract", styles["ReportH1"]))
            index += 1
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            label = inline_markup(heading.group(2))
            if cover_heading_count == 0 and level == 1:
                story.append(Spacer(1, 0.55 * inch))
                story.append(Paragraph(label, styles["ReportTitle"]))
                cover_heading_count += 1
            elif cover_heading_count == 1 and level == 2:
                story.append(Paragraph(label, styles["ProjectTitle"]))
                cover_heading_count += 1
            elif cover_heading_count == 2 and level == 3:
                story.append(Paragraph(label, styles["CoverSubtitle"]))
                cover_heading_count += 1
            else:
                style_name = {1: "ReportH1", 2: "ReportH2", 3: "ReportH3"}[level]
                story.append(Paragraph(label, styles[style_name]))
            index += 1
            continue

        if stripped == "---":
            flush_paragraph()
            story.append(Spacer(1, 6))
            story.append(HRFlowable(width="100%", thickness=0.6, color=GRID, spaceAfter=7))
            index += 1
            continue

        bullet = re.match(r"^\s*[-+]\s+(.+)$", line)
        numbered = re.match(r"^\s*\d+\.\s+(.+)$", line)
        if bullet or numbered:
            flush_paragraph()
            ordered = numbered is not None
            items = []
            while index < len(lines):
                current = lines[index]
                match = re.match(r"^\s*[-+]\s+(.+)$", current) if not ordered else re.match(r"^\s*\d+\.\s+(.+)$", current)
                if not match:
                    break
                items.append(ListItem(Paragraph(inline_markup(match.group(1)), styles["ReportBody"]), leftIndent=7))
                index += 1
            story.append(ListFlowable(
                items,
                bulletType="1" if ordered else "bullet",
                start="1",
                leftIndent=18,
                bulletFontName=BODY_FONT,
                bulletFontSize=8,
                spaceAfter=5,
            ))
            continue

        if not stripped:
            flush_paragraph()
            index += 1
            continue

        paragraph_lines.append(line)
        index += 1

    flush_paragraph()
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    document.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
    print(f"Created {DESTINATION}")


if __name__ == "__main__":
    render()
