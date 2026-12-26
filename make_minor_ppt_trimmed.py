# -*- coding: utf-8 -*-
"""
Build the simplified, projector-friendly 15-slide Title Defense deck (minorPPt.pptx)
from the NIST college template (minorPPt.pre_trim.pptx).

Design goals for live projection:
  - Large, clear sans-serif typography (14–20 pt body, 12–14 pt tables)
  - Native PowerPoint vector diagrams with big bold labels (13–16 pt) for workflow & architecture
  - High-DPI large-font projector plots & large single-screen Web UI preview
  - Short, easy-to-speak takeaways — zero dense walls of text
  - Strict 15 slides: Slide 1 Intro + 3 slides x 4 students + Slide 14 Reference + Slide 15 Thank You
"""
from copy import deepcopy
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "minorPPt.pre_trim.pptx"
DST = ROOT / "minorPPt.pptx"
FIG = ROOT / "paper" / "figures"
PPT_FIG = ROOT / "ppt_figs"

NAVY = RGBColor(0x00, 0x2A, 0x7E)
TEAL = RGBColor(0x1B, 0x8A, 0x7A)
CRIMSON = RGBColor(0xB2, 0x3A, 0x48)
PURPLE = RGBColor(0x5B, 0x2C, 0x83)
AMBER = RGBColor(0xC2, 0x5E, 0x00)
BLACK = RGBColor(0x11, 0x11, 0x11)
GREY = RGBColor(0x40, 0x40, 0x40)
MIDGREY = RGBColor(0x66, 0x66, 0x66)
LIGHT = RGBColor(0xEA, 0xF0, 0xF8)
CARD_BG = RGBColor(0xF5, 0xF7, 0xFB)
CARD_BORDER = RGBColor(0xC4, 0xD3, 0xE8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Calibri"
_next_id = [9000]

STUDENTS = {
    1: "Student 1: Priti Priyadarshani (202327528)",
    2: "Student 2: Rahul Kumar Panda (202314564)",
    3: "Student 3: Subhasish Sahu (202314600)",
    4: "Student 4: Asish Choudhury (202320535)",
}


def _uid():
    _next_id[0] += 1
    return str(_next_id[0])


def add_footer(slide, footer_el):
    el = deepcopy(footer_el)
    for c in el.iter(qn("p:cNvPr")):
        c.set("id", _uid())
    slide.shapes._spTree.append(el)


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_presenter_tag(slide, student_num, slide_in_part):
    label = f"{STUDENTS[student_num]}  |  {slide_in_part}/3"
    tb = slide.shapes.add_textbox(Inches(6.65), Inches(0.09), Inches(5.05), Inches(0.32))
    tf = tb.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = label
    r.font.name = FONT
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = NAVY


def add_text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0, 0, 0, 0)):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    tf.clear()
    for i, spec in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        p.line_spacing = spec.get("line", 1.08)
        p.space_before = Pt(spec.get("space_before", 0))
        p.space_after = Pt(spec.get("space_after", 0))
        if "runs" in spec:
            for rspec in spec["runs"]:
                r = p.add_run()
                r.text = rspec["text"]
                r.font.name = FONT
                r.font.size = Pt(rspec.get("size", spec.get("size", 15)))
                r.font.bold = rspec.get("bold", False)
                r.font.italic = rspec.get("italic", False)
                r.font.color.rgb = rspec.get("color", spec.get("color", BLACK))
        else:
            r = p.add_run()
            r.text = spec["text"]
            r.font.name = FONT
            r.font.size = Pt(spec.get("size", 15))
            r.font.bold = spec.get("bold", False)
            r.font.italic = spec.get("italic", False)
            r.font.color.rgb = spec.get("color", BLACK)
    return tb


def add_card(slide, x, y, w, h, title=None, paras=None, fill=CARD_BG, border=CARD_BORDER,
             title_size=16, title_color=NAVY):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.adjustments[0] = 0.04
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.color.rgb = border
    box.line.width = Pt(1.2)
    all_paras = []
    if title:
        all_paras.append({"text": title, "size": title_size, "bold": True, "color": title_color, "space_after": 5})
    if paras:
        all_paras.extend(paras)
    if all_paras:
        add_text(slide, x + 0.16, y + 0.10, w - 0.32, h - 0.20, all_paras)
    return box


