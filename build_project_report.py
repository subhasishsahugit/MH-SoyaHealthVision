"""Generate MHsoy2_Project_Report.docx following the NIST University B.Tech Project Report format.

All figures, numbers, dataset counts, hardware timings, ONNX parity measurements,
references, and code listings are sourced directly from D:\\MHsoy2.
"""

from pathlib import Path
import re
from docx import Document
from docx.shared import Inches, Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = Path(r"D:\MHsoy2")
FIG = ROOT / "website" / "assets" / "figures"
WEB = ROOT / "website" / "assets"
RA = ROOT / "report_assets"
OUT_DOCX = ROOT / "MHsoy2_Project_Report.docx"

FONT_NAME = "Times New Roman"
CODE_FONT = "Consolas"
BLACK = RGBColor(0x00, 0x00, 0x00)
NAVY = RGBColor(0x00, 0x2A, 0x7E)
DARK_GRAY = RGBColor(0x33, 0x33, 0x33)

_bm_counter = 100


def _next_bm_id():
    global _bm_counter
    _bm_counter += 1
    return str(_bm_counter)


def add_bookmark(paragraph, name):
    """Wrap paragraph content in a Word bookmark so PAGEREF resolves its exact page."""
    bm_id = _next_bm_id()
    p_el = paragraph._p
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), bm_id)
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), bm_id)
    # Place bookmarkStart after pPr if present
    p_pr = p_el.find(qn("w:pPr"))
    if p_pr is not None:
        p_pr.addnext(start)
    else:
        p_el.insert(0, start)
    p_el.append(end)


def add_field(paragraph, instr, placeholder="1", font_name=FONT_NAME, size=12, bold=False, italic=False):
    """Append an OOXML complex field (PAGE, SECTIONPAGES, PAGEREF) with run styling."""
    def _make_run():
        r = paragraph.add_run()
        r.font.name = font_name
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = BLACK
        return r

    r_begin = _make_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld_begin)

    r_instr = _make_run()
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    r_instr._r.append(instr_el)

    r_sep = _make_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    r_val = _make_run()
    r_val.text = placeholder

    r_end = _make_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def configure_section_page_setup(section, num_fmt="decimal", start_num=1, link_footer=False):
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)
    section.footer_distance = Inches(0.45)
    section.header_distance = Inches(0.45)

    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNum = OxmlElement("w:pgNumType")
    pgNum.set(qn("w:fmt"), num_fmt)
    if start_num is not None:
        pgNum.set(qn("w:start"), str(start_num))
    sectPr.append(pgNum)

    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = link_footer


def style_run(run, size=12, bold=False, italic=False, color=BLACK, font_name=FONT_NAME):
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)


