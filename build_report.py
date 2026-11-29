"""build_report.py — Render report.md to report.pdf with reportlab.

Run:  .venv/bin/python build_report.py
      (reportlab lives in the venv; system python has no reportlab)

Converts the subset of Markdown used in report.md: #/##/### headings,
paragraphs, "- " bullets, fenced code blocks, "> " quotes, and | tables.
Also embeds architecture.png after the Approach section.
"""

import os
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak)

HERE = os.path.dirname(os.path.abspath(__file__))
MD_PATH = os.path.join(HERE, "report.md")
PDF_PATH = os.path.join(HERE, "report.pdf")
IMG_PATH = os.path.join(HERE, "architecture.png")

STYLES = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20,
                            leading=25, spaceAfter=4, textColor=colors.HexColor("#1a1a1a")),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=10,
                               leading=14, spaceAfter=2, textColor=colors.HexColor("#555555")),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14,
                         leading=18, spaceBefore=14, spaceAfter=6,
                         textColor=colors.HexColor("#1a73e8")),
    "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=12,
                         leading=16, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10.5,
                           leading=15, spaceAfter=6),
    "bullet": ParagraphStyle("bullet", parent=ParagraphStyle("b", fontName="Helvetica",
                             fontSize=10.5, leading=15),
                             leftIndent=14, bulletIndent=4, spaceAfter=3),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8.5, leading=12,
                           leftIndent=10, spaceAfter=6, textColor=colors.HexColor("#222222")),
    "quote": ParagraphStyle("quote", fontName="Helvetica-Oblique", fontSize=10.5,
                            leading=15, leftIndent=14, rightIndent=14,
                            spaceBefore=4, spaceAfter=8,
                            textColor=colors.HexColor("#333333")),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=9, leading=12),
    "cellH": ParagraphStyle("cellH", fontName="Helvetica-Bold", fontSize=9,
                            leading=12, textColor=colors.white),
}


def inline_markup(text: str) -> str:
    """Escape HTML, then convert **bold**, *italic* and `code` to reportlab tags."""
    text = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r'<font face="Courier">\1</font>', text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    return text


def parse_table(lines):
    """lines: consecutive '| ... |' rows. Returns a reportlab Table."""
    rows = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append(cells)
    # Drop the |---|---| separator row if present.
    rows = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]
    data = [[Paragraph(inline_markup(c), STYLES["cellH"] if i == 0 else STYLES["cell"])
             for c in row] for i, row in enumerate(rows)]
    table = Table(data, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a73e8")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f2f6fc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def build():
    with open(MD_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()

    story = []
    i = 0
    in_code = False
    code_buf = []
    inserted_diagram = False

    def flush_code():
        nonlocal code_buf
        if code_buf:
            story.append(Paragraph("<br/>".join(
                c.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                for c in code_buf), STYLES["code"]))
            code_buf = []

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            if in_code:
                flush_code()
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            story.append(parse_table(block))
            story.append(Spacer(1, 6))
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline_markup(line[2:]), STYLES["title"]))
        elif line.startswith("## "):
            title = line[3:]
            story.append(Paragraph(inline_markup(title), STYLES["h2"]))
            # Embed the architecture diagram right after the Approach section.
            if title.startswith("2. Approach") and not inserted_diagram \
                    and os.path.exists(IMG_PATH):
                story.append(Image(IMG_PATH, width=440, height=528))
                story.append(Spacer(1, 6))
                inserted_diagram = True
        elif line.startswith("### "):
            story.append(Paragraph(inline_markup(line[4:]), STYLES["h3"]))
        elif line.startswith("> "):
            story.append(Paragraph(inline_markup(line[2:]), STYLES["quote"]))
        elif line.startswith("- "):
            story.append(Paragraph(inline_markup(line[2:]), STYLES["bullet"],
                                   bulletText="•"))
        else:
            story.append(Paragraph(inline_markup(line), STYLES["body"]))
        i += 1
    flush_code()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#888888"))
        canvas.drawString(20 * mm, 12 * mm,
                          "Drone Security Analyst Agent — FlytBase AI Engineer Assignment — Manthan Kadam")
        canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(PDF_PATH, pagesize=A4,
                          leftMargin=20 * mm, rightMargin=20 * mm,
                          topMargin=18 * mm, bottomMargin=18 * mm,
                          title="Drone Security Analyst Agent — Assignment Report",
                          author="Manthan Kadam")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=footer)])
    doc.build(story)
    print(f"Wrote {PDF_PATH} ({os.path.getsize(PDF_PATH)} bytes)")


if __name__ == "__main__":
    build()