def add_header_box(slide, x, y, w, h, header, body_lines, hdr_color=NAVY,
                   body_size=13.5, hdr_size=14.5, fill=WHITE):
    """Colored-header diagram card with crisp large projector text."""
    # Main card body
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.color.rgb = hdr_color
    card.line.width = Pt(1.6)

    # Top header banner
    hdr_h = 0.50
    hdr = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(hdr_h))
    hdr.adjustments[0] = 0.06
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = hdr_color
    hdr.line.fill.background()
    add_text(
        slide, x + 0.08, y + 0.04, w - 0.16, hdr_h - 0.08,
        [{"text": header, "size": hdr_size, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide, x + 0.12, y + hdr_h + 0.10, w - 0.24, h - hdr_h - 0.18,
        [{"text": line, "size": body_size, "bold": i == 0 and len(body_lines) > 1,
          "color": BLACK, "space_after": 6, "align": PP_ALIGN.CENTER}
         for i, line in enumerate(body_lines)],
        anchor=MSO_ANCHOR.MIDDLE,
    )


def add_arrow(slide, x, y, w=0.26, h=0.28, color=NAVY):
    arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()
    return arr


def add_picture_fit(slide, path, x, y, max_w, max_h):
    with Image.open(path) as im:
        ar = im.size[0] / im.size[1]
    if max_w / max_h > ar:
        h = max_h
        w = h * ar
    else:
        w = max_w
        h = w / ar
    left = x + (max_w - w) / 2
    top = y + (max_h - h) / 2
    return slide.shapes.add_picture(
        str(path), Inches(left), Inches(top), Inches(w), Inches(h)
    )


def add_table(slide, data, x, y, w, h, col_widths=None, size=12.5,
              bold_rows=(), first_col_bold=True, row_height=None,
              header_size=None, left_cols=(0,)):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    tbl.first_row = True
    tbl.horz_banding = False
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)
    if row_height:
        for r in tbl.rows:
            r.height = Inches(row_height)
    for ri, row in enumerate(data):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.text = str(val)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            header = ri == 0
            bold_row = ri in bold_rows
            cell.fill.solid()
            if header:
                cell.fill.fore_color.rgb = NAVY
                color, bold = WHITE, True
            else:
                cell.fill.fore_color.rgb = WHITE if ri % 2 == 1 else LIGHT
                color = BLACK
                bold = bold_row or (first_col_bold and ci == 0)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if ci in left_cols else PP_ALIGN.CENTER
                p.line_spacing = 1.0
                for r in p.runs:
                    r.font.name = FONT
                    r.font.size = Pt(header_size if header and header_size else size)
                    r.font.bold = bold
                    r.font.color.rgb = color
    return tbl


def style_content_title(slide, title_size=28):
    t = slide.shapes.title
    t.left, t.top = Inches(0.78), Inches(0.49)
    t.width, t.height = Inches(10.95), Inches(0.66)
    for p in t.text_frame.paragraphs:
        for r in p.runs:
            r.font.name = FONT
            r.font.size = Pt(title_size)
            r.font.bold = True
            r.font.color.rgb = NAVY


def make_content_slide(prs, layout, footer_el, title, student_num, part_idx, items,
                       size=19.0, line=1.15, space_before=10,
                       left=0.84, top=1.34, width=12.15, height=4.55,
                       title_size=28):
    s = prs.slides.add_slide(layout)
    s.shapes.title.text = title
    style_content_title(s, title_size=title_size)
    body = s.placeholders[1]
    body.left, body.top = Inches(left), Inches(top)
    body.width, body.height = Inches(width), Inches(height)
    tf = body.text_frame
    tf.word_wrap = True
    tf.clear()
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.level = 0
        p.line_spacing = line
        p.space_before = Pt(space_before)
        p.space_after = Pt(0)
        if isinstance(item, tuple):
            label, rest = item
            r1 = p.add_run()
            r1.text = label
            r1.font.bold = True
            r2 = p.add_run()
            r2.text = rest
        else:
            r = p.add_run()
            r.text = item
        for r in p.runs:
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = BLACK
    add_footer(s, footer_el)
    add_presenter_tag(s, student_num, part_idx)
    return s


def make_blank_slide(prs, layout, footer_el, title, student_num, part_idx, title_size=28):
    s = prs.slides.add_slide(layout)
    s.shapes.title.text = title
    style_content_title(s, title_size=title_size)
    s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
    add_footer(s, footer_el)
    add_presenter_tag(s, student_num, part_idx)
    return s


def caption(slide, text, x, y, w, size=12):
    add_text(slide, x, y, w, 0.30,
             [{"text": text, "size": size, "italic": True, "color": MIDGREY, "align": PP_ALIGN.CENTER}])


def build():
    prs = Presentation(str(SRC))
    content_layout = next(l for l in prs.slide_layouts if l.name == "Title and Content")
    title_slide = prs.slides[0]
    ref_slide = prs.slides[len(prs.slides) - 2]
    thanks_slide = prs.slides[len(prs.slides) - 1]

    footer_el = None
    for sh in prs.slides[1].shapes:
        if sh.has_text_frame and "202327528" in sh.text_frame.text:
            footer_el = deepcopy(sh._element)
            break
    assert footer_el is not None, "Footer element not found"

    title_id = title_slide.slide_id
    ref_id = ref_slide.slide_id
    thanks_id = thanks_slide.slide_id

    set_notes(
        title_slide,
        "Intro Slide (Shared)\n"
        "Presenter Split (3 slides each = 12 content slides; 15 total):\n"
        "- Student 1 (Priti Priyadarshani, 202327528): Slides 2–4 (Problem, Literature Gap, Objectives & Pipeline)\n"
        "- Student 2 (Rahul Kumar Panda, 202314564): Slides 5–7 (Dataset, Cleaning/Splits, Models & Training)\n"
        "- Student 3 (Subhasish Sahu, 202314600): Slides 8–10 (6-Class Results, Errors, Stats & 3-Seed)\n"
        "- Student 4 (Asish Choudhury, 202320535): Slides 11–13 (4-Class & UAV, RTX 4050/Web App, Conclusion)"
    )

    sldIdLst = prs.slides._sldIdLst
    ids = list(sldIdLst)
    for idx in range(len(ids) - 3, 0, -1):
        el = ids[idx]
        rId = el.get(qn("r:id"))
        prs.part.drop_rel(rId)
        sldIdLst.remove(el)

    ref_slide.part.partname = PackURI("/ppt/slides/slide100.xml")
    thanks_slide.part.partname = PackURI("/ppt/slides/slide101.xml")

    # ======================================================================
    # STUDENT 1 — Priti Priyadarshani (202327528) — Slides 2, 3, 4
    # ======================================================================

    # --- Slide 2: PROBLEM STATEMENT ---
    s = make_content_slide(
        prs, content_layout, footer_el,
        "PROBLEM STATEMENT",
        student_num=1, part_idx=1,
        items=[
            ("High Crop Loss:", " Soybean covers ~3.8 M ha in Maharashtra, where foliar diseases and pests reduce yield every season."),
            ("Look-Alike Spots:", " Early rust, Septoria brown spot, and frog-eye spot look nearly identical in cluttered field photos."),
            ("Data Leakage:", " Random image-level splits allow duplicate or burst photos across train and test, inflating accuracy."),
            ("Dropped Hard Classes:", " Prior MH-SoyaHealthVision leaf work keeps only 4 classes—removing Septoria and frog-eye."),
            ("Mixed Domains:", " High published scores (99.3%) are from aerial UAV frames, not close-up 6-class leaf diagnosis."),
        ],
        size=19.5, line=1.16, space_before=11, height=4.45,
    )
    add_card(
        s, 0.84, 5.95, 12.12, 0.82,
        fill=LIGHT, border=NAVY,
        paras=[{
            "runs": [
                {"text": "Project Goal: ", "bold": True, "color": NAVY, "size": 16.5},
                {"text": "Build one leakage-checked benchmark across all 6 leaf classes, matched 4-class leaf, and 4-class UAV frames.", "size": 16.5},
            ]
        }],
    )
    set_notes(
        s,
        "Student 1 — Priti (Slide 1/3)\n"
        "- Explain why field leaf diagnosis is harder than clean lab datasets.\n"
        "- Emphasize the two big flaws in prior work: split leakage and dropping 2 hard necrotic spot classes."
    )

    # --- Slide 3: RELATED WORK & THE GAP ---
    s = make_blank_slide(prs, content_layout, footer_el, "RELATED WORK & RESEARCH GAP", student_num=1, part_idx=2)
    add_text(
        s, 0.84, 1.30, 12.12, 1.35,
        [
            {"runs": [
                {"text": "• Evolution: ", "bold": True, "color": NAVY, "size": 16},
                {"text": "Lab CNNs (PlantVillage) drop sharply on real field backgrounds (PlantDoc); modern networks pair ConvNeXt, Swin Transformer, and lightweight MobileViT-v2.", "size": 16},
            ], "space_after": 6},
            {"runs": [
                {"text": "• Unsolved Gap: ", "bold": True, "color": NAVY, "size": 16},
                {"text": "No prior MH-SoyaHealthVision study evaluates all 6 leaf classes or reports duplicate filtering before splitting.", "size": 16},
            ]},
        ],
    )
    add_table(
        s,
        [
            ["Study", "Task", "Model", "Score", "Protocol / Gap"],
            ["Shinde & Attar (2025)", "6 Leaf / 4 UAV", "Dataset Paper", "—", "Original Mendeley V1 release"],
            ["Mohanty et al. (2026)", "4 Leaf", "MaxViT + ConvNeXt", "87.08%", "Dropped 2 hard classes; random split"],
            ["Shinde & Attar (2026)", "4 UAV", "SPGT-ConvTransformer", "99.30%", "Image-level split; no dup. check"],
            ["Nath et al. (2026)", "4 UAV", "ResNet-50", "99.15%", "Augmented train; split not stated"],
            ["This Work", "6 & 4 Leaf / 4 UAV", "ConvNeXt-T, Swin-T, MobileViT-v2", "77.6% / 87.4% / 99.5%", "SHA-256 + dHash + Group 5-Fold"],
        ],
        x=0.84, y=2.82, w=12.12, h=3.65,
        col_widths=[2.35, 1.75, 2.75, 2.00, 3.27],
        size=13.0, header_size=13.5, row_height=0.58, bold_rows=(5,), left_cols=(0, 2, 4),
    )
    caption(s, "Comparison of prior MH-SoyaHealthVision studies against our standardized protocol.", 0.84, 6.56, 12.12, 12)
    set_notes(
        s,
        "Student 1 — Priti (Slide 2/3)\n"
        "- Walk through the table simply: Mohanty et al. got 87.08% on only 4 leaf classes; Shinde & Nath got ~99% on UAV.\n"
        "- Highlight the bottom row: we cover all 3 tasks with SHA-256 + dHash duplicate auditing."
    )

    # --- Slide 4: OBJECTIVES & PROJECT WORKFLOW (NATIVE BIG-TEXT DIAGRAM!) ---
    s = make_blank_slide(prs, content_layout, footer_el, "OBJECTIVES & PROJECT WORKFLOW", student_num=1, part_idx=3)
    objs = [
        ("1. Full 6-Class Test", "Benchmark 3 backbones on all 2,769 clean leaf photos."),
        ("2. 4-vs-6 & UAV", "Measure the score drop from adding 2 hard spot classes."),
        ("3. Statistical Rigour", "Verify results via 2,000 bootstraps, McNemar & 3 seeds."),
        ("4. Speed & Web App", "Profile RTX 4050 latency/VRAM and build a live Web UI."),
    ]
    for i, (t, desc) in enumerate(objs):
        add_card(
            s, 0.84 + i * 3.06, 1.32, 2.92, 1.36,
            title=t, title_size=14.5,
            paras=[{"text": desc, "size": 13.0, "line": 1.05}],
        )

    add_text(
        s, 0.84, 2.86, 12.12, 0.36,
        [{"text": "Five-Stage Experimental Pipeline", "size": 17, "bold": True, "color": NAVY}],
    )
    stages = [
        ("1. Raw Data", ["MH-SoyaHealthVision V1", "2,782 Leaf Images", "2,842 UAV Frames", "Inventory Audit"], NAVY),
        ("2. Clean & Audit", ["SHA-256 Deduplication", "20 Exact Clones Removed", "64-bit dHash Burst Check", "2,769 Leaf | 2,835 UAV"], TEAL),
        ("3. Group Split", ["Fixed 5-Fold Split", "60% Train (1,661)", "20% Val (554)", "20% Test (554)"], AMBER),
        ("4. Train Models", ["320×320 Resolution", "ConvNeXt, Swin, MobileViT", "15 Epochs + Cosine LR", "Weighted Sampler"], PURPLE),
        ("5. Eval & Deploy", ["6-Class, 4-Class & UAV", "McNemar + 3 Seeds", "RTX 4050 Latency/VRAM", "Live Web Diagnosis UI"], CRIMSON),
    ]
    box_w, gap = 2.18, 0.30
    y0, h0 = 3.28, 3.22
    for i, (hdr, lines, col) in enumerate(stages):
        x0 = 0.84 + i * (box_w + gap)
        add_header_box(s, x0, y0, box_w, h0, hdr, lines, hdr_color=col, body_size=13.0, hdr_size=14.5)
        if i < len(stages) - 1:
            add_arrow(s, x0 + box_w + 0.03, y0 + h0 / 2 - 0.14, w=0.24, h=0.28, color=GREY)

    set_notes(
        s,
        "Student 1 — Priti (Slide 3/3)\n"
        "- Present the 4 goals briefly at top, then walk left-to-right across the 5-stage pipeline.\n"
        "- Hand off to Student 2 (Rahul) for Dataset & Methodology."
    )

    # ======================================================================
    # STUDENT 2 — Rahul Kumar Panda (202314564) — Slides 5, 6, 7
    # ======================================================================

    # --- Slide 5: DATASET & LEAF CLASSES ---
    s = make_blank_slide(prs, content_layout, footer_el, "DATASET & SIX LEAF CLASSES", student_num=2, part_idx=1)
    add_text(
        s, 0.84, 1.32, 5.25, 1.85,
        [
            {"runs": [{"text": "• Source: ", "bold": True, "color": NAVY, "size": 15},
                      {"text": "MH-SoyaHealthVision V1 (Maharashtra, CC BY 4.0).", "size": 15}], "space_after": 5},
            {"runs": [{"text": "• Leaf vs UAV: ", "bold": True, "color": NAVY, "size": 15},
                      {"text": "2,769 leaf photos (6 classes) & 2,835 UAV frames (4 classes) kept separate.", "size": 15}], "space_after": 5},
            {"runs": [{"text": "• Audit Finding: ", "bold": True, "color": NAVY, "size": 15},
                      {"text": "Frog-eye has 169 local images vs 222 reported (-53).", "size": 15}]},
        ],
    )
    add_table(
        s,
        [
            ["Leaf Class", "Curated", "Train", "Val / Test"],
            ["Healthy", "204", "123", "40 / 41"],
            ["Mosaic virus", "706", "424", "141 / 141"],
            ["Rust", "845", "507", "169 / 169"],
            ["Septoria spot", "268", "161", "54 / 53"],
            ["Frog-eye spot", "169", "101", "34 / 34"],
            ["Pest attack", "577", "345", "116 / 116"],
            ["Total Leaf", "2,769", "1,661", "554 / 554"],
        ],
        x=0.84, y=3.26, w=5.25, h=3.45,
        col_widths=[1.95, 1.00, 0.95, 1.35], size=12.5, header_size=12.5, row_height=0.42, bold_rows=(7,),
    )
    add_picture_fit(s, PPT_FIG / "ppt_class_examples.png", 6.32, 1.32, 6.65, 5.05)
    caption(s, "Sample 320×320 images: Rust, Septoria & Frog-eye share very similar brown spots.", 6.32, 6.45, 6.65, 12)
    set_notes(
        s,
        "Student 2 — Rahul (Slide 1/3)\n"
        "- Summarize dataset sizes: 2,769 clean leaf images across 6 classes and 2,835 UAV frames across 4 classes.\n"
        "- Point to the bottom-row examples on the right showing why Rust, Septoria, and Frog-eye are easily confused."
    )

    # --- Slide 6: DATA CLEANING, SPLITS & PREPROCESSING ---
    s = make_blank_slide(prs, content_layout, footer_el, "DATA CLEANING, SPLITS & PREPROCESSING", student_num=2, part_idx=2)
    add_card(
        s, 0.84, 1.34, 5.75, 2.68,
        title="1. Zero-Leakage Data Split",
        title_size=16,
        paras=[
            {"runs": [{"text": "• SHA-256 Check: ", "bold": True, "size": 14.5},
                      {"text": "Removed 20 exact duplicates (13 leaf, 7 UAV).", "size": 14.5}], "space_after": 6},
            {"runs": [{"text": "• dHash Burst Audit: ", "bold": True, "size": 14.5},
                      {"text": "0 near-duplicates in leaf; 71 UAV burst groups kept in single folds.", "size": 14.5}], "space_after": 6},
            {"runs": [{"text": "• Fixed 60 / 20 / 20 Split: ", "bold": True, "size": 14.5},
                      {"text": "Test fold (554 leaf / 567 UAV) never touches training.", "size": 14.5}]},
        ],
    )
    add_card(
        s, 0.84, 4.18, 5.75, 2.58,
        title="2. Preprocessing & Augmentation (320×320)",
        title_size=16,
        paras=[
            {"runs": [{"text": "• Fast Cache: ", "bold": True, "size": 14.5},
                      {"text": "Images cached once at 352 px short side.", "size": 14.5}], "space_after": 6},
            {"runs": [{"text": "• Train Augment: ", "bold": True, "size": 14.5},
                      {"text": "Random crop (320×320), flips, ±25° rotation & color jitter.", "size": 14.5}], "space_after": 6},
            {"runs": [{"text": "• Clean Evaluation: ", "bold": True, "size": 14.5},
                      {"text": "Resize 364 px → 320×320 centre crop (single-view, no TTA).", "size": 14.5}]},
        ],
    )
    add_picture_fit(s, PPT_FIG / "ppt_split_composition.png", 6.80, 1.45, 6.18, 4.85)
    caption(s, "Group-stratified train (60%), val (20%), and test (20%) counts per leaf class.", 6.80, 6.40, 6.18, 12)
    set_notes(
        s,
        "Student 2 — Rahul (Slide 2/3)\n"
        "- Emphasize zero data leakage: SHA-256 removed exact copies and dHash kept UAV burst frames together.\n"
        "- Walk through the bar chart showing consistent 60/20/20 ratios across all 6 classes."
    )

    # --- Slide 7: MODELS & TRAINING PROTOCOL (NATIVE BIG-TEXT DIAGRAM!) ---
    s = make_blank_slide(prs, content_layout, footer_el, "MODELS & TRAINING PROTOCOL", student_num=2, part_idx=3)

    # Native Architecture Diagram across top half (y=1.30 .. 4.78)
    add_header_box(
        s, 0.84, 1.85, 2.35, 2.20,
        "Input Image",
        ["320 × 320 RGB", "Leaf (6 Classes)", "or", "UAV (4 Classes)"],
        hdr_color=GREY, body_size=14, hdr_size=15, fill=CARD_BG,
    )
    add_arrow(s, 3.26, 2.81, w=0.30, h=0.28, color=NAVY)

    backbones = [
        ("ConvNeXt-Tiny  (27.82 M Params  |  9.12 GFLOPs)", "Pure CNN with 7×7 depthwise convolutions — strong at small local leaf spots.", NAVY),
        ("Swin-Tiny  (27.52 M Params  |  9.93 GFLOPs)", "Shifted-window Vision Transformer — captures wider whole-leaf context.", CRIMSON),
        ("MobileViT-v2  (4.39 M Params  |  2.92 GFLOPs)", "Lightweight CNN + linear attention — compact design for edge & UAVs.", TEAL),
    ]
    for i, (title_b, desc_b, col) in enumerate(backbones):
        yb = 1.32 + i * 1.18
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.64), Inches(yb), Inches(6.25), Inches(1.04))
        box.adjustments[0] = 0.06
        box.fill.solid()
        box.fill.fore_color.rgb = WHITE
        box.line.color.rgb = col
        box.line.width = Pt(2.0)
        add_text(
            s, 3.80, yb + 0.08, 5.95, 0.88,
            [
                {"text": title_b, "size": 14.5, "bold": True, "color": col, "space_after": 3},
                {"text": desc_b, "size": 13.5, "color": BLACK},
            ],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    add_arrow(s, 9.97, 2.81, w=0.30, h=0.28, color=NAVY)
    add_header_box(
        s, 10.35, 1.85, 2.60, 2.20,
        "Output Head",
        ["Global Avg Pool", "+ Linear Layer", "Softmax Output", "LSCE Loss (ε=0.1)"],
        hdr_color=AMBER, body_size=14, hdr_size=15, fill=CARD_BG,
    )

    # Bottom 2 simple summary cards
    add_card(
        s, 0.84, 4.92, 6.00, 1.86,
        title="Training Recipe (Shared Across All Runs)",
        title_size=15,
        paras=[
            {"text": "• ImageNet-1k weights loaded cleanly (0 fallback errors).", "size": 14, "space_after": 4},
            {"text": "• 15 epochs, batch 16, AdamW + WeightedRandomSampler.", "size": 14, "space_after": 4},
            {"text": "• 2 warm-up epochs + 13 cosine epochs (FP16 on RTX 4050).", "size": 14},
        ],
    )
    add_card(
        s, 6.96, 4.92, 6.00, 1.86,
        title="How We Measure Reliability",
        title_size=15,
        paras=[
            {"text": "• Primary Metric: Macro-F1 (treats small & large classes equally).", "size": 14, "space_after": 4},
            {"text": "• Uncertainty: 2,000 bootstrap resamples + exact McNemar tests.", "size": 14, "space_after": 4},
            {"text": "• Stability: 6-class task trained across 3 random seeds (42, 43, 44).", "size": 14},
        ],
    )
    set_notes(
        s,
        "Student 2 — Rahul (Slide 3/3)\n"
        "- Contrast the 3 architectures simply: ConvNeXt (pure CNN), Swin (transformer), MobileViT-v2 (lightweight hybrid).\n"
        "- Point out that all 3 used the exact same 15-epoch recipe and statistical checks, then hand off to Student 3 (Subhasish)."
    )

    # ======================================================================
    # STUDENT 3 — Subhasish Sahu (202314600) — Slides 8, 9, 10
    # ======================================================================

    # --- Slide 8: SIX-CLASS LEAF BENCHMARK ---
    s = make_blank_slide(prs, content_layout, footer_el, "SIX-CLASS LEAF BENCHMARK", student_num=3, part_idx=1)
    kpis = [
        ("77.62% Acc  |  75.85 F1", "ConvNeXt-Tiny (1st on Seed 42)", NAVY),
        ("75.81% Acc  |  74.15 F1", "MobileViT-v2 (6.3× Smaller)", TEAL),
        ("71.84% Acc  |  71.13 F1", "Swin-Tiny (3rd on Seed 42)", CRIMSON),
    ]
    for i, (big, sub, col) in enumerate(kpis):
        add_card(
            s, 0.84 + i * 4.08, 1.32, 3.94, 1.18,
            fill=LIGHT, border=col,
            paras=[
                {"text": big, "size": 20.5, "bold": True, "color": col, "align": PP_ALIGN.CENTER, "space_after": 3},
                {"text": sub, "size": 13.5, "bold": True, "color": BLACK, "align": PP_ALIGN.CENTER},
            ],
        )

    add_table(
        s,
        [
            ["Model", "Accuracy", "Macro-F1", "95% CI"],
            ["ConvNeXt-T", "77.62%", "75.85%", "71.7–79.6"],
            ["MobileViT-v2", "75.81%", "74.15%", "70.2–78.1"],
            ["Swin-T", "71.84%", "71.13%", "67.1–74.9"],
        ],
        x=0.84, y=2.72, w=5.95, h=1.88,
        col_widths=[1.75, 1.30, 1.30, 1.60], size=13, header_size=13, row_height=0.46, bold_rows=(1,),
    )
    add_card(
        s, 0.84, 4.78, 5.95, 1.98,
        title="Key Takeaways (n = 554 Test Images)",
        title_size=15,
        paras=[
            {"text": "• ConvNeXt-Tiny scores highest on Seed 42.", "size": 14.5, "space_after": 5},
            {"text": "• MobileViT-v2 comes within 1.7 pts using 6.3× fewer parameters.", "size": 14.5, "space_after": 5},
            {"text": "• Overlapping 95% CIs mean single-run rankings are close, not absolute.", "size": 14.5},
        ],
    )
    add_picture_fit(s, PPT_FIG / "ppt_six_class_perf.png", 6.98, 2.66, 6.00, 4.15)
    set_notes(
        s,
        "Student 3 — Subhasish (Slide 1/3)\n"
        "- Present the main 6-class benchmark on 554 held-out images.\n"
        "- Highlight how close ConvNeXt-T (75.85 F1) and MobileViT-v2 (74.15 F1) are despite MobileViT-v2 being 6.3x smaller."
    )

    # --- Slide 9: WHERE DO ERRORS HAPPEN? ---
    s = make_blank_slide(prs, content_layout, footer_el, "WHERE DO ERRORS HAPPEN?", student_num=3, part_idx=2)
    add_picture_fit(s, PPT_FIG / "ppt_per_class_f1.png", 0.82, 1.30, 7.15, 3.45)
    add_card(
        s, 0.82, 4.86, 7.15, 1.92,
        title="Main Error Causes",
        title_size=15,
        paras=[
            {"text": "• Healthy is easiest: 100% recall (41/41) for all models (98.8–100% F1).", "size": 14, "space_after": 4},
            {"text": "• Spot confusion: ConvNeXt confuses 12/53 Septoria → Rust and 5/34 Frog-eye → Septoria.", "size": 14, "space_after": 4},
            {"text": "• Small classes (<60% F1): Septoria & Frog-eye share look-alike necrotic spots.", "size": 14},
        ],
    )
    add_picture_fit(s, PPT_FIG / "ppt_error_gallery.png", 8.15, 1.32, 4.82, 5.15)
    caption(s, "Top confident ConvNeXt-T errors (leaf spot & pest overlap).", 8.15, 6.50, 4.82, 11.5)
    set_notes(
        s,
        "Student 3 — Subhasish (Slide 2/3)\n"
        "- Point to the bar chart: Healthy & Mosaic exceed 85-100%, while Septoria & Frog-eye stay under 60%.\n"
        "- Show the 4 real error examples on the right explaining why pest holes and leaf spots look ambiguous."
    )

    # --- Slide 10: STATISTICAL TESTS & 3-SEED STABILITY ---
    s = make_blank_slide(prs, content_layout, footer_el, "STATISTICAL TESTS & 3-SEED STABILITY", student_num=3, part_idx=3)
    add_text(s, 0.84, 1.28, 6.00, 0.30,
             [{"text": "Paired McNemar Tests (Accuracy, n = 554)", "size": 14.5, "bold": True, "color": NAVY}])
    add_table(
        s,
        [
            ["Model Pair", "A / B Wins", "p-value", "Significant?"],
            ["ConvNeXt vs Swin", "61 vs 29", "0.0010", "Yes (p < 0.0167)"],
            ["ConvNeXt vs MobileViT", "42 vs 32", "0.2954", "No (Tie)"],
            ["MobileViT vs Swin", "58 vs 36", "0.0298", "No (Bonferroni)"],
        ],
        x=0.84, y=1.60, w=6.00, h=1.72,
        col_widths=[2.10, 1.15, 1.05, 1.70], size=12, header_size=12, row_height=0.42, bold_rows=(1,),
    )
    add_text(s, 0.84, 3.48, 6.00, 0.30,
             [{"text": "Three-Seed Macro-F1 (Seeds 42, 43, 44)", "size": 14.5, "bold": True, "color": NAVY}])
    add_table(
        s,
        [
            ["Model", "Mean ± SD", "Min – Max"],
            ["ConvNeXt-Tiny", "74.17 ± 1.69%", "72.47 – 75.85%"],
            ["MobileViT-v2", "73.12 ± 2.07%", "70.73 – 74.47% (#1 @44)"],
            ["Swin-Tiny", "72.21 ± 1.71%", "71.13 – 74.18%"],
        ],
        x=0.84, y=3.80, w=6.00, h=1.72,
        col_widths=[1.85, 1.75, 2.40], size=12, header_size=12, row_height=0.42,
    )
    add_card(
        s, 0.84, 5.66, 6.00, 1.14,
        fill=LIGHT, border=NAVY,
        paras=[{
            "runs": [
                {"text": "Conclusion: ", "bold": True, "color": NAVY, "size": 14},
                {"text": "Multi-seed variance (~2 pts) matches model gaps; MobileViT-v2 wins Seed 44, so no single model dominates.", "size": 14},
            ]
        }],
    )
    add_picture_fit(s, PPT_FIG / "ppt_training_curves.png", 7.05, 1.48, 5.92, 4.95)
    caption(s, "Validation macro-F1 curves over 15 epochs on the 6-class leaf task.", 7.05, 6.45, 5.92, 11.5)
    set_notes(
        s,
        "Student 3 — Subhasish (Slide 3/3)\n"
        "- Explain McNemar: ConvNeXt beats Swin significantly, but ConvNeXt vs MobileViT is a statistical tie (p = 0.2954).\n"
        "- Show the 3-seed table: MobileViT-v2 wins at seed 44, proving rankings depend on random seed. Hand off to Student 4 (Asish)."
    )

    # ======================================================================
    # STUDENT 4 — Asish Choudhury (202320535) — Slides 11, 12, 13
    # ======================================================================

    # --- Slide 11: 4-CLASS LEAF VS 6-CLASS & UAV RESULTS ---
    s = make_blank_slide(prs, content_layout, footer_el, "4-CLASS LEAF VS 6-CLASS & UAV RESULTS", student_num=4, part_idx=1)
    add_text(s, 0.84, 1.28, 6.05, 0.30,
             [{"text": "4-Class Leaf Task (Septoria & Frog-Eye Dropped)", "size": 14.5, "bold": True, "color": NAVY}])
    add_table(
        s,
        [
            ["Model", "4-Cls Acc", "4-Cls F1", "Drop in 6-Cls"],
            ["ConvNeXt-T", "86.94%", "88.86%", "-13.01 pts"],
            ["Swin-T", "84.37%", "86.63%", "-15.50 pts"],
            ["MobileViT-v2", "84.15%", "86.49%", "-12.34 pts"],
            ["3-Model Ensemble", "87.37%", "89.20%", "vs 87.08% (p=0.46)"],
        ],
        x=0.84, y=1.60, w=6.05, h=1.98,
        col_widths=[1.85, 1.25, 1.25, 1.70], size=12, header_size=12, row_height=0.39, bold_rows=(4,),
    )
    add_picture_fit(s, PPT_FIG / "ppt_six_vs_four.png", 0.84, 3.66, 6.05, 3.12)

    add_text(s, 7.12, 1.28, 5.85, 0.30,
             [{"text": "4-Class Aerial UAV Canopy Task (n = 567)", "size": 14.5, "bold": True, "color": NAVY}])
    add_table(
        s,
        [
            ["Model", "Accuracy", "Macro-F1", "Test Errors"],
            ["MobileViT-v2", "99.47%", "99.57%", "3 / 567"],
            ["Swin-Tiny", "99.29%", "99.43%", "4 / 567"],
            ["ConvNeXt-Tiny", "98.77%", "99.00%", "7 / 567"],
        ],
        x=7.12, y=1.60, w=5.85, h=1.68,
        col_widths=[1.85, 1.30, 1.35, 1.35], size=12.5, header_size=12.5, row_height=0.41, bold_rows=(1,),
    )
    add_card(
        s, 7.12, 3.50, 5.85, 3.26,
        title="What This Proves",
        title_size=16,
        paras=[
            {"text": "• 4-Class Is Artificially Easy: Restoring the 2 spot diseases lowers Macro-F1 by 13.61 pts on average.", "size": 14.5, "space_after": 8},
            {"text": "• Matches Published Leaf Ensemble: 87.37% vs Mohanty et al. 87.08% (+1 image, p = 0.46).", "size": 14.5, "space_after": 8},
            {"text": "• Strong UAV Performance: MobileViT-v2 reaches 99.47%, slightly ahead of 99.30% & 99.15% baselines.", "size": 14.5},
        ],
    )
    set_notes(
        s,
        "Student 4 — Asish (Slide 1/3)\n"
        "- Show the slope chart on the left: dropping Septoria & Frog-eye artificially jumps F1 by 12.3–15.5 points.\n"
        "- Show that our 4-class leaf ensemble (87.37%) and UAV MobileViT-v2 (99.47%) match published baselines cleanly."
    )

    # --- Slide 12: RTX 4050 SPEED, VRAM & LIVE WEB APP ---
    s = make_blank_slide(prs, content_layout, footer_el, "RTX 4050 SPEED, VRAM & LIVE WEB APP", student_num=4, part_idx=2)
    add_table(
        s,
        [
            ["Model", "Params", "GFLOPs@320", "FP16 Speed", "Peak VRAM"],
            ["ConvNeXt-T", "27.82 M", "9.12", "6.30 ms", "140.7 MB"],
            ["Swin-T", "27.52 M", "9.93", "18.25 ms", "146.8 MB"],
            ["MobileViT-v2", "4.39 M", "2.92", "11.05 ms", "60.7 MB"],
        ],
        x=0.84, y=1.32, w=6.15, h=1.70,
        col_widths=[1.45, 1.05, 1.25, 1.20, 1.20], size=12.5, header_size=12.0, row_height=0.41, bold_rows=(1, 3),
    )
    add_picture_fit(s, PPT_FIG / "ppt_edge_320.png", 0.84, 3.12, 6.15, 2.68)
    add_card(
        s, 0.84, 5.88, 6.15, 0.92,
        fill=LIGHT, border=NAVY,
        paras=[{
            "runs": [
                {"text": "Hardware Trade-Off: ", "bold": True, "color": NAVY, "size": 13.5},
                {"text": "ConvNeXt-T runs fastest (6.3 ms FP16), while MobileViT-v2 uses 2.3× less VRAM (60.7 MB).", "size": 13.5},
            ]
        }],
    )

    add_text(
        s, 7.18, 1.30, 5.80, 0.78,
        [
            {"text": "Live Disease Recognition Studio (Web Interface)", "size": 16, "bold": True, "color": NAVY, "space_after": 2},
            {"text": "Loads saved models for real-time leaf/UAV prediction, confidence scores & lesion heatmaps.", "size": 13.5},
        ],
    )
    add_picture_fit(s, FIG / "app_screenshot_recognition.png", 7.18, 2.15, 5.80, 4.55)
    set_notes(
        s,
        "Student 4 — Asish (Slide 2/3)\n"
        "- Present the batch-1 320x320 RTX 4050 GPU benchmarks (torch.inference_mode): fewer parameters do not always mean faster GPU execution.\n"
        "- ConvNeXt-T is fastest (6.30 ms); MobileViT-v2 cuts VRAM 2.3x (60.7 MB).\n"
        "- Show the large web app screen on the right displaying Frog-Eye Leaf Spot diagnosis."
    )

    # --- Slide 13: CONCLUSION, LIMITATIONS & FUTURE WORK ---
    s = make_blank_slide(prs, content_layout, footer_el, "CONCLUSION, LIMITATIONS & FUTURE WORK", student_num=4, part_idx=3)
    add_card(
        s, 0.84, 1.36, 3.88, 4.18,
        title="Key Conclusions",
        title_size=18,
        paras=[
            {"text": "• Keeping all 6 leaf classes cuts Macro-F1 by 13.61 pts vs 4-class tests.", "size": 16.0, "space_after": 12},
            {"text": "• 3-seed results overlap (72.2–74.2%): no single winner across all runs.", "size": 16.0, "space_after": 12},
            {"text": "• ConvNeXt-T is fastest on GPU (6.3 ms); MobileViT-v2 uses 2.3× less VRAM and hits 99.47% on UAV.", "size": 16.0},
        ],
    )
    add_card(
        s, 4.96, 1.36, 3.88, 4.18,
        title="Study Limitations",
        title_size=18,
        paras=[
            {"text": "• Single Indian state (Maharashtra) with no external regional test set.", "size": 16.0, "space_after": 12},
            {"text": "• Fixed 60/20/20 split and 15-epoch budget without test-time augmentation.", "size": 16.0, "space_after": 12},
            {"text": "• No pixel-level lesion masks or severity labels; 169 vs 222 frog-eye image shortfall.", "size": 16.0},
        ],
    )
    add_card(
        s, 9.08, 1.36, 3.88, 4.18,
        title="Future Work",
        title_size=18,
        paras=[
            {"text": "• Full 5-fold cross validation and multi-region field sampling.", "size": 16.0, "space_after": 12},
            {"text": "• Pixel lesion segmentation & severity grading to separate spot diseases.", "size": 16.0, "space_after": 12},
            {"text": "• INT8 latency testing directly on smartphones and drone processors.", "size": 16.0},
        ],
    )
    add_card(
        s, 0.84, 5.74, 12.12, 1.04,
        fill=LIGHT, border=NAVY,
        paras=[{
            "runs": [
                {"text": "Data & Code Availability: ", "bold": True, "color": NAVY, "size": 14.5},
                {"text": "Mendeley Data V1 (DOI 10.17632/hkbgh5s3b7.1, CC BY 4.0); notebooks, frozen splits, trained weights & environment manifest (Python 3.13, PyTorch 2.14, CUDA 13.0).", "size": 14.5},
            ]
        }],
    )
    set_notes(
        s,
        "Student 4 — Asish (Slide 3/3)\n"
        "- Wrap up with 3 clear columns: Conclusions, Limitations, and Future Work.\n"
        "- Mention full reproducibility via Mendeley Data and included code/checkpoints before Reference & Thank You."
    )

    set_notes(ref_slide, "Shared Slide 14 — Key References (preserved from template).")
    set_notes(thanks_slide, "Shared Slide 15 — Thank You & Q&A (preserved from template).")

    order = (
        [title_id]
        + [s.slide_id for s in prs.slides if s.slide_id not in (title_id, ref_id, thanks_id)]
        + [ref_id, thanks_id]
    )
    elems = {int(el.get("id")): el for el in list(sldIdLst)}
    for el in list(sldIdLst):
        sldIdLst.remove(el)
    for sid in order:
        sldIdLst.append(elems[sid])

    prs.core_properties.comments = (
        "Projector-friendly 15-slide minorPPt.pptx: 1 Intro + 4x3 Presenter Slides + Reference + Thank You."
    )
    prs.save(str(DST))
    print(f"Saved {DST} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
