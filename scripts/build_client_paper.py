#!/usr/bin/env python3
"""Build the editable presenter handbook from its reviewed Markdown source.

Use the bundled document runtime. Render and inspect the resulting DOCX with
the documents skill renderer; this builder does not substitute for visual QA.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BLACK = "000000"


def clean_heading(text: str) -> str:
    """Keep timing information while using plain Word heading punctuation."""
    text = re.sub(r"(\d{2})(?::00)?[–-](\d{2})(?::00)?\s*[—-]\s*", lambda m: f"Minutes {int(m[1])} to {int(m[2])} ", text)
    text = text.replace("one-hour", "one hour").replace("sixty-minute", "sixty minute")
    text = re.sub(r"[‘’“”\"?:—–,:]", "", text)
    text = text.replace("'", "").replace("-", " ")
    return re.sub(r"\s+", " ", text).strip()


def element(name: str, **attrs):
    node = OxmlElement(name)
    for key, value in attrs.items():
        node.set(qn(key), str(value))
    return node


def font_style(style, size, *, bold=False):
    style.font.name = "Arial"
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor.from_string(BLACK)
    rpr = style.element.get_or_add_rPr()
    color = rpr.find(qn("w:color"))
    if color is not None:
        for key in ("w:themeColor", "w:themeTint", "w:themeShade"):
            color.attrib.pop(qn(key), None)


def hyperlink(paragraph, label, target):
    node = element("w:hyperlink")
    node.set(qn("r:id"), paragraph.part.relate_to(target, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True))
    run = element("w:r")
    props = element("w:rPr")
    props.append(element("w:color", **{"w:val": "1B506A"}))
    props.append(element("w:u", **{"w:val": "single"}))
    run.append(props)
    node_text = element("w:t")
    node_text.text = label
    run.append(node_text)
    node.append(run)
    paragraph._p.append(node)


def inline(paragraph, text, source, output):
    pattern = r"(\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*|`[^`]+`)"
    for chunk in re.split(pattern, text):
        if not chunk:
            continue
        match = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", chunk)
        if match:
            label, target = match.groups()
            if not target.startswith(("https://", "http://", "#")):
                target = os.path.relpath((source.parent / target).resolve(), output.parent)
            hyperlink(paragraph, label, target)
        else:
            run = paragraph.add_run(chunk.strip("*") if chunk.startswith("**") else chunk.strip("`") if chunk.startswith("`") else chunk)
            if chunk.startswith("**"):
                run.bold = True
            elif chunk.startswith("`"):
                run.font.name = "Courier New"
                run.font.size = Pt(9.5)


def set_section(section, landscape=False):
    section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    section.page_width = Inches(11.69 if landscape else 8.27)
    section.page_height = Inches(8.27 if landscape else 11.69)
    section.top_margin = Inches(0.66)
    section.bottom_margin = Inches(0.66)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    section.header_distance = Inches(0.28)
    section.footer_distance = Inches(0.3)


def make_flow_diagram(path):
    """A simplified explanatory diagram, separate from the full architecture."""
    image = Image.new("RGB", (2200, 1180), "white")
    draw = ImageDraw.Draw(image)
    face = "/System/Library/Fonts/Supplemental/Arial.ttf"
    boldface = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    regular = ImageFont.truetype(face, 40)
    bold = ImageFont.truetype(boldface, 44)
    small = ImageFont.truetype(face, 35)
    def box(x, y, title, lines):
        draw.rounded_rectangle((x, y, x+620, y+255), radius=18, fill="#F1F6F8", outline="#8EA8B4", width=3)
        draw.text((x+28, y+28), title, fill="black", font=bold)
        for j, line in enumerate(lines):
            draw.text((x+28, y+92+j*50), line, fill="#223B48", font=regular)
    def arrow(y, x1=680, x2=755):
        draw.line((x1, y, x2, y), fill="#255B75", width=7)
        draw.polygon([(x2, y), (x2-22, y-15), (x2-22, y+15)], fill="#255B75")
    draw.text((35, 30), "Refresh flow", fill="black", font=bold)
    box(35, 115, "Source records", ["Jira and generated GitHub", "Snowflake scenarios"])
    box(790, 115, "Fabric processing", ["Pipelines and Copy", "Normalization notebook"])
    box(1545, 115, "Prepared tables", ["Engineering lakehouse", "Snowflake lakehouse"])
    arrow(240)
    arrow(240, 1435, 1510)
    draw.text((35, 430), "Question flow", fill="black", font=bold)
    box(35, 515, "Signed in user", ["Claude or approved client", "Company Brain API token"])
    box(790, 515, "Azure MCP service", ["Validate and delegate", "Owner bound query job"])
    box(1545, 515, "Fabric data agent", ["Query selected tables", "Return source evidence"])
    arrow(640)
    arrow(640, 1435, 1510)
    draw.line((1855, 385, 1855, 497), fill="#255B75", width=6)
    draw.polygon([(1855, 497), (1840, 475), (1870, 475)], fill="#255B75")
    draw.text((35, 840), "The question reads prepared Fabric data. It does not start a source refresh.", fill="black", font=small)
    draw.text((35, 906), "Entra issues audience specific delegated tokens. Managed identity serves Azure dependencies.", fill="black", font=small)
    draw.text((35, 972), "The separate ontology MCP authorization issue remains unresolved.", fill="black", font=small)
    draw.text((35, 1080), "Simplified flow for discussion   •   Full topology is supplied with the architecture materials", fill="#405865", font=small)
    image.save(path)


def table(doc, rows, source, output, *, landscape=False):
    columns = len(rows[0])
    widths = {
        5: [1.35, 2.24, 2.22, 2.15, 2.23],
        4: [1.05, 0.75, 1.80, 3.17],
        3: [1.23, 2.77, 2.77],
    }.get(columns, [6.77/columns]*columns)
    if rows[0] in (["Slide", "Time", "Engineering subject"], ["Slide", "Time", "Subject"]):
        widths = [0.55, 0.85, 5.37]
    if rows[0][0] == "Demo-relative time":
        widths = [1.18, 2.0, 3.59]
    grid = doc.add_table(rows=1, cols=columns)
    grid.autofit = False
    for col, width in zip(grid.columns, widths):
        col.width = Inches(width)
    props = grid._tbl.tblPr
    borders = element("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(element(f"w:{side}", **{"w:val": "single", "w:sz": "5", "w:color": "D9D9D9"}))
    props.append(borders)
    for ri, values in enumerate(rows):
        row = grid.rows[0] if ri == 0 else grid.add_row()
        row._tr.get_or_add_trPr().append(element("w:cantSplit"))
        if ri == 0:
            row._tr.get_or_add_trPr().append(element("w:tblHeader", **{"w:val": "true"}))
        for ci, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcpr = cell._tc.get_or_add_tcPr()
            margins = element("w:tcMar")
            for side, amount in (("top", 100), ("bottom", 100), ("left", 110), ("right", 110)):
                margins.append(element(f"w:{side}", **{"w:w": amount, "w:type": "dxa"}))
            tcpr.append(margins)
            tcpr.append(element("w:shd", **{"w:fill": "E6EFF3" if ri == 0 else "FFFFFF" if ri % 2 else "F7F9FA"}))
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.05
            paragraph.paragraph_format.keep_with_next = ri == 0
            if ci == 0 and rows[0][0] in ("Time", "Demo-relative time") or rows[0][ci] == "Duration":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            inline(paragraph, value, source, output)
            for run in paragraph.runs:
                run.font.size = Pt(9.3 if not landscape else 9.5)
                if ri == 0:
                    run.bold = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build(source, output, work):
    work.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    set_section(doc.sections[0])
    doc.core_properties.title = clean_heading(source.read_text().splitlines()[0].lstrip("# "))
    doc.core_properties.subject = "Presenter handbook for a sixty minute client session"
    doc.core_properties.author = "Arvelis"
    doc.core_properties.last_modified_by = "Arvelis"
    doc.core_properties.comments = ""
    # The packaged Word default may carry a blue rule on Title. The handbook
    # deliberately uses plain black titles and no decorative paragraph borders.
    for border in doc.styles.element.xpath(".//w:pBdr"):
        border.getparent().remove(border)
    for name, size, bold in (("Normal", 10.5, False), ("Title", 29, True), ("Subtitle", 17, False), ("Heading 1", 17, True), ("Heading 2", 12.5, True), ("Heading 3", 11, True), ("List Bullet", 10.5, False)):
        font_style(doc.styles[name], size, bold=bold)
    normal = doc.styles["Normal"].paragraph_format
    normal.line_spacing = 1.06
    normal.space_after = Pt(5)
    normal.widow_control = True
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        style = doc.styles[name].paragraph_format
        style.space_before = Pt(13 if name != "Heading 1" else 0)
        style.space_after = Pt(7)
        style.keep_with_next = True
    doc.styles["Title"].paragraph_format.space_after = Pt(12)
    doc.styles["Subtitle"].paragraph_format.space_after = Pt(22)
    # Running navigation is useful for a long presenter handbook.
    header = doc.sections[0].header.paragraphs[0]
    header.add_run("Arvelis Company Brain").font.size = Pt(8.5)
    header.runs[0].font.color.rgb = RGBColor(0, 0, 0)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("Presenter handbook   |   ").font.size = Pt(8.5)
    field = element("w:fldSimple", **{"w:instr": "PAGE"})
    footer._p.append(field)
    flow_path = work / "explanatory-flows.png"
    make_flow_diagram(flow_path)
    lines = source.read_text().splitlines()
    i = 0
    landscape = False
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            table(doc, rows, source, output, landscape=landscape)
            continue
        if line.startswith("!["):
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.keep_with_next = True
            run = paragraph.add_run()
            shape = run.add_picture(str(flow_path), width=Inches(6.77))
            shape._inline.docPr.set("descr", "Separate source refresh and authenticated question flows. The data agent reads prepared Fabric tables; ontology authorization remains unresolved.")
            caption = doc.add_paragraph("Figure 1. Separate refresh and question flows. The companion architecture contains the full resource topology.")
            caption.paragraph_format.space_after = Pt(9)
            for run in caption.runs:
                run.font.size = Pt(9)
            i += 1
            continue
        heading = re.match(r"^(#{1,3}) (.*)$", line)
        if heading:
            depth, content = len(heading[1]), heading[2]
            if depth == 1:
                doc.add_paragraph(clean_heading(content), "Title")
            elif content in ("A one-hour technical deep dive", "A sixty-minute engineering deep dive", "A sixty-minute Fabric engineering deep dive"):
                doc.add_paragraph(clean_heading(content), "Subtitle")
            else:
                if content == "Component reference for follow-up questions":
                    set_section(doc.add_section(WD_SECTION_START.NEW_PAGE), landscape=True)
                    landscape = True
                elif landscape and depth == 2:
                    set_section(doc.add_section(WD_SECTION_START.NEW_PAGE), landscape=False)
                    landscape = False
                paragraph = doc.add_paragraph(clean_heading(content), "Heading 1" if depth == 2 else "Heading 2")
                if depth == 2 and not landscape and content not in ("Reading and supporting material", "The acceptance conversation to finish before handoff"):
                    paragraph.paragraph_format.page_break_before = True
                if content in ("Step 6: distinguish infrastructure identity from user access", "Explain cost as a set of drivers"):
                    paragraph.paragraph_format.page_break_before = True
            i += 1
            continue
        # Markdown prose is wrapped for source readability. Preserve its
        # paragraph boundaries instead of creating a Word paragraph per line.
        while i + 1 < len(lines):
            continuation = lines[i + 1].strip()
            if (not continuation or continuation.startswith(("#", "|", "![", "- ", "> "))
                    or re.match(r"\d+\.\s", continuation)):
                break
            line += " " + continuation
            i += 1
        paragraph = doc.add_paragraph(style="List Bullet" if line.startswith("- ") else "Normal")
        if line.startswith("- "):
            line = line[2:]
        elif line.startswith("> "):
            line = line[2:]
            paragraph.paragraph_format.left_indent = Inches(0.18)
            paragraph.paragraph_format.right_indent = Inches(0.18)
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(10)
        inline(paragraph, line, source, output)
        i += 1
    doc.save(output)
    print(output.relative_to(ROOT) if output.is_relative_to(ROOT) else output.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT/"docs/client-deep-dive/presenter-paper.md")
    parser.add_argument("--output", type=Path, default=ROOT/"docs/client-deep-dive/outputs/company-brain-presenter-paper.docx")
    parser.add_argument("--work", type=Path, default=ROOT/".local/client-deep-dive/doc-qa")
    args = parser.parse_args()
    build(args.source.resolve(), args.output.resolve(), args.work.resolve())


if __name__ == "__main__":
    main()