def _append_formatted_runs(p, text, size=12, bold=False, italic=False):
    """Render inline `code` segments cleanly without raw Markdown backticks, adding safe slash breaks."""
    parts = re.split(r"(`[^`]+`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            token = part[1:-1].replace("\\", "\\\u200b").replace("/", "/\u200b")
            r = p.add_run(token)
            style_run(r, size=max(9.5, size - 1.5), bold=bold, italic=italic, font_name=CODE_FONT)
        else:
            r = p.add_run(part)
            style_run(r, size=size, bold=bold, italic=italic)


def add_body_p(doc, text="", bold_prefix=None, justify=True, space_after=6, size=12, line_spacing=1.5, bold=False, italic=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        style_run(r0, size=size, bold=True)
    if text:
        _append_formatted_runs(p, text, size=size, bold=bold, italic=italic)
    return p


def add_bullet_p(doc, bold_prefix, text, space_after=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.30)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    rb = p.add_run("\u2022  ")
    style_run(rb, size=12, bold=True)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        style_run(r0, size=12, bold=True)
    _append_formatted_runs(p, text, size=12)
    return p


def add_equation_p(doc, formula_text, eq_num):
    """Render centered equation with right-aligned equation number using a clean borderless table."""
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(tbl)
    tbl.columns[0].width = Inches(4.95)
    tbl.columns[1].width = Inches(0.80)
    c0, c1 = tbl.cell(0, 0), tbl.cell(0, 1)
    c0.width = Inches(4.95)
    c1.width = Inches(0.80)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(4)
    p0.paragraph_format.space_after = Pt(4)
    r0 = p0.add_run(formula_text)
    style_run(r0, size=11.5, italic=True)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(4)
    p1.paragraph_format.space_after = Pt(4)
    r1 = p1.add_run(f"({eq_num})")
    style_run(r1, size=11.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_front_heading(doc, title, bm_name, toc_entries):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    style_run(r, size=16, bold=True)
    add_bookmark(p, bm_name)
    toc_entries.append((0, title, bm_name, None))
    return p


def add_chapter(doc, num, title, bm_start, bm_end, toc_entries, page_break=True):
    if page_break:
        doc.add_page_break()
    p_chap = doc.add_paragraph()
    p_chap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_chap.paragraph_format.space_before = Pt(0)
    p_chap.paragraph_format.space_after = Pt(10)
    p_chap.paragraph_format.keep_with_next = True
    rc = p_chap.add_run(f"CHAPTER {num}")
    style_run(rc, size=16, bold=True)
    add_bookmark(p_chap, bm_start)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(10)
    p_title.paragraph_format.keep_with_next = True
    rt = p_title.add_run(f"{num}. {title}")
    style_run(rt, size=15, bold=True)

    toc_entries.append((1, f"{num}. {title}", bm_start, bm_end))
    return p_title


def add_section_h2(doc, num_str, title, bm_name, toc_entries):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    label = f"{num_str} {title}"
    r = p.add_run(label)
    style_run(r, size=13.5, bold=True)
    add_bookmark(p, bm_name)
    toc_entries.append((2, label, bm_name, None))
    return p


def add_section_h3(doc, num_str, title, bm_name=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(f"{num_str} {title}")
    style_run(r, size=12, bold=True)
    if bm_name:
        add_bookmark(p, bm_name)
    return p


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders_grid(tbl, color="000000", sz="4"):
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_borders_none(tbl):
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_repeat_header_and_cant_split(row, is_header=False):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    if is_header:
        trPr.append(OxmlElement("w:tblHeader"))


def add_data_table(doc, tab_num, caption_text, headers, rows, col_widths, table_entries, bm_name=None, font_size=10.0, center_cols=None):
    """Insert a styled academic grid table with caption recorded in List of Tables."""
    if bm_name is None:
        bm_name = f"BM_TAB_{tab_num.replace('.', '_')}"
    if center_cols is None:
        center_cols = set(range(1, len(headers)))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.keep_with_next = True
    rc = p_cap.add_run(f"Table {tab_num}: {caption_text}")
    style_run(rc, size=11, bold=True)
    add_bookmark(p_cap, bm_name)
    table_entries.append((tab_num, caption_text.upper(), bm_name))

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders_grid(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    set_repeat_header_and_cant_split(hdr_row, is_header=True)
    for ci, h_txt in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Inches(col_widths[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "E8EEF5")
        set_cell_margins(cell, top=75, bottom=75, left=85, right=85)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(str(h_txt))
        style_run(r, size=font_size, bold=True)

    # Body rows
    for ri, row_vals in enumerate(rows):
        row = tbl.rows[ri + 1]
        set_repeat_header_and_cant_split(row, is_header=False)
        bg = "FFFFFF" if ri % 2 == 0 else "F7FAFD"
        is_total_row = str(row_vals[0]).startswith("Total") or str(row_vals[0]).startswith("This Work")
        for ci, val in enumerate(row_vals):
            cell = row.cells[ci]
            cell.width = Inches(col_widths[ci])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, "EEF4FB" if is_total_row else bg)
            set_cell_margins(cell, top=55, bottom=55, left=85, right=85)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            style_run(r, size=font_size, bold=is_total_row)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)


def add_figure(doc, fig_num, caption_text, img_path, fig_entries, width_in=5.55, bm_name=None):
    if bm_name is None:
        bm_name = f"BM_FIG_{fig_num.replace('.', '_')}"
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.keep_with_next = True
    r_img = p_img.add_run()
    r_img.add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(f"Fig. {fig_num}: {caption_text}")
    style_run(rc, size=11, bold=True)
    add_bookmark(p_cap, bm_name)
    fig_entries.append((fig_num, caption_text.upper(), bm_name))


def add_paired_phone_figures(doc, fig_num, caption_text, img_left, label_left, img_right, label_right, fig_entries, bm_name=None):
    """Display two portrait Android phone screenshots side-by-side cleanly."""
    if bm_name is None:
        bm_name = f"BM_FIG_{fig_num.replace('.', '_')}"
    tbl = doc.add_table(rows=2, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(tbl)
    for row in tbl.rows:
        set_repeat_header_and_cant_split(row, is_header=False)
    for ci in (0, 1):
        tbl.columns[ci].width = Inches(2.85)
        tbl.cell(0, ci).width = Inches(2.85)
        tbl.cell(1, ci).width = Inches(2.85)

    for ci, (img_p, sublbl) in enumerate([(img_left, label_left), (img_right, label_right)]):
        p0 = tbl.cell(0, ci).paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.space_before = Pt(2)
        p0.paragraph_format.space_after = Pt(2)
        p0.paragraph_format.keep_with_next = True
        p0.add_run().add_picture(str(img_p), width=Inches(2.35))

        p1 = tbl.cell(1, ci).paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(4)
        r = p1.add_run(sublbl)
        style_run(r, size=10, italic=True, color=DARK_GRAY)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(f"Fig. {fig_num}: {caption_text}")
    style_run(rc, size=11, bold=True)
    add_bookmark(p_cap, bm_name)
    fig_entries.append((fig_num, caption_text.upper(), bm_name))


def add_code_block(doc, title, file_path, start_line, end_line):
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_hdr.paragraph_format.space_before = Pt(8)
    p_hdr.paragraph_format.space_after = Pt(3)
    p_hdr.paragraph_format.keep_with_next = True
    r_hdr = p_hdr.add_run(f"Listing: {title} ({Path(file_path).as_posix()}, Lines {start_line}-{end_line})")
    style_run(r_hdr, size=11, bold=True)

    lines = Path(file_path).read_text(encoding="utf-8", errors="replace").splitlines()
    snippet = "\n".join(lines[start_line - 1 : end_line])

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Inches(5.75)
    set_cell_shading(cell, "F5F7FA")
    set_cell_margins(cell, top=80, bottom=80, left=110, right=100)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:left w:val="single" w:sz="12" w:space="0" w:color="1F4E79"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(snippet)
    style_run(r, size=8.5, font_name=CODE_FONT, color=RGBColor(0x11, 0x18, 0x27))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def build_front_matter(doc, toc_bm_target, lof_bm_target, lot_bm_target):
    # --- PAGE i: COVER PAGE (Section 1, no page number) ---
    sec1 = doc.sections[0]
    configure_section_page_setup(sec1, num_fmt="lowerRoman", start_num=1, link_footer=False)

    def _center_p(text, size, bold=False, italic=False, sb=0, sa=6, line=1.15):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(sb)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = line
        r = p.add_run(text)
        style_run(r, size=size, bold=bold, italic=italic)
        return p

    p0 = _center_p(
        "LEAKAGE-CONTROLLED SOYBEAN FOLIAR AND UAV CANOPY DISEASE CLASSIFICATION USING CONVNEXT, SWIN AND MOBILEVIT-V2 WITH OFFLINE MOBILE AND WEB DEPLOYMENT",
        size=18,
        bold=True,
        sb=18,
        sa=14,
        line=1.25,
    )
    add_bookmark(p0, "BM_TITLE")
    _center_p("A Project Report", size=14, bold=True, sa=6)
    _center_p("(Project ID: 37054)", size=12, bold=True, sa=12)
    _center_p("Submitted by:", size=14, bold=True, italic=True, sa=10)

    students = [
        ("Priti Priyadarshani", "202327528"),
        ("Rahul Kumar Panda", "202314564"),
        ("Subhasish Sahu", "202314600"),
        ("Asish Choudhury", "202320535"),
    ]
    for name, roll in students:
        _center_p(f"{name} ({roll})", size=14, bold=True, sa=6)

    _center_p("in partial fulfillment for the award of the degree", size=13, bold=True, italic=True, sb=14, sa=4)
    _center_p("of", size=13, bold=True, italic=True, sa=4)
    _center_p("BACHELOR OF TECHNOLOGY", size=14, bold=True, sa=4)
    _center_p("IN", size=13, bold=True, sa=4)
    _center_p("COMPUTER SCIENCE AND ENGINEERING", size=14, bold=True, sa=8)
    _center_p("at", size=12, bold=True, sa=6)

    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_logo.paragraph_format.space_before = Pt(2)
    p_logo.paragraph_format.space_after = Pt(8)
    p_logo.add_run().add_picture(str(RA / "nist_logo_pdf_0.png"), width=Inches(1.55))

    _center_p("NIST UNIVERSITY, BERHAMPUR", size=14, bold=True, sa=2)
    _center_p("ODISHA (INDIA) - 761008", size=13, bold=True, sa=14)
    _center_p("NOVEMBER 2026", size=12, bold=True, sa=0)

    # --- SECTION 2: FRONT MATTER (ii, iii, iv...) ---
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_page_setup(sec2, num_fmt="lowerRoman", start_num=2, link_footer=False)
    fp = sec2.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(fp, "PAGE", placeholder="ii", size=12, bold=True)

    toc_entries = [(0, "TITLE PAGE", "BM_TITLE", None)]

    # Page ii: DECLARATION
    add_front_heading(doc, "DECLARATION", "BM_DECLARATION", toc_entries)
    add_body_p(
        doc,
        text=(
            "We hereby declare that the project work entitled “LEAKAGE-CONTROLLED SOYBEAN "
            "FOLIAR AND UAV CANOPY DISEASE CLASSIFICATION USING CONVNEXT, SWIN AND MOBILEVIT-V2 "
            "WITH OFFLINE MOBILE AND WEB DEPLOYMENT” (Project ID: 37054), submitted in partial "
            "fulfillment of the requirements for the award of the degree of Bachelor of Technology "
            "in Computer Science and Engineering at NIST University, Berhampur, is an authentic record "
            "of our original work carried out under the guidance of Prof. Saubhagya Ranjan Nath. "
            "The matter embodied in this report has not been submitted elsewhere for the award of any "
            "other degree, diploma, fellowship, or similar title."
        ),
    )
    add_body_p(doc, text="", space_after=24)
    # 4 student signatures in clean 2x2 table + Place/Date
    sig_tbl = doc.add_table(rows=2, cols=2)
    sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(sig_tbl)
    for r in sig_tbl.rows:
        set_repeat_header_and_cant_split(r)
    for idx, (nm, rl) in enumerate(students):
        cell = sig_tbl.cell(idx // 2, idx % 2)
        cell.width = Inches(2.85)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(18)
        p.paragraph_format.space_after = Pt(18)
        run = p.add_run(f"_________________________\n{nm}\nRoll No: {rl}")
        style_run(run, size=11.5, bold=True)

    add_body_p(doc, text="Place: Berhampur", bold=True, justify=False, space_after=6)
    add_body_p(doc, text="Date:", bold=True, justify=False, space_after=0)

    # Page iii: CERTIFICATE
    doc.add_page_break()
    add_front_heading(doc, "CERTIFICATE", "BM_CERTIFICATE", toc_entries)
    add_body_p(
        doc,
        text=(
            "This is to certify that the project entitled “LEAKAGE-CONTROLLED SOYBEAN FOLIAR AND UAV "
            "CANOPY DISEASE CLASSIFICATION USING CONVNEXT, SWIN AND MOBILEVIT-V2 WITH OFFLINE MOBILE "
            "AND WEB DEPLOYMENT” (Project ID: 37054) is a bona fide record of original project work "
            "carried out by Priti Priyadarshani (202327528), Rahul Kumar Panda (202314564), Subhasish "
            "Sahu (202314600), and Asish Choudhury (202320535), students of Bachelor of Technology "
            "(Computer Science and Engineering) at NIST University, Berhampur, Odisha, during the "
            "academic session 2023–27 in partial fulfillment of the requirements for the award of the "
            "degree of Bachelor of Technology, and that this work has not previously formed the basis "
            "for any other degree, diploma, or certificate."
        ),
    )
    add_body_p(doc, text="", space_after=36)
    cert_tbl = doc.add_table(rows=1, cols=2)
    cert_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(cert_tbl)
    c_hod, c_guide = cert_tbl.cell(0, 0), cert_tbl.cell(0, 1)
    c_hod.width = Inches(2.85)
    c_guide.width = Inches(2.85)
    ph = c_hod.paragraphs[0]
    ph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    style_run(ph.add_run("_________________________\nSignature of the HOD\nDr. Brojo Kishore Mishra\nDept. of CSE, NIST University"), size=11.5, bold=True)
    pg = c_guide.paragraphs[0]
    pg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    style_run(pg.add_run("_________________________\nSignature of the Guide\nProf. Saubhagya Ranjan Nath\nDept. of CSE, NIST University"), size=11.5, bold=True)

    p_ext = doc.add_paragraph()
    p_ext.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ext.paragraph_format.space_before = Pt(48)
    p_ext.paragraph_format.space_after = Pt(28)
    style_run(p_ext.add_run("_________________________\nExternal Examiner"), size=12, bold=True)

    add_body_p(doc, text="Place: Berhampur", bold=True, justify=False, space_after=6)
    add_body_p(doc, text="Date:", bold=True, justify=False, space_after=0)

    # Page iv: ABSTRACT
    doc.add_page_break()
    add_front_heading(doc, "ABSTRACT", "BM_ABSTRACT", toc_entries)
    add_body_p(
        doc,
        space_after=5,
        line_spacing=1.35,
        text=(
            "Soybean crops across Maharashtra cover nearly 3.8 million hectares and face recurrent yield "
            "losses from fungal, viral, and insect foliar stresses. While automated deep vision systems "
            "offer scalable field screening via smartphones and uncrewed aerial vehicles (UAVs), prior "
            "studies on the public MH-SoyaHealthVision V1 dataset exhibit two methodological limitations: "
            "(1) pruning the six-class ground foliar label space down to four classes by removing Septoria "
            "brown spot and frog-eye leaf spot, which artificially simplifies recognition, and (2) relying on "
            "unaudited image-level random splits that allow near-identical burst frames to leak across "
            "training and evaluation partitions."
        ),
    )
    add_body_p(
        doc,
        space_after=5,
        line_spacing=1.35,
        text=(
            "In this project, we establish an end-to-end, leakage-controlled multimodal benchmark and deploy "
            "its models into both a CUDA-accelerated Web Diagnostic Studio and a fully offline Universal "
            "Android application. Starting from 5,624 extracted MH-SoyaHealthVision V1 images (2,782 ground "
            "leaf photos and 2,842 UAV canopy frames), SHA-256 cryptographic hashing purges 20 exact byte "
            "clones (13 leaf and 7 UAV), leaving 2,769 curated foliar images and 2,835 UAV frames (5,604 "
            "usable samples). A 64-bit difference hash (dHash, Hamming distance <= 4) audit with Disjoint "
            "Set Union clustering identifies 0 near-duplicate clusters among ground leaves and 71 burst "
            "clusters spanning 192 UAV frames. Deterministic StratifiedGroupKFold (5 folds, seed 42) assigns "
            "60% training, 20% validation, and 20% held-out testing without any cluster straddling split "
            "boundaries."
        ),
    )
    add_body_p(
        doc,
        space_after=4,
        line_spacing=1.35,
        text=(
            "Three distinct architectural families—ConvNeXt-Tiny (27.82 M parameters), Swin-Tiny (27.52 M), "
            "and MobileViT-v2 (4.39 M)—are trained under standardized two-phase mixed-precision optimization at "
            "320x320 native resolution. On the six-class leaf test fold (n = 554), ConvNeXt-Tiny leads single-run "
            "accuracy at 77.62% and macro F1 at 75.85% (95% bootstrap CI 71.74–79.61%), followed by MobileViT-v2 "
            "at 74.15% macro F1 and Swin-Tiny at 71.13%. Three-seed replication reveals natural variance (mean "
            "macro F1 74.17%, 73.12%, and 72.21%). Restoring Septoria and frog-eye spots imposes a 12.34 to 15.50 "
            "point macro F1 penalty relative to matched four-class training, while on the four-class UAV canopy "
            "test fold (n = 567) MobileViT-v2 achieves 99.47% accuracy (only 3 errors). All three models are "
            "exported to self-contained ONNX graphs with simultaneous ReLU Class Activation Map (CAM) heads and "
            "packaged inside a Universal APK running offline via ONNX Runtime 1.32.0 with disease mitigation guidance."
        ),
    )

    # Page v: ACKNOWLEDGEMENT
    doc.add_page_break()
    add_front_heading(doc, "ACKNOWLEDGEMENT", "BM_ACK", toc_entries)
    add_body_p(
        doc,
        text=(
            "We express our heartfelt gratitude to our project guide, Prof. Saubhagya Ranjan Nath, Department "
            "of Computer Science and Engineering, NIST University, Berhampur, for his invaluable technical "
            "mentorship, encouragement, and constructive feedback throughout every phase of dataset curation, "
            "model benchmarking, statistical auditing, and mobile/web deployment."
        ),
    )
    add_body_p(
        doc,
        text=(
            "We are sincerely thankful to Dr. Brojo Kishore Mishra, Head of the Department of Computer "
            "Science and Engineering, for providing academic guidance, computing facilities, and continuous "
            "motivation that enabled the timely completion of this project."
        ),
    )
    add_body_p(
        doc,
        text=(
            "We also thank the authors of MH-SoyaHealthVision for openly releasing the field foliar and UAV "
            "canopy dataset under a CC BY 4.0 license, our faculty evaluators for insightful design suggestions, "
            "and our peers and families for their constant encouragement."
        ),
    )
    add_body_p(doc, text="", space_after=24)
    p_ack_sig = doc.add_paragraph()
    p_ack_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_ack_sig.paragraph_format.space_after = Pt(6)
    style_run(
        p_ack_sig.add_run(
            "Priti Priyadarshani (202327528)\n"
            "Rahul Kumar Panda (202314564)\n"
            "Subhasish Sahu (202314600)\n"
            "Asish Choudhury (202320535)"
        ),
        size=12,
        bold=True,
    )

    # Placeholder slots filled after body bookmarks are created (we insert empty tables at bookmarks!)
    doc.add_page_break()
    add_front_heading(doc, "CONTENTS", "BM_CONTENTS", toc_entries)
    p_toc_anchor = doc.add_paragraph()
    p_toc_anchor.paragraph_format.space_after = Pt(0)

    doc.add_page_break()
    add_front_heading(doc, "LIST OF FIGURES", "BM_LOF", toc_entries)
    p_lof_anchor = doc.add_paragraph()
    p_lof_anchor.paragraph_format.space_after = Pt(0)

    doc.add_page_break()
    add_front_heading(doc, "LIST OF TABLES", "BM_LOT", toc_entries)
    p_lot_anchor = doc.add_paragraph()
    p_lot_anchor.paragraph_format.space_after = Pt(0)

    return toc_entries, p_toc_anchor, p_lof_anchor, p_lot_anchor


def populate_front_index_tables(doc, toc_entries, fig_entries, table_entries, p_toc_anchor, p_lof_anchor, p_lot_anchor):
    """Build Contents, List of Figures, and List of Tables directly at front-matter anchors using live PAGEREF fields."""
    # Helper to create an index table and move it immediately before an anchor paragraph
    def _build_index_table(anchor_p, col_hdrs, widths, rows_spec):
        tbl = doc.add_table(rows=1 + len(rows_spec), cols=len(col_hdrs))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders_none(tbl)

        hdr = tbl.rows[0]
        set_repeat_header_and_cant_split(hdr, is_header=True)
        for ci, h_txt in enumerate(col_hdrs):
            cell = hdr.cells[ci]
            cell.width = Inches(widths[ci])
            set_cell_margins(cell, top=50, bottom=80, left=60, right=60)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if ci == len(col_hdrs) - 1 else WD_ALIGN_PARAGRAPH.LEFT
            style_run(p.add_run(h_txt), size=12, bold=True)
            # Bottom rule under header row
            tcPr = cell._tc.get_or_add_tcPr()
            tcPr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>'))

        for ri, spec in enumerate(rows_spec):
            row = tbl.rows[ri + 1]
            set_repeat_header_and_cant_split(row, is_header=False)
            for ci in range(len(col_hdrs)):
                row.cells[ci].width = Inches(widths[ci])
                set_cell_margins(row.cells[ci], top=32, bottom=32, left=60, right=60)

            kind = spec[0]
            if kind == "toc":
                level, label, bm_start, bm_end = spec[1:]
                c0, c1 = row.cells[0], row.cells[1]
                p0 = c0.paragraphs[0]
                p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p0.paragraph_format.space_before = Pt(0)
                p0.paragraph_format.space_after = Pt(0)
                p0.paragraph_format.line_spacing = 1.25
                if level == 2:
                    p0.paragraph_format.left_indent = Inches(0.28)
                style_run(p0.add_run(label), size=11.5, bold=(level <= 1))

                p1 = c1.paragraphs[0]
                p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p1.paragraph_format.space_before = Pt(0)
                p1.paragraph_format.space_after = Pt(0)
                p1.paragraph_format.line_spacing = 1.25
                add_field(p1, f"PAGEREF {bm_start} \\* MERGEFORMAT", placeholder="1", size=11.5, bold=(level <= 1))
                if bm_end:
                    r_dash = p1.add_run("-")
                    style_run(r_dash, size=11.5, bold=(level <= 1))
                    add_field(p1, f"PAGEREF {bm_end} \\* MERGEFORMAT", placeholder="1", size=11.5, bold=(level <= 1))
            else:
                sl_no, title_txt, bm_name = spec[1:]
                c0, c1, c2 = row.cells[0], row.cells[1], row.cells[2]
                for c, txt, align in [(c0, sl_no, WD_ALIGN_PARAGRAPH.LEFT), (c1, title_txt, WD_ALIGN_PARAGRAPH.LEFT)]:
                    p = c.paragraphs[0]
                    p.alignment = align
                    p.paragraph_format.space_before = Pt(0)
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = 1.2
                    style_run(p.add_run(txt), size=11)
                p2 = c2.paragraphs[0]
                p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p2.paragraph_format.space_before = Pt(0)
                p2.paragraph_format.space_after = Pt(0)
                p2.paragraph_format.line_spacing = 1.2
                add_field(p2, f"PAGEREF {bm_name} \\* MERGEFORMAT", placeholder="1", size=11)

        # Move table XML directly before anchor_p
        anchor_p._p.addprevious(tbl._tbl)

    toc_specs = [("toc", lvl, lbl, bs, be) for (lvl, lbl, bs, be) in toc_entries]
    _build_index_table(p_toc_anchor, ["PARTICULARS", "INDEX"], [4.65, 1.10], toc_specs)

    lof_specs = [("fig", num, cap, bm) for (num, cap, bm) in fig_entries]
    _build_index_table(p_lof_anchor, ["Sl NO.", "NAME", "INDEX"], [0.75, 4.20, 0.80], lof_specs)

    lot_specs = [("tab", num, cap, bm) for (num, cap, bm) in table_entries]
    _build_index_table(p_lot_anchor, ["Sl NO.", "NAME", "INDEX"], [0.75, 4.20, 0.80], lot_specs)


def build_body(doc, toc_entries, fig_entries, table_entries):
    # --- SECTION 3: BODY CHAPTERS 1..7 (Arabic Page 1 of N) ---
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_page_setup(sec3, num_fmt="decimal", start_num=1, link_footer=False)
    fp = sec3.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run(fp.add_run("Page "), size=12, bold=True)
    add_field(fp, "PAGE", placeholder="1", size=12, bold=True)
    style_run(fp.add_run(" of "), size=12, bold=True)
    add_field(fp, "SECTIONPAGES", placeholder="55", size=12, bold=True)

    # =========================================================================
    # CHAPTER 1: INTRODUCTION
    # =========================================================================
    add_chapter(doc, 1, "INTRODUCTION", "BM_CH1", "BM_CH1_END", toc_entries, page_break=False)

    add_section_h2(doc, "1.1", "PROJECT INTRODUCTION", "BM_SEC_1_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "Soybean (Glycine max) is one of India's primary oilseed and protein crops, with Maharashtra "
            "cultivating roughly 3.8 million hectares annually. Across this agricultural belt, yield stability "
            "is repeatedly threatened by foliar pathogens—especially Asian soybean rust (Phakopsora pachyrhizi), "
            "Septoria brown spot (Septoria glycines), frog-eye leaf spot (Cercospora sojina), and soybean "
            "mosaic virus (SMV)—alongside defoliating insect pests such as Spodoptera litura and semilooper larvae. "
            "Manual visual scouting over thousands of small-holder plots is slow, subjective, and inconsistent "
            "across human scouts because early fungal lesions exhibit overlapping necrotic morphologies."
        ),
    )
    add_body_p(
        doc,
        text=(
            "Deep convolutional neural networks (ConvNeXt) and vision transformers (Swin Transformer, MobileViT-v2) "
            "enable rapid plant pathology triage using handheld smartphone cameras and low-altitude agricultural "
            "drones (UAVs). However, early laboratory benchmarks such as PlantVillage report accuracies exceeding "
            "95% on plain uniform backgrounds that rarely transfer to soil-cluttered, glare-heavy field imagery. "
            "Furthermore, even on realistic Indian field collections such as MH-SoyaHealthVision V1, prior studies "
            "evaluated pruned four-class leaf subsets or un-audited random image splits, obscuring true field "
            "difficulty and omitting deployable mobile inference with practical agronomic treatment advice."
        ),
    )

    add_section_h2(doc, "1.2", "PROBLEM STATEMENT", "BM_SEC_1_2", toc_entries)
    add_body_p(
        doc,
        text=(
            "After auditing published soybean leaf and UAV benchmarks on MH-SoyaHealthVision, four concrete "
            "research and deployment gaps were identified that define the problem scope of this project:"
        ),
    )
    add_bullet_p(
        doc,
        "Four-Class Leaf Pruning Illusion: ",
        "Published multi-scale leaf baselines evaluated only four leaf categories (87.08%), dropping Septoria "
        "brown spot and frog-eye leaf spot—precisely the two look-alike necrotic spot classes that make six-class "
        "field scouting challenging."
    )
    add_bullet_p(
        doc,
        "Split Leakage in Sequential UAV Bursts: ",
        "Standard random image-level 70:15:15 splits allow near-identical frames captured milliseconds apart in "
        "a drone burst or duplicate image clones to appear in both training and test folds, artificially inflating accuracy."
    )
    add_bullet_p(
        doc,
        "Unverified Parameter vs. Latency Assumptions: ",
        "Edge architecture comparisons often assume fewer floating-point parameters directly imply lower wall-clock "
        "latency on GPUs and mobile accelerators, overlooking memory-bandwidth bottlenecks in separable attention."
    )
    add_bullet_p(
        doc,
        "Lack of Explainable Offline Field Tools: ",
        "Farmers in rural regions with intermittent cellular connectivity need an offline Android app—not just "
        "Python scripts—offering model switching, lesion activation heatmaps, and dosage-level mitigation advice."
    )

    add_section_h2(doc, "1.3", "PROJECT OVERVIEW", "BM_SEC_1_3", toc_entries)
    add_body_p(
        doc,
        text=(
            "The MHsoy2 project delivers a unified, reproducible benchmark alongside production-ready Web and Android "
            "diagnostic software. Every raw archive from Mendeley Data V1 (10 archives, 10,471,350,376 bytes) undergoes "
            "cryptographic SHA-256 clone removal and 64-bit dHash clustering before group-stratified five-fold "
            "splitting (60% train, 20% validation, 20% held-out test). Under identical preprocessing (320x320 native "
            "crops) and two-phase AdamW optimization, we evaluate ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 across "
            "six-class foliar, matched four-class foliar, and four-class UAV canopy tasks with 2,000-sample bootstrap "
            "confidence intervals, exact two-sided McNemar significance testing, and three-seed stability checks."
        ),
    )
    add_body_p(
        doc,
        text=(
            "For practical farm deployment, trained checkpoints are connected to two synchronized user-facing interfaces: "
            "(1) a CUDA-accelerated Live Disease Recognition Studio web portal (`website/server.py`) with interactive "
            "leaderboard tables and confusion matrices, and (2) an offline-first Universal Android APK (`MHsoy2 Diagnose`) "
            "bundling self-contained ONNX graphs (`ConvNeXt-Tiny`, `MobileViT-v2`, and `UAV MobileViT-v2`) with "
            "simultaneous ReLU Class Activation Map (CAM) visualization and actionable fungicide/IPM guides."
        ),
    )

    add_data_table(
        doc,
        "1.1",
        "MHsoy2 Project Architecture, Benchmark Tasks, and Deployment Summary",
        ["Component", "Task / Scope", "Key Verified Result", "Deployment Artifact"],
        [
            ["Foliar 6-Class", "Full 6 leaf classes (2,769 clean, 554 test)", "ConvNeXt-Tiny: 77.62% Acc / 75.85% F1", "leaf6_convnext_tiny.onnx (106.23 MB)"],
            ["Foliar 6-Class Edge", "Compact hybrid backbone (4.39M params)", "MobileViT-v2: 75.81% Acc / 74.15% F1", "leaf6_mobilevitv2_100.onnx (16.84 MB)"],
            ["Foliar 4-Class Matched", "Pruning ablation vs Mohanty et al.", "Ensemble: 87.37% Acc (gap 12.34-15.50 pts)", "Matched evaluation checkpoints (.pt)"],
            ["UAV Canopy 4-Class", "Aerial drone frames (2,835 clean, 567 test)", "MobileViT-v2: 99.47% Acc (3 errors)", "uav4_mobilevitv2_100.onnx (16.84 MB)"],
            ["Offline Android App", "Zero-network field diagnostics + CAM", "Universal APK (4 ABIs, API 26-36)", "app-release.apk (310,383,440 bytes)"],
        ],
        [1.35, 1.65, 1.55, 1.20],
        table_entries,
        font_size=9.0,
        center_cols=set(),
    )

    add_section_h2(doc, "1.4", "HARDWARE SPECIFICATION", "BM_SEC_1_4", toc_entries)
    add_body_p(
        doc,
        text=(
            "Model training, mixed-precision optimization, isolated CUDA timing benchmarks, and ONNX graph export "
            "were executed on a local workstation equipped with a dedicated Tensor Core laptop GPU, while mobile "
            "application testing was verified on physical Android hardware."
        ),
    )
    add_bullet_p(
        doc,
        "Workstation GPU & Compute: ",
        "NVIDIA GeForce RTX 4050 Laptop GPU (6.00 GB GDDR6 VRAM, Ada Lovelace compute capability sm_89), multi-core "
        "host CPU, >= 16 GB system RAM, and NVMe SSD storage holding the 10.47 GB raw archives and 352 px cache."
    )
    add_bullet_p(
        doc,
        "Mobile Verification Device: ",
        "Physical smartphone model 23076RN4BI (arm64-v8a architecture, Android 15 / API 35, 5.5 GB RAM) connected "
        "via USB ADB for live Photo Picker, Camera capture, ONNX inference latency, and UI testing; Universal APK "
        "supports arm64-v8a, armeabi-v7a, x86, and x86_64."
    )

    add_section_h2(doc, "1.5", "SOFTWARE SPECIFICATION", "BM_SEC_1_5", toc_entries)
    p_sw = add_data_table(
        doc,
        "1.2",
        "Verified Software Stack for Training, Profiling, Web Studio, and Android App",
        ["Layer / Subsystem", "Primary Software & Version", "Role in MHsoy2"],
        [
            ["Deep Learning Core", "Python 3.13.16, PyTorch 2.14.1+cu130, torchvision 0.29.1, timm 1.0.30", "Backbone construction, AMP FP16 training, CAM hooks"],
            ["GPU Acceleration", "CUDA 13.0, cuDNN 92400", "Deterministic GPU execution and RTX 4050 event profiling"],
            ["Data & Statistics", "NumPy 2.5.3, Pandas 2.3.3, Scikit-Learn 1.9.1, Pillow 12.3.0, thop", "SHA-256/dHash audit, StratifiedGroupKFold, McNemar & CI"],
            ["ONNX Conversion", "onnx 1.23.2, onnxscript, onnxruntime (CPU verification)", "Graph export of (logits, cams) and PyTorch parity check"],
            ["Web Portal & API", "Python ThreadingHTTPServer, HTML5, CSS3, ES6 JavaScript", "Live GPU/CPU inference backend, confusion matrix & charts"],
            ["Android Client", "Kotlin 2.3.20, Jetpack Compose BOM 2026.03.01, AGP 9.0.1, JDK 17", "Material 3 diagnostic UI, CameraX/FileProvider, Photo Picker"],
            ["Mobile Inference", "Microsoft ONNX Runtime Android 1.32.0, ExifInterface 1.4.2", "Offline 320x320 NCHW execution & Jet CAM bitmap rendering"],
        ],
        [1.40, 2.35, 2.00],
        table_entries,
        font_size=9.5,
        center_cols=set(),
    )
    p_ch1_end = add_body_p(
        doc,
        text=(
            "Together, this synchronized desktop and mobile software environment ensures exact experimental reproducibility "
            "and zero-dependency offline execution across standard Android smartphones."
        ),
        space_after=4,
    )
    add_bookmark(p_ch1_end, "BM_CH1_END")

    # =========================================================================
    # CHAPTER 2: LITERATURE SURVEY
    # =========================================================================
    add_chapter(doc, 2, "LITERATURE SURVEY", "BM_CH2", "BM_CH2_END", toc_entries)

    add_section_h2(doc, "2.1", "EXISTING SYSTEM", "BM_SEC_2_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "A comprehensive literature survey examines prior image-based plant pathology classifiers, soybean "
            "disease datasets, mobile vision backbones, and dataset-splitting pitfalls. Early computer vision "
            "systems depended on hand-engineered color histograms and local texture descriptors before PlantVillage "
            "(Hughes and Salathe, 2015; Mohanty et al., 2016) demonstrated the superior representational capacity "
            "of deep convolutional neural networks across 54,306 laboratory leaf images. Subsequent evaluations "
            "(Barbedo, 2018; Singh et al., 2020) established that models trained exclusively on plain background "
            "plates degrade sharply under real field clutter, variable solar illumination, and partial occlusion."
        ),
    )
    add_body_p(
        doc,
        text=(
            "Specifically for Indian soybean cultivation, Shinde and Attar (2025) introduced MH-SoyaHealthVision in "
            "Data in Brief, comprising six close-up ground foliar classes and four uncrewed aerial vehicle (UAV) "
            "canopy categories collected in Maharashtra. Subsequent follow-up studies focused predominantly on either "
            "subset pruning or aerial canopy classification: Mohanty et al. (2026) evaluated a MaxViT + ConvNeXt "
            "supervised contrastive ensemble on a reduced four-class foliar subset (87.08%), omitting the visually "
            "confusable Septoria brown spot and frog-eye leaf spot classes; meanwhile, Shinde and Attar (2026) "
            "reported 99.30% on the four-class UAV task with SPGT-ConvTransformer and Nath et al. (2026) reported "
            "99.15% with ResNet-50 on augmented UAV imagery. Critically, prior works neither reported cryptographic "
            "duplicate removal nor group-aware partitioning to keep sequential drone bursts separated between train "
            "and test folds. Table 2.1 synthesizes sixteen pivotal studies informing the MHsoy2 architecture."
        ),
    )

    lit_rows = [
        ["1", "An Indian UAV and leaf image dataset for integrated crop health assessment of soybean crop", "Sayali Shinde, Vahida Attar", "Data in Brief, Vol. 60, 2025", "Introduced MH-SoyaHealthVision V1 across 6 ground leaf classes and 4 UAV canopy classes captured under Maharashtra field conditions.", "Raw archive exhibits minor class count differences (169 vs 222 frog-eye) and lacks built-in duplicate/burst grouping metadata."],
        ["2", "A multi-scale supervised contrastive framework for cross-domain soybean disease classification", "S. S. Mohanty, V. Maheshwari, P. K. Aithal, R. D. Jathanna", "Scientific Reports, Vol. 16, 2026", "Proposed a MaxViT + ConvNeXt multi-scale supervised contrastive ensemble achieving 87.08% accuracy on foliar imagery.", "Drops Septoria brown spot and frog-eye leaf spot (evaluates 4 of 6 classes); uses stratified 70:15:15 image-level split."],
        ["3", "A data-centric SPGT-ConvTransformer framework for UAV-based soybean disease classification", "Sayali Shinde, Vahida Z. Attar", "IEEE Access, Vol. 14, 2026", "Combined spatial pyramid pooling with ConvTransformer for 4-class UAV canopy classification, reporting 99.30% accuracy.", "Evaluates UAV modality using image-level stratified 70:15:15 splits without reported dHash burst clustering or 6-class foliar comparison."],
        ["4", "Smart farming using deep learning: detection of soybean leaf disease from UAV-captured images", "S. Nath, S. K. Biswas, S. Majumdar et al.", "IEEE ESIC, pp. 109-114, 2026", "Applied ResNet-50 fine-tuning on UAV soybean canopy photos, reporting 99.15% classification accuracy.", "Reported on augmented training data; split recipe and duplicate handling details omitted in published record."],
        ["5", "Using deep learning for image-based plant disease detection", "S. P. Mohanty, D. P. Hughes, M. Salathe", "Frontiers in Plant Science, Vol. 7, 2016", "Demonstrated GoogleNet/AlexNet deep transfer learning over 54,306 PlantVillage leaf photos, reaching 99.35% held-out accuracy.", "Accuracy drops substantially (~31%) when tested on real-world field images collected outside uniform laboratory conditions."],
        ["6", "Deep learning models for plant disease detection and diagnosis", "Konstantinos P. Ferentinos", "Comput. Electron. Agric., Vol. 145, 2018", "Benchmarked VGG and AlexNet architectures on 87,848 images across 58 plant-disease pairs, reaching 99.53% test success.", "Controlled dataset bias yields optimistic field expectations; VGG parameter count hinders mobile embedded execution."],
        ["7", "A comparative study of fine-tuning deep learning models for plant disease identification", "E. C. Too, L. Yujian, S. Njuki, L. Yingchun", "Comput. Electron. Agric., Vol. 161, 2019", "Compared DenseNet-121, ResNet, and VGG fine-tuning strategies, showing DenseNets improve gradient reuse with fewer parameters.", "Evaluated via standard random splits on clean laboratory plates without mobile runtime memory profiling."],
        ["8", "Impact of dataset size and variety on deep learning and transfer learning for plant disease", "Jayme Garcia Arnal Barbedo", "Comput. Electron. Agric., Vol. 153, 2018", "Quantified sensitivity of plant disease CNNs to field background variability, illumination shifts, and scarce minority classes.", "Showed small training supports require careful sampling, augmentation, and cross-validation rather than single-run accuracy."],
        ["9", "Plant disease identification from individual lesions and spots using deep learning", "Jayme Garcia Arnal Barbedo", "Biosystems Engineering, Vol. 180, 2019", "Demonstrated that focusing models on individual necrotic lesions resolves symptom ambiguity and improves multi-disease recall.", "Requires fine-grained spatial representation or lesion-level localization, difficult for coarse low-resolution classifiers."],
        ["10", "PlantDoc: a dataset for visual plant disease detection", "D. Singh, N. Jain, P. Jain et al.", "ACM IKDD CoDS-COMAD, 2020", "Curated wild field-collected photographs with natural clutter, demonstrating sharp performance degradation relative to lab splits.", "Limited soybean lesion coverage and heterogeneous camera sensors motivate dedicated regional field benchmarks."],
        ["11", "Plant leaf disease classification using EfficientNet deep learning model", "U. Atila, M. Ucar, K. Akyol, E. Ucar", "Ecological Informatics, Vol. 61, 2021", "Applied compound-scaled EfficientNet variants to achieve high plant pathology accuracy while reducing parameter budgets.", "Depthwise compound architectures were tested primarily on server GPUs without on-device mobile APK integration."],
        ["12", "Attention embedded residual CNN for disease detection in tomato leaves", "R. Karthik, M. Hariharan et al.", "Applied Soft Computing, Vol. 86, 2020", "Integrated attention mechanisms atop residual CNN blocks to suppress cluttered backgrounds and highlight necrotic lesions.", "Binary/single-crop focus lacks comparative transformer benchmarking and paired statistical testing."],
        ["13", "Swin Transformer: hierarchical vision transformer using shifted windows", "Ze Liu, Yutong Lin, Yue Cao et al.", "IEEE/CVF ICCV, pp. 10012-10022, 2021", "Introduced shifted-window local self-attention achieving linear computational complexity in image resolution and strong ImageNet transfer.", "Window boundary shifts increase activation memory and latency at batch-1 on resource-constrained edge GPUs."],
        ["14", "A ConvNet for the 2020s (ConvNeXt)", "Zhuang Liu, Hanzi Mao et al.", "IEEE/CVF CVPR, pp. 11976-11986, 2022", "Modernized ResNet with 7x7 depthwise convolutions, LayerNorm, GELU, and inverted bottlenecks to match/exceed hierarchical transformers.", "Larger weight footprint (27.82 M params in Tiny variant) increases mobile APK storage and peak inference VRAM."],
        ["15", "Separable self-attention for mobile vision transformers (MobileViT-v2)", "Sachin Mehta, Mohammad Rastegari", "TMLR, arXiv:2206.02680, 2023", "Replaced O(k^2) quadratic attention with O(k) element-wise linear separable self-attention for lightweight mobile deployment.", "Global token reduction kernels can become memory-bandwidth bound at batch size 1 on desktop GPUs compared to dense convs."],
        ["16", "Grad-CAM: visual explanations from deep networks & cross-validation leakage", "R. R. Selvaraju et al. (2017); D. R. Roberts et al. (2017)", "IEEE ICCV 2017; Ecography 2017", "Provided spatial class-discriminative localization heatmaps and established grouped cross-validation rules to prevent cluster leakage.", "Seldom integrated end-to-end with cryptographic deduplication and offline ONNX mobile health advisories."],
    ]
    add_data_table(
        doc,
        "2.1",
        "Literature Survey of Soybean Disease Classification, Vision Backbones, and Audit Protocols",
        ["Sl No", "Paper Title", "Author(s)", "Venue / Year", "Findings", "Challenges / Gaps"],
        lit_rows,
        [0.42, 1.15, 0.85, 0.80, 1.35, 1.18],
        table_entries,
        font_size=8.3,
        center_cols={0},
    )

    add_section_h2(doc, "2.2", "PROPOSED SYSTEM", "BM_SEC_2_2", toc_entries)
    add_body_p(
        doc,
        text=(
            "To overcome the methodological and deployment limitations observed in existing works, the proposed "
            "MHsoy2 system unifies data integrity auditing, leakage-free evaluation, statistical hypothesis testing, "
            "and cross-platform edge delivery inside one coherent architecture:"
        ),
    )
    add_bullet_p(
        doc,
        "Zero-Pruning Six-Class Ground Evaluation: ",
        "Retains all six foliar classes of MH-SoyaHealthVision V1 (Healthy, Mosaic Virus, Asian Soybean Rust, "
        "Septoria Brown Spot, Frog-Eye Leaf Spot, and Pest Attack) while also training matched four-class leaf "
        "and four-class UAV canopy baselines under identical code to isolate the exact macro F1 pruning penalty."
    )
    add_bullet_p(
        doc,
        "Cryptographic and Perceptual Deduplication: ",
        "Computes SHA-256 checksums to eliminate all exact duplicate files (13 leaf + 7 UAV) and applies "
        "64-bit dHash perceptual hashing (Hamming distance <= 4) with Disjoint Set Union clustering to ensure "
        "no UAV flight burst frames leak across StratifiedGroupKFold 60/20/20 partitions."
    )
    add_bullet_p(
        doc,
        "Rigorous Statistical & Hardware Benchmarking: ",
        "Reports 2,000-sample percentile bootstrap confidence intervals, exact two-sided McNemar p-values with "
        "Bonferroni correction, three-seed mean/SD runs (seeds 42, 43, 44), and CUDA-event batch-1 timing "
        "alongside thop GFLOPs on an RTX 4050 GPU at 320x320 resolution."
    )
    add_bullet_p(
        doc,
        "Dual-Channel Field Deployment (Web Studio + Offline Universal APK): ",
        "Exports all three practical models (`leaf6_convnext_tiny.onnx`, `leaf6_mobilevitv2_100.onnx`, and "
        "`uav4_mobilevitv2_100.onnx`) with native (logits, cams) outputs so agronomists can run instant live "
        "recognition in Chrome/Edge via CUDA PyTorch or offline in rural fields on Android 8.0–15 devices."
    )

    add_section_h2(doc, "2.3", "FEASIBILITY STUDY", "BM_SEC_2_3", toc_entries)
    add_body_p(
        doc,
        text=(
            "A preliminary feasibility study evaluates the practicality, resource envelope, and user adoption "
            "readiness of the proposed diagnostic pipeline prior to full-scale implementation."
        ),
    )

    add_section_h3(doc, "2.3.1", "ECONOMIC FEASIBILITY")
    add_body_p(
        doc,
        text=(
            "The system relies entirely on open-source frameworks (PyTorch, timm, ONNX Runtime, Kotlin, Jetpack "
            "Compose) and open-access CC BY 4.0 research imagery (MH-SoyaHealthVision V1). Because all three AI "
            "models execute locally inside the Android APK or a single workstation GPU without paid cloud APIs, "
            "ongoing inference costs per diagnosis are zero—making the solution economically viable for agricultural "
            "extension officers and smallholder farmers."
        ),
    )

    add_section_h3(doc, "2.3.2", "TECHNICAL FEASIBILITY")
    add_body_p(
        doc,
        text=(
            "Each 15-epoch mixed-precision training run completes in 7.5 to 10.3 minutes on a 6 GB RTX 4050 GPU "
            "with peak training VRAM <= 2.69 GB and single-frame batch-1 inference VRAM <= 146.8 MB (down to 60.7 MB "
            "for MobileViT-v2). On mobile hardware (`23076RN4BI`, arm64-v8a), ONNX Runtime 1.32.0 executes 320x320 "
            "MobileViT-v2 inference in ~298–307 ms and ConvNeXt-Tiny in ~695 ms while keeping only one active "
            "OrtSession resident in heap memory, fitting comfortably inside standard Android memory limits."
        ),
    )

    add_section_h3(doc, "2.3.3", "BEHAVIORAL FEASIBILITY")
    add_body_p(
        doc,
        text=(
            "Both the Web Studio and Android mobile interface adopt zero-setup workflows tailored for non-technical "
            "field users: users simply switch between ConvNeXt-T, MobileViT-v2, and UAV Drone tabs, tap Take Photo "
            "or Upload Photo, and tap Recognize to inspect plain-language disease names, severity tags, highlighted "
            "CAM spots, and step-by-step fungicide dosage and preventative IPM recommendations."
        ),
    )

    add_section_h3(doc, "2.3.4", "ADVANTAGES OF FEASIBILITY ANALYSIS")
    add_bullet_p(doc, "Risk Reduction: ", "Identified burst leakage, minority class scarcity, and EXIF/URI bitmap decoding edge cases early.")
    add_bullet_p(doc, "Zero Recurring Cloud Dependency: ", "Bundling self-contained ONNX assets inside the Universal APK removes rural connectivity barriers.")
    add_bullet_p(doc, "Reproducibility: ", "Fixed seeds, deterministic CUDA flags, and frozen CSV splits ensure exact auditability.")
    add_bookmark(doc.paragraphs[-1], "BM_CH2_END")

    # =========================================================================
    # CHAPTER 3: SYSTEM ANALYSIS AND DESIGN
    # =========================================================================
    add_chapter(doc, 3, "SYSTEM ANALYSIS AND DESIGN", "BM_CH3", "BM_CH3_END", toc_entries)

    add_section_h2(doc, "3.1", "REQUIREMENT SPECIFICATION", "BM_SEC_3_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "Systematic hardware, software, functional, and non-functional requirements govern both offline model "
            "benchmarking and real-time mobile/web diagnostic delivery. Table 3.1 summarizes the key functional and "
            "engineering constraints enforced across the pipeline."
        ),
    )
    add_data_table(
        doc,
        "3.1",
        "System Functional and Non-Functional Requirement Specification",
        ["Req. ID", "Category", "Specification & Acceptance Criterion"],
        [
            ["FR-01", "Data Integrity", "Verify readability of all extracted JPG/PNG images and purge byte-exact SHA-256 duplicates."],
            ["FR-02", "Leakage Prevention", "Cluster sequential near-duplicates via 64-bit dHash (Hamming <= 4) so zero clusters straddle folds."],
            ["FR-03", "Multi-Model Switching", "Support on-the-fly selection between ConvNeXt-Tiny (Leaf-6), MobileViT-v2 (Leaf-6), and UAV Drone (UAV-4)."],
            ["FR-04", "Explainability & Guidance", "Compute simultaneous 10x10 ReLU CAM overlays aligned with 320x320 center crops plus severity/IPM tips."],
            ["NFR-01", "Offline Availability", "Execute full Android diagnosis with zero network permissions or external API dependencies."],
            ["NFR-02", "Numerical Fidelity", "Ensure ONNX exported logits and CAM tensors match PyTorch reference within < 1e-3 max abs error."],
            ["NFR-03", "Universal Compatibility", "Package arm64-v8a, armeabi-v7a, x86, and x86_64 native runtimes for Android API 26 through API 36."],
        ],
        [0.75, 1.50, 3.50],
        table_entries,
        font_size=9.2,
        center_cols={0},
    )

    add_section_h3(doc, "3.1.1", "WORKING PROCESS")

    add_section_h3(doc, "3.1.1.1", "DATA COLLECTION AND INVENTORY RECONCILIATION")
    add_body_p(
        doc,
        text=(
            "We acquired Mendeley Data Version 1 of MH-SoyaHealthVision (DOI: 10.17632/hkbgh5s3b7.1), distributed across "
            "10 compressed archives totaling 10,471,350,376 bytes. Extracting all archives yielded 2,782 ground leaf "
            "photographs across six pathological states (Healthy, Mosaic Virus, Asian Soybean Rust, Septoria Brown Spot, "
            "Frog-Eye Leaf Spot, and Insect Pest Attack) and 2,842 aerial UAV frames across four canopy classes (Healthy, "
            "Mosaic Virus, Pest Attack, and Rust), giving 5,624 raw files. Our Stage 1 filesystem audit (`data/meta/audit.csv`) "
            "reconciled actual file counts against the dataset descriptor paper: frog-eye leaf spot contains 169 local images "
            "rather than the 222 reported (accounting for a 53-image foliar discrepancy), while UAV frames show a 3-image gap."
        ),
    )

    add_figure(doc, "3.1", "Center-cropped 320x320 representative samples from all six foliar classes.", RA / "report_fig13_class_examples.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.2", "Class-wise image counts in MH-SoyaHealthVision after SHA-256 exact deduplication.", RA / "report_fig01_dataset_composition.png", fig_entries, width_in=5.65)

    add_data_table(
        doc,
        "3.2",
        "Curated Six-Class Foliar Class Counts Across Deterministic 60/20/20 Splits (n = 2,769)",
        ["Foliar Class Label", "Raw / Curated Total", "Train (60%)", "Validation (20%)", "Test (20%)"],
        [
            ["Healthy", "204", "123", "40", "41"],
            ["Mosaic virus", "706", "424", "141", "141"],
            ["Rust (Asian soybean rust)", "845", "507", "169", "169"],
            ["Septoria brown spot", "268", "161", "54", "53"],
            ["Frog eye leaf spot", "169", "101", "34", "34"],
            ["Pest attack (Defoliation)", "577", "345", "116", "116"],
            ["Total Foliar Corpus", "2,769", "1,661", "554", "554"],
        ],
        [2.05, 1.15, 0.85, 0.85, 0.85],
        table_entries,
        font_size=9.5,
    )

    add_data_table(
        doc,
        "3.3",
        "Curated Four-Class UAV Canopy Counts Across Group-Stratified 60/20/20 Splits (n = 2,835)",
        ["UAV Canopy Class Label", "Curated Total", "Train (60%)", "Validation (20%)", "Test (20%)"],
        [
            ["Healthy", "277", "166", "56", "55"],
            ["Mosaic virus", "772", "464", "154", "154"],
            ["Pest attack", "786", "471", "157", "158"],
            ["Rust", "1,000", "600", "200", "200"],
            ["Total UAV Corpus", "2,835", "1,701", "567", "567"],
        ],
        [2.05, 1.15, 0.85, 0.85, 0.85],
        table_entries,
        font_size=9.5,
    )

    add_figure(doc, "3.3", "Train, validation, and test sample allocation across the six foliar classes.", RA / "report_fig02_split_composition.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.4", "Modality share (5,604 clean images) and stacked 60/20/20 split distribution across all 10 subsets.", RA / "fig_modality_split_overview.png", fig_entries, width_in=5.65)

    add_section_h3(doc, "3.1.1.2", "DEDUPLICATION, DHASH CLUSTERING, AND CACHE GENERATION")
    add_body_p(
        doc,
        text=(
            "Before splitting, `src/prepare_data.py` hashes every verified file with SHA-256, removing 20 exact byte-level "
            "clones (13 leaf and 7 UAV) to yield 2,769 clean leaf photos and 2,835 clean UAV frames (5,604 usable files). "
            "Next, a 64-bit difference hash (dHash) computes horizontal intensity gradients on 9x8 Lanczos-resized grayscale "
            "thumbnails; pairs within Hamming distance <= 4 are linked via path-compressed Disjoint Set Union (DSU). "
            "Whereas ground foliar photographs exhibited 0 near-duplicate clusters, UAV imagery contained 71 multi-frame "
            "flight clusters spanning 192 frames. Assigning group IDs to `StratifiedGroupKFold(n_splits=5, shuffle=True, "
            "random_state=42)` guarantees zero cluster leakage across fold 0 (held-out test), fold 1 (validation), and "
            "folds 2–4 (training). Every image is pre-decoded once into a 352 px short-side JPEG cache (`quality=92`)."
        ),
    )

    add_section_h3(doc, "3.1.1.3", "MODEL TRAINING AND LOSS FORMULATION")
    add_body_p(
        doc,
        text=(
            "Each model (`convnext_tiny`, `swin_t`, `mobilevitv2_100`) is initialized from ImageNet-1k checkpoints with its "
            "final linear classifier replaced by a task-specific linear head. Training applies stochastic crops at 320x320 "
            "(scale 0.55–1.0, aspect ratio 0.8–1.25), horizontal/vertical flips, 25-degree rotations, and color jitter, "
            "while validation and test passes resize the short edge to 364 px (`int(320 * 1.14)`) and center-crop to 320x320. "
            "Class imbalance is mitigated via `WeightedRandomSampler` and label-smoothed cross-entropy (epsilon = 0.1):"
        ),
    )
    add_equation_p(doc, "L_LSCE(y, p_hat) = - Sum_{c=1..C} [ (1 - epsilon) * delta_{c,y} + (epsilon / C) ] * log(p_hat_c)", "3.1")
    add_body_p(
        doc,
        text=(
            "where C is the class count, delta_{c,y} is 1 when c equals target class y and 0 otherwise, and p_hat_c is the "
            "predicted softmax probability. Training runs 15 epochs under AdamW (weight decay 0.05, gradient clip norm 1.0): "
            "2 frozen-backbone warm-up epochs at head rate 3e-3, followed by 13 unfrozen epochs decayed by cosine annealing:"
        ),
    )
    add_equation_p(doc, "eta_{g,t} = eta_min + 0.5 * (eta_{g,0} - eta_min) * [ 1 + cos(pi * t / T) ]", "3.2")
    add_body_p(
        doc,
        text=(
            "with backbone initial rate 3e-4, head rate 3e-3, floor eta_min = 0, and T = 13 unfrozen epochs. Models are "
            "selected by validation macro F1, giving equal importance across minority necrotic classes:"
        ),
    )
    add_equation_p(doc, "F1_macro = (1 / C) * Sum_{c=1..C} (2 * P_c * R_c) / (P_c + R_c)", "3.3")

    add_data_table(
        doc,
        "3.4",
        "Standardized Optimization Hyperparameters Applied Across All Candidate Models",
        ["Hyperparameter", "Configured Value", "Operational Purpose"],
        [
            ["Input Resolution", "320 x 320 px (cache 352 px / eval 364 px)", "Captures fine necrotic rust & frog-eye lesions"],
            ["Mini-Batch Size", "16 samples", "Fits all backbones comfortably within 6 GB VRAM"],
            ["Epoch Budget", "15 epochs (2 warm-up + 13 unfrozen)", "Stabilizes linear head prior to full backbone tuning"],
            ["Optimizer & Weight Decay", "AdamW (lambda = 0.05), grad clip = 1.0", "Decoupled L2 regularization with smooth updates"],
            ["Differential Learning Rates", "3e-4 (backbone) / 3e-3 (head)", "Prevents catastrophic forgetting of ImageNet filters"],
            ["Scheduler & Loss", "Cosine Annealing (eta_min=0), LSCE (eps=0.1)", "Smooth convergence and calibrated confidence bounds"],
            ["Rebalancing & AMP", "WeightedRandomSampler + CUDA FP16 autocast", "Balances minority supports and accelerates throughput"],
        ],
        [1.55, 2.05, 2.15],
        table_entries,
        font_size=9.2,
        center_cols=set(),
    )

    add_section_h3(doc, "3.1.1.4", "VALIDATION, STATISTICAL SIGNIFICANCE, AND EDGE PROFILING")
    add_body_p(
        doc,
        text=(
            "Uncertainty on the held-out foliar test set (n = 554) is quantified via 2,000-sample percentile bootstrapping. "
            "Pairwise significance between two models A and B evaluated on identical test images is computed using the exact "
            "two-sided McNemar binomial test over discordant prediction counts b (only A correct) and c (only B correct):"
        ),
    )
    add_equation_p(doc, "p_McN = min( 1, 2 * Sum_{k=0..min(b,c)} C(b+c, k) * (0.5)^{b+c} )", "3.4")
    add_body_p(
        doc,
        text=(
            "evaluated against a Bonferroni-adjusted threshold alpha = 0.05 / 3 = 0.0167. Hardware efficiency is profiled cleanly "
            "on the RTX 4050 GPU at batch 1 and 320x320 under strict `torch.inference_mode()` across 150 CUDA-synchronized "
            "timed iterations after 30 warm-up passes, while FLOPs are counted on isolated model copies via `thop.profile`."
        ),
    )

    add_section_h3(doc, "3.1.1.5", "WEB STUDIO BACKEND AND OFFLINE ANDROID ONNX PIPELINE")
    add_body_p(
        doc,
        text=(
            "Trained PyTorch checkpoints are served live through `website/server.py` (Python `ThreadingHTTPServer` supporting "
            "concurrent browser uploads on CUDA or CPU) and exported via `android_app/export_models.py` into three single-file "
            "ONNX graphs embedding simultaneous ReLU Class Activation Maps (`logits: (1, C)`, `cams: (1, C, 10, 10)`). Verification "
            "against PyTorch reference outputs confirms zero top-1 prediction drift and maximum numerical differences below 2.5e-4 "
            "(Table 3.5). Inside the Android client, only one ONNX `OrtSession` is held active at a time behind a coroutine `Mutex` "
            "to keep memory overhead low, while `loadDisplayBitmapFromUri` decodes Photos/Camera captures via Android 9+ "
            "`ImageDecoder` (`ALLOCATOR_SOFTWARE`) with an Exif-aware `BitmapFactory` fallback into software `ARGB_8888` bitmaps."
        ),
    )

    add_data_table(
        doc,
        "3.5",
        "Bundled Self-Contained ONNX Model Export Verification and PyTorch Numerical Parity",
        ["ONNX Asset Filename", "Task Scope", "Size on Disk", "Max Logit Diff", "Max CAM Diff", "Top-1 Match"],
        [
            ["leaf6_convnext_tiny.onnx", "6-Class Leaf", "106.23 MB", "7.75e-07", "1.34e-05", "Exact Match"],
            ["leaf6_mobilevitv2_100.onnx", "6-Class Leaf", "16.84 MB", "2.02e-05", "2.33e-04", "Exact Match"],
            ["uav4_mobilevitv2_100.onnx", "4-Class UAV", "16.84 MB", "2.08e-05", "2.16e-04", "Exact Match"],
        ],
        [1.55, 0.85, 0.82, 0.85, 0.85, 0.83],
        table_entries,
        font_size=8.8,
    )

    add_section_h3(doc, "3.1.1.6", "AGRONOMIC TREATMENT AND DISEASE MITIGATION KNOWLEDGE BASE")
    add_body_p(
        doc,
        text=(
            "Both the Web Studio and Android `DiseaseCatalog` map every predicted pathology index directly to verified "
            "agronomic symptoms, immediate chemical or rogueing interventions, active fungicide formulations, and preventive "
            "Integrated Pest Management (IPM) protocols summarized in Table 3.6."
        ),
    )
    add_data_table(
        doc,
        "3.6",
        "Agronomic Severity Mapping, Chemical Interventions, and Preventive Field Tips",
        ["Class", "Pathogen / Agent", "Severity", "Immediate Treatment & Recommended Actives"],
        [
            ["Asian Soybean Rust", "Phakopsora pachyrhizi", "Critical", "Urgent QoI/DMI premixes (Azoxystrobin + Difenoconazole, Tebuconazole) + Mancozeb."],
            ["Frog-Eye Leaf Spot", "Cercospora sojina", "Mod. to High", "Apply QoI/DMI fungicides during R1-R3 (Azoxystrobin, Pyraclostrobin, Difenoconazole)."],
            ["Septoria Brown Spot", "Septoria glycines", "Moderate", "Foliar copper oxychloride or strobilurin spray if lower lesions advance to upper canopy."],
            ["Soybean Mosaic Virus", "Potyviridae (SMV)", "High (Systemic)", "No chemical cure; immediately rogue infected plants and control aphid vectors."],
            ["Insect Pest Damage", "Spodoptera / Semilooper", "Mod. to Critical", "Apply Chlorantraniliprole 18.5% SC or Emamectin Benzoate 5% SG at ETL threshold."],
            ["Healthy Foliage", "None (Normal)", "None", "No intervention needed; continue regular vegetative scouting and balanced N-P-K fertility."],
        ],
        [1.20, 1.25, 0.90, 2.40],
        table_entries,
        font_size=8.8,
        center_cols=set(),
    )

    add_section_h2(doc, "3.2", "DATA FLOW DIAGRAMS AND SYSTEM ARCHITECTURE", "BM_SEC_3_2", toc_entries)
    add_body_p(
        doc,
        text=(
            "Figures 3.5 through 3.9 present the Level 0 Context DFD, Level 1 detailed decomposition DFD, the five-stage "
            "experimental benchmark pipeline, comparative backbone internal structures, and the on-device Android ONNX "
            "diagnostic architecture."
        ),
    )
    add_figure(doc, "3.5", "Level 0 Context Data Flow Diagram of the MHsoy2 Training, Web, and Mobile System.", RA / "fig_dfd_level0.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.6", "Level 1 Data Flow Diagram illustrating Audit, Splitting, Training, Profiling, and ONNX Export.", RA / "fig_dfd_level1.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.7", "Five-stage experimental workflow from Mendeley V1 ingestion to held-out RTX 4050 evaluation.", RA / "report_fig_flow.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.8", "Structural comparison of ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 backbones.", RA / "report_fig_arch.png", fig_entries, width_in=5.65)
    add_figure(doc, "3.9", "Offline Android application and ONNX Runtime 1.32.0 diagnostic inference pipeline.", RA / "fig_android_pipeline.png", fig_entries, width_in=5.65)

    add_section_h2(doc, "3.3", "ALGORITHMS", "BM_SEC_3_3", toc_entries)

    add_section_h3(doc, "3.3.1", "CONVNEXT-TINY MODERNIZED CONVOLUTIONAL NETWORK")
    add_body_p(
        doc,
        text=(
            "ConvNeXt-Tiny (27.82 M parameters, 9.12 GFLOPs at 320x320) modernizes standard ResNet blocks with a 4x4 "
            "stride-4 patchify stem, 7x7 depthwise spatial convolutions, Layer Normalization, GELU activations, and "
            "inverted bottlenecks across 4 hierarchical stages of depth (3, 3, 9, 3). Its high local translation "
            "equivariance makes it particularly sensitive to crisp necrotic pustules and frog-eye lesion margins."
        ),
    )

    add_section_h3(doc, "3.3.2", "SWIN-TINY HIERARCHICAL SHIFTED-WINDOW TRANSFORMER")
    add_body_p(
        doc,
        text=(
            "Swin-Tiny (27.52 M parameters, 9.93 GFLOPs at 320x320) partitions inputs into 4x4 patches and computes "
            "multi-head self-attention inside non-overlapping 7x7 windows alternating with shifted window configurations "
            "(W-MSA / SW-MSA) across 4 stages (2, 2, 6, 2 blocks). While enabling linear complexity in image pixels, "
            "shifted window partitioning introduces tensor reshaping overhead during batch-1 edge inference."
        ),
    )

    add_section_h3(doc, "3.3.3", "MOBILEVIT-V2 WITH SEPARABLE SELF-ATTENTION")
    add_body_p(
        doc,
        text=(
            "MobileViT-v2 (4.39 M parameters, 2.92 GFLOPs at 320x320) interleaves Inverted Residual (MV2) mobile convolutions "
            "with Transformer blocks utilizing O(k) linear separable self-attention relative to a single latent context token. "
            "This reduces weight size by 6.3x and peak GPU VRAM by 2.3x (60.7 MB vs. 140.7 MB for ConvNeXt-Tiny), delivering "
            "fast CPU/NNAPI execution inside compact 16.84 MB mobile ONNX files."
        ),
    )

    add_section_h3(doc, "3.3.4", "SIMULTANEOUS RELU CLASS ACTIVATION MAPPING (CAM)")
    add_body_p(
        doc,
        text=(
            "Both our ONNX exporter and PyTorch server compute class-discriminative lesion attention maps in a single "
            "forward pass by projecting the final 10x10 normalized spatial feature map F through the linear classifier "
            "weight matrix W via einsum(\"kc,bchw->bkhw\", W, F), followed by ReLU thresholding and bilinear alignment "
            "back onto the exact 320x320 center-crop footprint of the displayed photograph using a Jet colormap."
        ),
    )

    add_section_h2(doc, "3.4", "TESTING PROCESS", "BM_SEC_3_4", toc_entries)
    add_body_p(
        doc,
        text=(
            "Verification encompasses four independent testing levels: (1) Unit tests in Kotlin (`DiseaseCatalogTest` "
            "validating metadata completeness for all 6 leaf / 4 UAV classes and softmax normalization stability) "
            "executed via Gradle; (2) Cross-framework numerical parity asserting < 1e-3 max error between PyTorch `.pt` "
            "checkpoints and ONNX Runtime outputs; (3) Clean release Android Lint & Universal APK packaging (`arm64-v8a`, "
            "`armeabi-v7a`, `x86`, `x86_64`); and (4) Physical smartphone end-to-end validation on device `23076RN4BI` "
            "(Android 15) exercising gallery Photo Picker URIs, live Camera `FileProvider` captures, model switching across "
            "ConvNeXt-T / MobileViT-v2 / UAV Drone, CAM heatmap toggles, and disease mitigation rendering."
        ),
    )
    add_bookmark(doc.paragraphs[-1], "BM_CH3_END")

    # =========================================================================
    # CHAPTER 4: RESULTS
    # =========================================================================
    add_chapter(doc, 4, "RESULTS", "BM_CH4", "BM_CH4_END", toc_entries)

    add_section_h2(doc, "4.1", "SIX-CLASS FOLIAR BENCHMARK AND STATISTICAL ANALYSIS", "BM_SEC_4_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "All benchmark experiments were evaluated once on the locked held-out test partitions (n = 554 for six-class "
            "leaf, n = 467 for matched four-class leaf, and n = 567 for UAV canopy). On the six-class foliar task "
            "(Table 4.1, Fig. 4.1), ConvNeXt-Tiny achieved 77.62% test accuracy and 75.85% macro F1 (95% bootstrap CI "
            "71.74–79.61%), followed by MobileViT-v2 at 75.81% accuracy and 74.15% macro F1 (CI 70.24–78.09%) despite a "
            "6.3x smaller parameter count, while Swin-Tiny recorded 71.84% accuracy and 71.13% macro F1."
        ),
    )

    add_data_table(
        doc,
        "4.1",
        "Six-Class Foliar Held-Out Test Performance (n = 554) with 95% Bootstrap CIs",
        ["Model Backbone", "Test Acc (%)", "Macro F1 (%)", "95% Bootstrap CI", "Val Macro F1 (%)", "Train Time (min)"],
        [
            ["ConvNeXt-Tiny", "77.62", "75.85", "71.74 - 79.61", "75.88", "8.4"],
            ["MobileViT-v2", "75.81", "74.15", "70.24 - 78.09", "75.19", "7.5"],
            ["Swin-Tiny", "71.84", "71.13", "67.14 - 74.86", "74.49", "10.3"],
        ],
        [1.30, 0.85, 0.90, 1.15, 0.95, 0.60],
        table_entries,
        font_size=9.2,
    )
    add_figure(doc, "4.1", "Six-class foliar test accuracy and macro F1 (n = 554) with 95% bootstrap CIs.", RA / "report_fig03_six_class_performance.png", fig_entries, width_in=5.30)

    add_body_p(
        doc,
        text=(
            "Per-class F1 scores and confusion matrices (Table 4.2, Figs. 4.2–4.4) illuminate where diagnostic ambiguity lies. "
            "Healthy foliage is separated cleanly at 100.0% F1 by ConvNeXt-Tiny and MobileViT-v2 (98.8% by Swin-Tiny), and "
            "systemic Mosaic Virus achieves 84.4–88.3% F1. Errors concentrate tightly within the three necrotic lesion classes: "
            "ConvNeXt-Tiny misclassified 12 of 53 Septoria brown spot images as Asian soybean rust and 5 of 34 frog-eye images "
            "as Septoria, while Swin-Tiny misclassified 17 of 169 rust leaves as frog-eye spot."
        ),
    )
    add_data_table(
        doc,
        "4.2",
        "Per-Class Test F1 Scores (%) Across Candidate Architectures on Six Foliar Classes",
        ["Class", "Test n", "ConvNeXt-Tiny (%)", "Swin-Tiny (%)", "MobileViT-v2 (%)"],
        [
            ["Healthy", "41", "100.0", "98.8", "100.0"],
            ["Mosaic virus", "141", "88.3", "84.4", "85.5"],
            ["Rust", "169", "76.6", "70.7", "76.6"],
            ["Septoria brown spot", "53", "56.4", "52.2", "51.4"],
            ["Frog eye leaf spot", "34", "59.7", "52.9", "60.0"],
            ["Pest attack", "116", "74.1", "67.8", "71.4"],
        ],
        [1.55, 0.70, 1.15, 1.15, 1.20],
        table_entries,
        font_size=9.3,
    )

    add_figure(doc, "4.2", "Raw six-class foliar confusion matrices for ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2.", RA / "report_fig04_confusion_six_class.png", fig_entries, width_in=5.65)
    add_figure(doc, "4.3", "Row-normalized confusion matrices (per-class recall %) on the six-class foliar test fold.", RA / "report_fig05_confusion_six_class_normalised.png", fig_entries, width_in=5.65)
    add_figure(doc, "4.4", "Per-class F1 scores (%) comparing all three architectures across the six foliar conditions.", RA / "report_fig06_per_class_f1.png", fig_entries, width_in=5.65)

    add_body_p(
        doc,
        text=(
            "Exact two-sided McNemar testing over discordant per-image predictions (Table 4.3, Fig. 4.5) demonstrates that only "
            "ConvNeXt-Tiny versus Swin-Tiny reaches statistical significance after Bonferroni correction (p = 0.0010 < 0.0167, "
            "with 61 images solved solely by ConvNeXt versus 29 solely by Swin). ConvNeXt-Tiny versus MobileViT-v2 shows no "
            "significant separation (p = 0.2954). Furthermore, multi-seed replication across seeds 42, 43, and 44 (Table 4.4, "
            "Fig. 4.6) confirms that run-to-run initialization variance (SD 1.69–2.07 points) spans the narrow gap between "
            "architectures, with MobileViT-v2 overtaking ConvNeXt-Tiny at seed 44 (74.47% vs 74.18%)."
        ),
    )

    add_data_table(
        doc,
        "4.3",
        "Pairwise Exact Two-Sided McNemar Tests on Identical Foliar Test Predictions (n = 554)",
        ["Architecture Comparison (A vs B)", "Only A Correct", "Only B Correct", "Exact p-value", "Bonferroni (alpha=0.0167)"],
        [
            ["ConvNeXt-T vs Swin-T", "61", "29", "0.0010", "Significant"],
            ["ConvNeXt-T vs MobileViT-v2", "42", "32", "0.2954", "Not Significant"],
            ["MobileViT-v2 vs Swin-T", "58", "36", "0.0298", "Not Significant (nominal <0.05)"],
        ],
        [1.85, 0.85, 0.85, 0.90, 1.30],
        table_entries,
        font_size=9.0,
    )
    add_figure(doc, "4.5", "Discordant prediction counts and exact two-sided McNemar p-values on 554 foliar test photos.", RA / "report_fig11_mcnemar.png", fig_entries, width_in=5.30)

    add_data_table(
        doc,
        "4.4",
        "Three-Seed Macro F1 Variance Across Seeds 42, 43, and 44 (Six-Class Foliar Test)",
        ["Model", "Seeds", "Mean Macro F1 (%)", "Std Dev (SD)", "Min - Max Range (%)"],
        [
            ["ConvNeXt-Tiny", "3", "74.17", "1.69", "72.47 - 75.85"],
            ["MobileViT-v2", "3", "73.12", "2.07", "70.73 - 74.47"],
            ["Swin-Tiny", "3", "72.21", "1.71", "71.13 - 74.18"],
        ],
        [1.45, 0.75, 1.25, 1.00, 1.30],
        table_entries,
        font_size=9.2,
    )
    add_figure(doc, "4.6", "Validation macro F1 training trajectories across 15 epochs for 6-class and 4-class foliar models.", RA / "report_fig10_training_curves.png", fig_entries, width_in=5.65)

    add_section_h2(doc, "4.2", "FOUR-CLASS PRUNING PENALTY AND UAV BENCHMARK RESULTS", "BM_SEC_4_2", toc_entries)
    add_body_p(
        doc,
        text=(
            "Retraining all three architectures on the identical pipeline restricted to the four majority foliar classes "
            "(Healthy, Mosaic Virus, Rust, Pest Attack; n_test = 467) exposes the substantial pruning penalty masked by prior "
            "studies (Table 4.5, Figs. 4.7–4.8). Macro F1 jumps by +13.01 points for ConvNeXt-Tiny (to 88.86%), +15.50 points "
            "for Swin-Tiny (86.63%), and +12.34 points for MobileViT-v2 (86.49%), an average 13.61-point inflation. Averaging "
            "test probabilities across our three 15-epoch four-class backbones reaches 87.37% accuracy (59 errors), virtually "
            "matching Mohanty et al.'s (2026) 87.08% MaxViT+ConvNeXt ensemble (exact binomial p = 0.46)."
        ),
    )

    add_data_table(
        doc,
        "4.5",
        "Matched Four-Class Foliar Results and Macro F1 Drop vs. Complete Six-Class Evaluation",
        ["Model / Ensemble", "4-Class Acc (%)", "4-Class Macro F1 (%)", "6-Class Macro F1 (%)", "Pruning Penalty (pts)"],
        [
            ["ConvNeXt-Tiny", "86.94", "88.86", "75.85", "+13.01"],
            ["Swin-Tiny", "84.37", "86.63", "71.13", "+15.50"],
            ["MobileViT-v2", "84.15", "86.49", "74.15", "+12.34"],
            ["3-Model Avg Ensemble", "87.37", "89.20", "---", "---"],
        ],
        [1.45, 1.00, 1.15, 1.05, 1.10],
        table_entries,
        font_size=9.0,
    )
    add_figure(doc, "4.7", "Matched macro F1 gap between 4-class pruned and 6-class complete foliar benchmarks.", RA / "report_fig07_six_vs_four.png", fig_entries, width_in=5.00)
    add_figure(doc, "4.8", "Four-class foliar accuracy compared against the published 87.08% Mohanty et al. (2026) baseline.", RA / "report_fig08_four_class_vs_published.png", fig_entries, width_in=5.20)

    add_body_p(
        doc,
        text=(
            "In sharp contrast to ground leaf imagery, the four-class UAV canopy benchmark (n_test = 567) separates cleanly "
            "even with strict group-aware clustering (Table 4.6). MobileViT-v2 leads at 99.47% accuracy and 99.57% macro F1 "
            "(only 3 misclassified frames across 567 test samples), ahead of Swin-Tiny (99.29%, 4 errors) and ConvNeXt-Tiny "
            "(98.77%, 7 errors)—exceeding published UAV baselines of 99.30% (Shinde & Attar, 2026) and 99.15% (Nath et al., 2026)."
        ),
    )
    add_data_table(
        doc,
        "4.6",
        "Four-Class UAV Canopy Held-Out Test Performance (n = 567) Without Burst Leakage",
        ["Model Backbone", "Test Accuracy (%)", "Macro F1 (%)", "Val Macro F1 (%)", "Test Errors / 567"],
        [
            ["MobileViT-v2 (Selected Edge)", "99.47", "99.57", "99.39", "3"],
            ["Swin-Tiny", "99.29", "99.43", "99.12", "4"],
            ["ConvNeXt-Tiny", "98.77", "99.00", "99.27", "7"],
        ],
        [1.75, 1.05, 1.00, 1.00, 0.95],
        table_entries,
        font_size=9.2,
    )

    add_section_h2(doc, "4.3", "HARDWARE PROFILING AND ERROR ANALYSIS", "BM_SEC_4_3", toc_entries)
    add_body_p(
        doc,
        text=(
            "Table 4.7 and Figs. 4.9–4.10 summarize batch-1 RTX 4050 profiling at native 320x320 resolution. Parameter count "
            "does not linearly determine GPU latency: ConvNeXt-Tiny achieves the fastest GPU execution (6.30 +/- 0.83 ms in FP16, "
            "> 150 FPS) because dense 7x7 and 1x1 convolutions saturate CUDA Tensor Cores efficiently. MobileViT-v2 requires "
            "11.05 +/- 0.36 ms in FP16 due to memory-bound separable attention reshaping kernels, yet cuts peak VRAM by 2.3x "
            "(60.7 MB vs. 140.7 MB) with just 4.39 M weights and 2.92 GFLOPs—making it ideal for compact mobile/UAV integration. "
            "Qualitative error inspection (Fig. 4.11) confirms top-confidence misclassifications occur primarily where severe "
            "pest skeletonization mimics systemic distortion or advanced rust coalesces similarly to Septoria necrotic patches."
        ),
    )

    add_data_table(
        doc,
        "4.7",
        "Clean RTX 4050 GPU Complexity, Batch-1 Latency (ms), and Peak VRAM at 320x320",
        ["Model", "Params (M)", "GFLOPs @320", "FP32 Mean (ms)", "FP16 Mean (ms)", "Peak VRAM (MB)"],
        [
            ["ConvNeXt-Tiny", "27.82", "9.12", "6.92 +/- 1.47", "6.30 +/- 0.83", "140.7"],
            ["Swin-Tiny", "27.52", "9.93", "14.53 +/- 1.09", "18.25 +/- 4.59", "146.8"],
            ["MobileViT-v2", "4.39", "2.92", "11.16 +/- 1.52", "11.05 +/- 0.36", "60.7"],
        ],
        [1.15, 0.80, 0.85, 1.05, 1.05, 0.85],
        table_entries,
        font_size=8.8,
    )
    add_figure(doc, "4.9", "Pareto trade-off between accuracy, parameters, latency, and peak VRAM on RTX 4050.", RA / "report_fig09_edge_cost.png", fig_entries, width_in=5.65)
    add_figure(doc, "4.10", "Native 320x320 profiling across (a) parameters, (b) GFLOPs, and (c) FP32/FP16 latency.", RA / "report_fig14_resource_320.png", fig_entries, width_in=5.65)
    add_figure(doc, "4.11", "Nine highest-confidence ConvNeXt-Tiny misclassifications on the six-class foliar test fold.", RA / "report_fig12_error_gallery.png", fig_entries, width_in=5.65)

    add_section_h2(doc, "4.4", "WEB DIAGNOSTIC PORTAL TEST CASES", "BM_SEC_4_4", toc_entries)
    add_body_p(
        doc,
        text=(
            "The live Python HTTP server (`website/server.py`, port 8000) was tested interactively with Chrome under CUDA "
            "acceleration. Figures 4.12 through 4.14 show verified browser test cases demonstrating Source Photo vs. Lesion "
            "Attention Map switching, top-1 Frog-Eye Leaf Spot recognition (77.0% confidence), softmax probability distribution "
            "bars, and disease severity flags."
        ),
    )
    add_figure(doc, "4.12", "Web Studio Test Case 1: Side-by-side Source Photo and Lesion Attention Map views.", RA / "report_fig_app_ui.png", fig_entries, width_in=5.65)
    add_figure(doc, "4.13", "Web Studio Test Case 2: Live CUDA Frog-Eye Leaf Spot diagnosis with Softmax distribution.", WEB / "screenshot_frogeye_recognized.png", fig_entries, width_in=5.35)
    add_figure(doc, "4.14", "Web Studio Test Case 3: Lesion Attention Map highlighting symptomatic Cercospora spots.", WEB / "screenshot_heatmap_studio.png", fig_entries, width_in=5.35)

    add_section_h2(doc, "4.5", "OFFLINE ANDROID APPLICATION TEST CASES", "BM_SEC_4_5", toc_entries)
    add_body_p(
        doc,
        text=(
            "The built Universal APK (`D:\\MHsoy2\\android_app\\app\\build\\outputs\\apk\\release\\app-release.apk`, 310,383,440 bytes) "
            "was installed onto a physical Android 15 smartphone (`23076RN4BI`, `b9ea85021350`) via USB ADB and tested across "
            "Photo Picker gallery uploads, Camera capture via FileProvider, bundled quick-test samples, model switching across all "
            "three offline ONNX graphs, Attention Map toggles, and Disease Mitigation cards. All test cases passed with zero crashes "
            "after resolving an initial `inJustDecodeBounds` null-stream bug in URI bitmap loading."
        ),
    )
    add_data_table(
        doc,
        "4.8",
        "Verified End-to-End Physical Device Test Cases on Android 15 (23076RN4BI)",
        ["Case ID", "Input & Active Model", "Observed Diagnosis / Top Confidence", "UI & Status Outcome"],
        [
            ["AND-01", "Cold App Launch + Info Sheet", "Offline AI Ready (<2s), 3 models listed", "Pass (ConvNeXt-T preloaded)"],
            ["AND-02", "Gallery Photo + ConvNeXt-Tiny", "Frog-Eye Leaf Spot (Cercospora sojina)", "Pass (Gallery URI + CAM verified)"],
            ["AND-03", "Gallery Photo + MobileViT-v2", "Frog-Eye Leaf Spot + CAM hotspot overlap", "Pass (Instant session switch + rerun)"],
            ["AND-04", "Mitigation Scroll View", "QoI/DMI dosage + 4 IPM field tips + symptoms", "Pass (Scrollable Material 3 cards)"],
            ["AND-05", "Bundled Leaf Sample + ConvNeXt-T", "Insect Pest Defoliation + Source/CAM toggle", "Pass (Full softmax bars rendered)"],
            ["AND-06", "Bundled Frog-Eye + MobileViT-v2", "Frog-Eye Leaf Spot (96.7% · 307 ms ONNX)", "Pass (Offline inference <310 ms)"],
            ["AND-07", "Bundled UAV Rust + UAV MobileViT-v2", "Asian Soybean Rust (92.3% · 298 ms ONNX)", "Pass (Canopy CAM + drone guidance)"],
            ["AND-08", "Camera Capture + UAV MobileViT-v2", "FileProvider Camera Capture decoded (ARGB_8888)", "Pass (Zero stream error)"],
        ],
        [0.75, 1.75, 1.80, 1.45],
        table_entries,
        font_size=8.6,
        center_cols={0},
    )

    add_paired_phone_figures(
        doc,
        "4.15",
        "Android Test Case 1: Initial Offline Ready State (left) and Bundled Offline Models Sheet (right).",
        RA / "app_case0_home.png", "(a) Offline AI Ready Launch Screen",
        RA / "app_case10_info_sheet.png", "(b) Bundled 3-Model Details Bottom Sheet",
        fig_entries,
    )
    add_paired_phone_figures(
        doc,
        "4.16",
        "Android Test Case 2: Uploaded Gallery Photo Diagnosed with ConvNeXt-Tiny Source & Attention Map.",
        RA / "app_case1_gallery_frogeye.png", "(a) Gallery Photo -> Frog-Eye Leaf Spot",
        RA / "app_case2_gallery_cam.png", "(b) ConvNeXt-Tiny CAM Hotspot on Lesion",
        fig_entries,
    )
    add_paired_phone_figures(
        doc,
        "4.17",
        "Android Test Case 3: MobileViT-v2 Re-Inference CAM (left) and Disease Mitigation Cards (right).",
        RA / "app_case3_mvit_cam.png", "(a) MobileViT-v2 CAM on Gallery Photo",
        RA / "app_case4_mitigation.png", "(b) Immediate Dosage, IPM & Symptom Tips",
        fig_entries,
    )
    add_paired_phone_figures(
        doc,
        "4.18",
        "Android Test Case 4: Foliar Sample Source Inspection (left) and ConvNeXt-T CAM Overlay (right).",
        RA / "app_case5_sample_source.png", "(a) Foliar Defoliation Source View",
        RA / "app_case6_sample_cam.png", "(b) ConvNeXt-Tiny Lesion Attention Overlay",
        fig_entries,
    )
    add_paired_phone_figures(
        doc,
        "4.19",
        "Android Test Case 5: MobileViT-v2 Frog-Eye Softmax (96.7%, 307 ms) and UAV Canopy Rust CAM (92.3%, 298 ms).",
        RA / "app_case7_mvit_frogeye.png", "(a) MobileViT-v2 · 96.7% (307 ms ONNX)",
        RA / "app_case8_uav_cam.png", "(b) UAV Drone · Asian Soybean Rust CAM",
        fig_entries,
    )
    add_figure(
        doc,
        "4.20",
        "Android Test Case 6: UAV Canopy Asian Soybean Rust Softmax (92.3%, 298 ms) and Aerial Spray Guidance.",
        RA / "app_case9_uav_results.png",
        fig_entries,
        width_in=2.45,
    )
    p_ch4_end = add_body_p(
        doc,
        text=(
            "Every Web Studio and Android test scenario executed deterministically without runtime crashes, confirming "
            "alignment between offline ONNX inference, Class Activation Maps, and website agronomic guidance."
        ),
        space_after=4,
    )
    add_bookmark(p_ch4_end, "BM_CH4_END")

    # =========================================================================
    # CHAPTER 5: CONCLUSION AND FUTURE SCOPE
    # =========================================================================
    add_chapter(doc, 5, "CONCLUSION AND FUTURE SCOPE", "BM_CH5", "BM_CH5_END", toc_entries)

    add_section_h2(doc, "5.1", "CONCLUSION", "BM_SEC_5_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "This project presented a rigorous, leakage-controlled evaluation of ConvNeXt-Tiny, Swin-Tiny, and "
            "MobileViT-v2 on the Mendeley MH-SoyaHealthVision V1 dataset across complete six-class foliar, matched "
            "four-class foliar, and four-class UAV canopy benchmarks, followed by full-stack Web and offline Android "
            "application deployment. Auditing raw archives resolved minor class-count discrepancies, removed 20 exact "
            "byte-level clones via SHA-256, and prevented 71 sequential UAV burst clusters (192 frames) from leaking "
            "across deterministic 60/20/20 splits."
        ),
    )
    add_body_p(
        doc,
        text=(
            "Experimental outcomes highlight three core scientific insights. First, while ConvNeXt-Tiny led seed-42 "
            "six-class foliar evaluation (77.62% accuracy, 75.85% macro F1), overlapping bootstrap CIs and three-seed "
            "replication (mean macro F1 72.21–74.17%, SD 1.69–2.07) prove that single-seed rankings are narrow under a "
            "15-epoch budget. Second, restoring Septoria brown spot and frog-eye leaf spot imposes a mean 13.61-point "
            "macro F1 drop relative to pruned four-class studies, proving that four-class accuracy overstates real-world "
            "field readiness. Third, on four-class UAV canopy frames MobileViT-v2 achieved 99.47% accuracy (3 errors in "
            "567 frames) while using 60.7 MB peak VRAM and 2.92 GFLOPs. Finally, packaging all three self-contained ONNX "
            "models inside a Universal Android APK (`MHsoy2 Diagnose`) verified zero-network on-device classification "
            "(298–695 ms), CAM lesion localization, and fungicide dosage guidance on Android 15 hardware."
        ),
    )

    add_section_h2(doc, "5.2", "FUTURE SCOPE", "BM_SEC_5_2", toc_entries)
    add_bullet_p(
        doc,
        "Full Five-Fold Cross-Validation & Multi-Region Sampling: ",
        "Expand training from fixed single split evaluation to complete 5-fold cross-validation across all three "
        "backbones and curate multi-state Indian soybean photography (Madhya Pradesh, Rajasthan, Karnataka) to test "
        "geographic domain shift."
    )
    add_bullet_p(
        doc,
        "Pixel-Level Lesion Segmentation & Severity Grading: ",
        "Augment whole-leaf classification with dense lesion segmentation masks to quantify infected leaf area "
        "percentage (1–5 Horsfall-Barratt severity index) and distinguish co-occurring rust and Septoria lesions."
    )
    add_bullet_p(
        doc,
        "INT8 Quantization & Hardware NNAPI/NPU Delegates: ",
        "Profile INT8 post-training quantization and Android Neural Networks API (NNAPI) / Qualcomm QNN execution "
        "delegates to lower ConvNeXt-Tiny APK storage and sub-100 ms phone/drone edge latency."
    )
    add_bullet_p(
        doc,
        "Multilingual Farmer Voice Advisory & GPS Field Mapping: ",
        "Translate DiseaseCatalog agronomic mitigation protocols into Marathi, Hindi, and Odia text/audio guidance "
        "and log anonymized GPS-tagged disease hotspots for regional outbreak alerts."
    )
    add_bookmark(doc.paragraphs[-1], "BM_CH5_END")

    # =========================================================================
    # CHAPTER 6: REFERENCES
    # =========================================================================
    add_chapter(doc, 6, "REFERENCES", "BM_CH6", "BM_CH6_END", toc_entries)
    refs = [
        "[1] S. Shinde and V. Attar, “An Indian UAV and leaf image dataset for integrated crop health assessment of soybean crop,” Data in Brief, vol. 60, p. 111517, 2025, doi: 10.1016/j.dib.2025.111517.",
        "[2] S. S. Mohanty, V. Maheshwari, P. K. Aithal, and R. D. Jathanna, “A multi-scale supervised contrastive framework for cross-domain soybean disease classification using leaf and UAV imagery,” Scientific Reports, vol. 16, p. 24027, 2026, doi: 10.1038/s41598-026-56162-9.",
        "[3] S. Shinde and V. Z. Attar, “A data-centric SPGT-ConvTransformer framework for UAV-based soybean disease classification,” IEEE Access, vol. 14, pp. 87881–87898, 2026, doi: 10.1109/ACCESS.2026.3701278.",
        "[4] S. Nath, S. K. Biswas, S. Majumdar, K. Kumar, and T. Acharjee, “Smart farming using deep learning: detection of soybean leaf disease from UAV-captured images,” in Proc. 2026 International Conference on Emerging Systems and Intelligent Computing (ESIC), 2026, pp. 109–114, doi: 10.1109/ESIC68176.2026.11495636.",
        "[5] S. P. Mohanty, D. P. Hughes, and M. Salathé, “Using deep learning for image-based plant disease detection,” Frontiers in Plant Science, vol. 7, p. 1419, 2016, doi: 10.3389/fpls.2016.01419.",
        "[6] D. P. Hughes and M. Salathé, “An open access repository of images on plant health to enable the development of mobile disease diagnostics,” arXiv preprint arXiv:1511.08060, 2015.",
        "[7] K. P. Ferentinos, “Deep learning models for plant disease detection and diagnosis,” Computers and Electronics in Agriculture, vol. 145, pp. 311–318, 2018, doi: 10.1016/j.compag.2018.01.009.",
        "[8] E. C. Too, L. Yujian, S. Njuki, and L. Yingchun, “A comparative study of fine-tuning deep learning models for plant disease identification,” Computers and Electronics in Agriculture, vol. 161, pp. 272–279, 2019, doi: 10.1016/j.compag.2018.05.012.",
        "[9] J. G. A. Barbedo, “Impact of dataset size and variety on the effectiveness of deep learning and transfer learning for plant disease classification,” Computers and Electronics in Agriculture, vol. 153, pp. 46–53, 2018.",
        "[10] J. G. A. Barbedo, “Plant disease identification from individual lesions and spots using deep learning,” Biosystems Engineering, vol. 180, pp. 96–107, 2019.",
        "[11] D. Singh, N. Jain, P. Jain, P. Kayal, S. Kumawat, and N. Batra, “PlantDoc: a dataset for visual plant disease detection,” in Proc. 7th ACM IKDD CoDS and 25th COMAD, 2020, pp. 249–253.",
        "[12] Ü. Atila, M. Uçar, K. Akyol, and E. Uçar, “Plant leaf disease classification using EfficientNet deep learning model,” Ecological Informatics, vol. 61, p. 101182, 2021.",
        "[13] R. Karthik, M. Hariharan, S. Anand, P. Mathikshara, A. Johnson, and R. Menaka, “Attention embedded residual CNN for disease detection in tomato leaves,” Applied Soft Computing, vol. 86, p. 105933, 2020.",
        "[14] Z. Liu, Y. Lin, Y. Cao, H. Hu, Y. Wei, Z. Zhang, S. Lin, and B. Guo, “Swin transformer: hierarchical vision transformer using shifted windows,” in Proc. IEEE/CVF ICCV, 2021, pp. 10012–10022.",
        "[15] Z. Liu, H. Mao, C.-Y. Wu, C. Feichtenhofer, T. Darrell, and S. Xie, “A ConvNet for the 2020s,” in Proc. IEEE/CVF CVPR, 2022, pp. 11976–11986.",
        "[16] S. Mehta and M. Rastegari, “MobileViT: light-weight, general-purpose, and mobile-friendly vision transformer,” in Proc. ICLR, 2022, arXiv:2110.02178.",
        "[17] S. Mehta and M. Rastegari, “Separable self-attention for mobile vision transformers,” Transactions on Machine Learning Research, 2023, arXiv:2206.02680.",
        "[18] M. Raghu, T. Unterthiner, S. Kornblith, C. Zhang, and A. Dosovitskiy, “Do vision transformers see like convolutional neural networks?” in Proc. NeurIPS, 2021, arXiv:2108.08810.",
        "[19] J. Deng, W. Dong, R. Socher, L.-J. Li, K. Li, and L. Fei-Fei, “ImageNet: a large-scale hierarchical image database,” in Proc. IEEE CVPR, 2009, pp. 248–255.",
        "[20] R. R. Selvaraju, M. Cogswell, A. Das, R. Vedantam, D. Parikh, and D. Batra, “Grad-CAM: visual explanations from deep networks via gradient-based localization,” in Proc. IEEE ICCV, 2017, pp. 618–626.",
        "[21] S. Kaufman, S. Rosset, C. Perlich, and O. Stitelman, “Leakage in data mining: formulation, detection, and avoidance,” ACM Transactions on Knowledge Discovery from Data, vol. 6, no. 4, pp. 1–21, 2012.",
        "[22] D. R. Roberts et al., “Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure,” Ecography, vol. 40, no. 8, pp. 913–929, 2017.",
        "[23] Q. McNemar, “Note on the sampling error of the difference between correlated proportions or percentages,” Psychometrika, vol. 12, no. 2, pp. 153–157, 1947.",
        "[24] T. G. Dietterich, “Approximate statistical tests for comparing supervised classification learning algorithms,” Neural Computation, vol. 10, no. 7, pp. 1895–1923, 1998.",
        "[25] B. Efron and R. J. Tibshirani, An Introduction to the Bootstrap. New York: Chapman & Hall/CRC, 1993.",
        "[26] X. Bouthillier et al., “Accounting for variance in machine learning benchmarks,” in Proc. MLSys, 2021, arXiv:2103.03098.",
    ]
    for ref in refs:
        p = add_body_p(doc, text=ref, justify=True, space_after=6, size=11.5, line_spacing=1.35)
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.35)
    add_bookmark(doc.paragraphs[-1], "BM_CH6_END")

    # =========================================================================
    # CHAPTER 7: APPENDICES
    # =========================================================================
    add_chapter(doc, 7, "APPENDICES", "BM_CH7", "BM_CH7_END", toc_entries)

    add_section_h2(doc, "7.1", "CODING (OFFLINE ANDROID APPLICATION)", "BM_SEC_7_1", toc_entries)
    add_body_p(
        doc,
        text=(
            "This appendix provides key verified source files implementing the offline Universal Android application (`com.mhsoy2.diagnose`): "
            "Compose entrypoint (`MainActivity.kt`), manifest & FileProvider permissions, image decoding and ONNX inference + CAM engine "
            "(`SoybeanClassifier.kt`), state management (`DiagnoseViewModel.kt`), and agronomic guidance (`DiseaseCatalog.kt`)."
        ),
    )
    add_code_block(doc, "Android App Entrypoint (MainActivity.kt)", ROOT / "android_app/app/src/main/kotlin/com/mhsoy2/diagnose/MainActivity.kt", 1, 29)
    add_code_block(doc, "Application Manifest & FileProvider (AndroidManifest.xml)", ROOT / "android_app/app/src/main/AndroidManifest.xml", 1, 39)
    add_code_block(doc, "Offline URI Image Decoding & ONNX Inference (SoybeanClassifier.kt - Core Decoding)", ROOT / "android_app/app/src/main/kotlin/com/mhsoy2/diagnose/ml/SoybeanClassifier.kt", 1, 109)
    add_code_block(doc, "ONNX Tensor Preprocessing & CAM Overlay Engine (SoybeanClassifier.kt - Inference)", ROOT / "android_app/app/src/main/kotlin/com/mhsoy2/diagnose/ml/SoybeanClassifier.kt", 257, 360)
    add_code_block(doc, "Diagnostic StateFlow ViewModel (DiagnoseViewModel.kt)", ROOT / "android_app/app/src/main/kotlin/com/mhsoy2/diagnose/ui/diagnose/DiagnoseViewModel.kt", 1, 135)
    add_code_block(doc, "Bundled Model Definitions & Mitigation Catalog (DiseaseCatalog.kt)", ROOT / "android_app/app/src/main/kotlin/com/mhsoy2/diagnose/model/DiseaseCatalog.kt", 1, 120)

    add_section_h2(doc, "7.2", "CODING (BENCHMARK PIPELINE, ONNX EXPORT AND WEB SERVER)", "BM_SEC_7_2", toc_entries)
    add_body_p(
        doc,
        text=(
            "This section includes core verified Python modules for leakage-controlled dataset curation (`src/prepare_data.py`), "
            "backbone and linear head construction (`src/models.py`), self-contained ONNX export with PyTorch parity verification "
            "(`android_app/export_models.py`), and the CUDA/CPU live prediction HTTP backend (`website/server.py`)."
        ),
    )
    add_code_block(doc, "SHA-256 & 64-bit dHash Clustering Split Pipeline (src/prepare_data.py)", ROOT / "src/prepare_data.py", 1, 180)
    add_code_block(doc, "Backbone Definitions & Differential Parameter Groups (src/models.py)", ROOT / "src/models.py", 1, 77)
    add_code_block(doc, "ONNX + CAM Graph Export & Parity Verification (android_app/export_models.py)", ROOT / "android_app/export_models.py", 34, 167)
    add_code_block(doc, "HTTP Prediction Server & Disease Metadata (website/server.py)", ROOT / "website/server.py", 1, 95)
    p_end7 = add_body_p(doc, text="End of Project Report Appendices.", bold=True, justify=False, space_after=0)
    add_bookmark(p_end7, "BM_CH7_END")


def main():
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK

    toc_entries, p_toc_anchor, p_lof_anchor, p_lot_anchor = build_front_matter(doc, None, None, None)
    fig_entries = []
    table_entries = []
    build_body(doc, toc_entries, fig_entries, table_entries)
    populate_front_index_tables(doc, toc_entries, fig_entries, table_entries, p_toc_anchor, p_lof_anchor, p_lot_anchor)

    doc.save(OUT_DOCX)
    print(f"Generated {OUT_DOCX} ({len(toc_entries)} TOC entries, {len(fig_entries)} figures, {len(table_entries)} tables).")


if __name__ == "__main__":
    main()
