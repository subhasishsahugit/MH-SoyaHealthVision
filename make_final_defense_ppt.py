# -*- coding: utf-8 -*-
"""
Build the finalized, publication-synced 12-slide presentation:
    D:\\MHsoy2\\MHsoy2_Final_Defense.pptx

Every metric, split count, p-value, hardware profile, and figure is sourced
exclusively from the finalized manuscript (D:\\MHsoy2\\paper\\main.tex) and verified
run outputs (runs\\edge_cost_clean.csv, runs\\benchmark_uav4.csv, runs\\report.json,
data\\meta\\splits.csv) and D:\\MHsoy2\\paper\\figures\\.
"""
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "paper" / "figures"
OUT_PPT = ROOT / "MHsoy2_Final_Defense.pptx"

SLIDE_W = 13.333
SLIDE_H = 7.500

# Academic palette aligned with make_title_defense_ppt_v2.py & paper/figures/
NAVY = RGBColor(0x0F, 0x2D, 0x5E)
BLUE = RGBColor(0x1F, 0x5F, 0x8B)
TEAL = RGBColor(0x2A, 0x9D, 0x8F)
CRIMSON = RGBColor(0xB2, 0x3A, 0x48)
AMBER = RGBColor(0xB4, 0x53, 0x09)
INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x4B, 0x55, 0x63)
LIGHT_MUTED = RGBColor(0x6B, 0x72, 0x80)
SURFACE = RGBColor(0xF8, 0xFA, 0xFC)
TINT_BLUE = RGBColor(0xEA, 0xF0, 0xF8)
TINT_TEAL = RGBColor(0xEC, 0xFD, 0xF5)
TINT_AMBER = RGBColor(0xFF, 0xF7, 0xED)
TINT_RED = RGBColor(0xFD, 0xEC, 0xEC)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)
RULE = RGBColor(0xDC, 0xE4, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Calibri"
TOTAL_SLIDES = 12


def set_notes(slide, text):
    """Embed speaker script into PowerPoint's native Notes pane."""
    tf = slide.notes_slide.notes_text_frame
    tf.text = text.strip()


def add_rect(slide, x, y, w, h, fill=SURFACE, border=None, border_pt=1.0, rounded=False, radius=0.04):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        shp.adjustments[0] = radius
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    return shp


def add_text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0.0, 0.0, 0.0, 0.0)):
    """
    paras: list of dicts supporting:
      - text OR runs: list of run dicts {text, size, bold, italic, color}
      - size, bold, italic, color, align, line, space_before, space_after
    """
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
        p.line_spacing = spec.get("line", 1.12)
        p.space_before = Pt(spec.get("space_before", 0))
        p.space_after = Pt(spec.get("space_after", 0))
        if "runs" in spec:
            for rspec in spec["runs"]:
                r = p.add_run()
                r.text = rspec["text"]
                r.font.name = FONT
                r.font.size = Pt(rspec.get("size", spec.get("size", 14)))
                r.font.bold = rspec.get("bold", False)
                r.font.italic = rspec.get("italic", False)
                r.font.color.rgb = rspec.get("color", spec.get("color", INK))
        else:
            r = p.add_run()
            r.text = spec["text"]
            r.font.name = FONT
            r.font.size = Pt(spec.get("size", 14))
            r.font.bold = spec.get("bold", False)
            r.font.italic = spec.get("italic", False)
            r.font.color.rgb = spec.get("color", INK)
    return tb


def add_card(slide, x, y, w, h, title=None, paras=None, fill=SURFACE, border=BORDER,
             accent_color=None, title_size=14.5, title_color=NAVY, pad_x=0.16, pad_y=0.11,
             anchor=MSO_ANCHOR.TOP):
    """Rounded card with optional left/top accent bar."""
    add_rect(slide, x, y, w, h, fill=fill, border=border, border_pt=1.0, rounded=True, radius=0.03)
    if accent_color is not None:
        add_rect(slide, x, y + 0.04, 0.06, h - 0.08, fill=accent_color, border=None, rounded=False)
        pad_x_eff = pad_x + 0.04
    else:
        pad_x_eff = pad_x
    all_paras = []
    if title:
        all_paras.append({
            "text": title, "size": title_size, "bold": True, "color": title_color,
            "space_after": 4, "line": 1.05,
        })
    if paras:
        all_paras.extend(paras)
    if all_paras:
        add_text(
            slide, x + pad_x_eff, y + pad_y, w - pad_x_eff - pad_x, h - 2 * pad_y,
            all_paras, anchor=anchor,
        )


def add_picture_fit(slide, filename, x, y, max_w, max_h, frame=False):
    path = FIG / filename
    assert path.exists(), f"Missing finalized figure: {path}"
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
    if frame:
        add_rect(slide, left - 0.04, top - 0.04, w + 0.08, h + 0.08,
                 fill=WHITE, border=RULE, border_pt=0.8, rounded=False)
    return slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(w), Inches(h))


def add_caption(slide, text, x, y, w, size=10.5):
    add_text(
        slide, x, y, w, 0.26,
        [{"text": text, "size": size, "italic": True, "color": LIGHT_MUTED,
          "align": PP_ALIGN.CENTER, "line": 1.0}],
    )


def add_table(slide, data, x, y, w, h, col_widths=None, size=11.5, header_size=11.5,
              bold_rows=(), highlight_rows=(), first_col_bold=True, row_height=None,
              left_cols=(0,)):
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
            is_header = (ri == 0)
            is_bold_row = (ri in bold_rows)
            is_hl = (ri in highlight_rows)
            cell.fill.solid()
            if is_header:
                cell.fill.fore_color.rgb = NAVY
                color, bold = WHITE, True
            elif is_hl:
                cell.fill.fore_color.rgb = TINT_TEAL
                color = INK
                bold = is_bold_row or (first_col_bold and ci == 0)
            else:
                cell.fill.fore_color.rgb = WHITE if ri % 2 == 1 else TINT_BLUE
                color = INK
                bold = is_bold_row or (first_col_bold and ci == 0)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if ci in left_cols else PP_ALIGN.CENTER
                p.line_spacing = 1.02
                for r in p.runs:
                    r.font.name = FONT
                    r.font.size = Pt(header_size if is_header else size)
                    r.font.bold = bold
                    r.font.color.rgb = color
    return tbl


def new_content_slide(prs, slide_num, kicker, title, pill=None, title_size=24):
    blank_layout = prs.slide_layouts[6]
    s = prs.slides.add_slide(blank_layout)

    # White clean canvas + top dual-tone academic rule
    add_rect(s, 0.0, 0.0, SLIDE_W * 0.72, 0.07, fill=NAVY)
    add_rect(s, SLIDE_W * 0.72, 0.0, SLIDE_W * 0.28, 0.07, fill=TEAL)

    # Section kicker & slide title
    add_text(
        s, 0.55, 0.16, 8.80, 0.22,
        [{"text": kicker.upper(), "size": 9.5, "bold": True, "color": BLUE, "line": 1.0}],
    )
    add_text(
        s, 0.55, 0.36, 9.25, 0.50,
        [{"text": title, "size": title_size, "bold": True, "color": NAVY, "line": 1.0}],
    )

    if pill:
        add_rect(s, 9.95, 0.28, 2.83, 0.42, fill=TINT_BLUE, border=BORDER, border_pt=0.8, rounded=True, radius=0.15)
        add_text(
            s, 10.02, 0.30, 2.70, 0.38,
            [{"text": pill, "size": 10.5, "bold": True, "color": NAVY, "align": PP_ALIGN.CENTER, "line": 1.0}],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    # Divider under header
    add_rect(s, 0.55, 0.90, 12.23, 0.015, fill=RULE)

    # Clean footer
    add_rect(s, 0.55, 7.06, 12.23, 0.012, fill=RULE)
    add_text(
        s, 0.55, 7.12, 9.50, 0.25,
        [{"text": "Soybean Leaf Disease Classification  ·  MH-SoyaHealthVision Benchmark (DOI: 10.17632/hkbgh5s3b7.1)",
          "size": 9.5, "color": LIGHT_MUTED, "line": 1.0}],
    )
    add_text(
        s, 10.80, 7.12, 1.98, 0.25,
        [{"text": f"Slide {slide_num} / {TOTAL_SLIDES}", "size": 9.5, "bold": True,
          "color": NAVY, "align": PP_ALIGN.RIGHT, "line": 1.0}],
    )
    return s


def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank_layout = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: TITLE SLIDE
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    add_rect(s1, 0.0, 0.0, 0.22, SLIDE_H, fill=NAVY)
    add_rect(s1, 0.22, 0.0, 0.06, SLIDE_H, fill=TEAL)
    add_rect(s1, 0.28, 0.0, SLIDE_W - 0.28, 0.07, fill=NAVY)

    # Top badge
    add_rect(s1, 0.85, 0.72, 5.15, 0.36, fill=TINT_BLUE, border=BORDER, border_pt=0.8, rounded=True, radius=0.15)
    add_text(
        s1, 0.95, 0.74, 4.95, 0.32,
        [{"text": "MH-SOYAHEALTHVISION BENCHMARK  ·  FOLIAR & UAV VISION",
          "size": 10.5, "bold": True, "color": NAVY, "align": PP_ALIGN.CENTER, "line": 1.0}],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    # Main Paper Title
    add_text(
        s1, 0.85, 1.32, 11.65, 1.05,
        [{"text": "Soybean Leaf Disease Classification",
          "size": 42, "bold": True, "color": NAVY, "line": 1.05}],
    )
    add_text(
        s1, 0.85, 2.28, 11.65, 0.82,
        [{"text": "Leakage-Controlled Six-Class Foliar and Four-Class UAV Benchmarking of ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2",
          "size": 19, "color": MUTED, "line": 1.18}],
    )

    add_rect(s1, 0.85, 3.24, 3.20, 0.04, fill=TEAL)

    # Cleanly editable author / presenter placeholder card
    add_card(
        s1, 0.85, 3.55, 11.65, 1.32,
        fill=SURFACE, border=BORDER, accent_color=BLUE,
        paras=[
            {"runs": [
                {"text": "Author / Presenter: ", "bold": True, "color": NAVY, "size": 15.5},
                {"text": "[Insert Author / Presenter Name(s)]", "italic": True, "color": MUTED, "size": 15.5},
            ], "space_after": 6},
            {"runs": [
                {"text": "Affiliation / Session: ", "bold": True, "color": NAVY, "size": 14.0},
                {"text": "[Insert Department / Institution / Defense Date]", "italic": True, "color": LIGHT_MUTED, "size": 14.0},
            ]},
        ],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    # Dataset DOI & Provenance strip
    add_text(
        s1, 0.85, 5.05, 11.65, 0.34,
        [{"runs": [
            {"text": "Dataset: ", "bold": True, "color": NAVY, "size": 13},
            {"text": "MH-SoyaHealthVision V1 (Mendeley Data, CC BY 4.0)   |   ", "color": INK, "size": 13},
            {"text": "DOI: ", "bold": True, "color": NAVY, "size": 13},
            {"text": "10.17632/hkbgh5s3b7.1   ", "color": BLUE, "bold": True, "size": 13},
            {"text": "|   Fixed Group-Stratified 60/20/20 Split", "color": MUTED, "size": 13},
        ]}],
    )

    # 4 Bottom summary metric cards
    s1_pills = [
        ("2,769 Leaf Photos", "6 Foliar Classes · 554 Test", BLUE),
        ("2,835 UAV Frames", "4 Canopy Classes · 567 Test", TEAL),
        ("3 Backbones × 3 Seeds", "Bootstrap CI + Exact McNemar", NAVY),
        ("RTX 4050 Profiled", "Native 320×320 FP16/FP32", CRIMSON),
    ]
    pw, gap = 2.76, 0.20
    for i, (big, sub, col) in enumerate(s1_pills):
        px = 0.85 + i * (pw + gap)
        add_card(
            s1, px, 5.56, pw, 1.15,
            fill=WHITE, border=BORDER, accent_color=col,
            paras=[
                {"text": big, "size": 16.5, "bold": True, "color": col, "space_after": 4, "line": 1.05},
                {"text": sub, "size": 12.0, "color": MUTED, "line": 1.1},
            ],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    add_text(
        s1, 0.85, 7.05, 11.65, 0.28,
        [{"text": "Final Verified Project Defense Deck  ·  Synced to manuscript (paper/main.pdf) & clean hardware benchmark (runs/edge_cost_clean.csv)",
          "size": 9.5, "color": LIGHT_MUTED}],
    )
    set_notes(s1, (
        "SLIDE 1 — Title Slide\n"
        "Good morning/afternoon. Today I am presenting our benchmark study titled 'Soybean Leaf Disease Classification', "
        "which evaluates modern convolutional, transformer, and lightweight hybrid vision models on the MH-SoyaHealthVision V1 dataset "
        "(Mendeley Data DOI: 10.17632/hkbgh5s3b7.1). Unlike earlier work that simplified the foliar task to four classes or allowed image-level "
        "split leakage, we establish a strict SHA-256 and dHash leakage-controlled protocol covering all six ground foliar classes (2,769 images), "
        "a matched four-class foliar ablation (2,332 images), four-class aerial UAV imagery (2,835 frames), multi-seed statistical testing, "
        "and clean native 320x320 hardware profiling on an RTX 4050 GPU."
    ))

    # =========================================================================
    # SLIDE 2: MOTIVATION & RESEARCH GAP
    # =========================================================================
    s2 = new_content_slide(
        prs, 2,
        "01 · Motivation & Problem Statement",
        "Motivation & Research Gap",
        pill="4 vs 6 Class Reality Gap",
    )

    add_card(
        s2, 0.55, 1.08, 5.95, 1.72,
        title="Maharashtra Agronomy & Field Scouting Limits",
        title_size=14.5, title_color=NAVY, fill=SURFACE, border=BORDER, accent_color=BLUE,
        paras=[
            {"text": "• Soybean spans ~3.8 million hectares in Maharashtra; foliar pathogens and insect pests cause severe yield loss.", "size": 13.0, "space_after": 4},
            {"text": "• Manual scouting is slow and observer-dependent; outdoor smartphone/UAV frames add soil, weeds, glare, and variable angles.", "size": 13.0},
        ],
    )
    add_card(
        s2, 0.55, 2.94, 5.95, 1.98,
        title="Why Prior Work Dropped Hard Classes (4 vs 6)",
        title_size=14.5, title_color=CRIMSON, fill=TINT_RED, border=BORDER, accent_color=CRIMSON,
        paras=[
            {"text": "• Early Asian rust, Septoria brown spot, and frog-eye leaf spot form visually overlapping necrotic spots.", "size": 13.0, "space_after": 4},
            {"text": "• Prior leaf work (Mohanty et al., 87.08%) dropped Septoria & frog-eye—pruning the hardest differential diagnosis and inflating scores.", "size": 13.0},
        ],
    )
    add_card(
        s2, 0.55, 5.06, 5.95, 1.82,
        title="Domain Conflation & Split Leakage",
        title_size=14.5, title_color=AMBER, fill=TINT_AMBER, border=BORDER, accent_color=AMBER,
        paras=[
            {"text": "• Published 99.30% / 99.15% scores measure 4-class aerial UAV canopy frames—not 6-class close-up leaf diagnosis.", "size": 13.0, "space_after": 4},
            {"text": "• Image-level random splits let duplicate or burst shots straddle train and test folds, artificially inflating test accuracy.", "size": 13.0},
        ],
    )

    add_card(
        s2, 6.72, 1.08, 6.06, 5.80,
        title="Five Core Contributions of This Study",
        title_size=15.5, title_color=NAVY, fill=WHITE, border=BLUE,
        paras=[
            {"runs": [
                {"text": "1. Full 6-Class Foliar Benchmark: ", "bold": True, "color": NAVY, "size": 13.5},
                {"text": "Evaluate all 2,769 deduplicated leaf photos across all 6 classes on a fixed leakage-free 60/20/20 split (n = 554 test).", "size": 13.5},
            ], "space_after": 10},
            {"runs": [
                {"text": "2. Matched 4-Class Ablation: ", "bold": True, "color": BLUE, "size": 13.5},
                {"text": "Retrain identical models and splits on the 4-class leaf subset (n = 467 test) to quantify the exact 12.34–15.50 pt (13.61 mean) drop from restoring hard spot classes.", "size": 13.5},
            ], "space_after": 10},
            {"runs": [
                {"text": "3. Complementary 4-Class UAV Benchmark: ", "bold": True, "color": TEAL, "size": 13.5},
                {"text": "Benchmark 2,835 deduplicated aerial frames (71 burst clusters isolated; n = 567 test) under the exact same protocol.", "size": 13.5},
            ], "space_after": 10},
            {"runs": [
                {"text": "4. Statistical & Multi-Seed Rigor: ", "bold": True, "color": NAVY, "size": 13.5},
                {"text": "2,000-resample bootstrap 95% CIs, exact McNemar tests (Bonferroni α = 0.0167), exact binomial baselines, and 3 training seeds (42, 43, 44).", "size": 13.5},
            ], "space_after": 10},
            {"runs": [
                {"text": "5. Native 320×320 Profiling & Web Studio: ", "bold": True, "color": CRIMSON, "size": 13.5},
                {"text": "Clean torch.inference_mode() RTX 4050 FP32/FP16 latency & peak VRAM profiling alongside a live PyTorch diagnosis prototype.", "size": 13.5},
            ]},
        ],
    )
    set_notes(s2, (
        "SLIDE 2 — Motivation & Research Gap\n"
        "Soybean is cultivated across roughly 3.8 million hectares in Maharashtra, where foliar diseases and insect feeding directly threaten yield. "
        "Manual visual scouting does not scale well, and outdoor field photographs are cluttered by soil, weeds, shadows, and glare. "
        "More critically, early Asian rust, Septoria brown spot, and frog-eye leaf spot all present as small brown necrotic lesions. "
        "Prior MH-SoyaHealthVision leaf studies, notably Mohanty et al. (2026) at 87.08%, dropped Septoria and frog-eye entirely and evaluated only four classes. "
        "Meanwhile, headline scores of 99.30% and 99.15% come from 4-class UAV frames, not close-up leaves, and earlier studies did not state duplicate filtering before splitting. "
        "To resolve this, we introduce five concrete contributions: a full 6-class foliar benchmark, a matched 4-class rerun to measure the class-pruning illusion, "
        "a unified 4-class UAV evaluation, rigorous statistical and 3-seed testing, and clean native 320x320 hardware profiling paired with a web prototype."
    ))

    # =========================================================================
    # SLIDE 3: LITERATURE COMPARISON (TABLE 1)
    # =========================================================================
    s3 = new_content_slide(
        prs, 3,
        "02 · Literature Comparison",
        "Literature Comparison (Table 1)",
        pill="Direct Protocol Audit",
    )

    table1_data = [
        ["Study", "Imagery", "Classes", "Model", "Reported Score", "Split Protocol", "Duplicate Handling"],
        ["Shinde & Attar (2025) [1]", "Leaf + UAV", "6 / 4", "—", "Dataset descriptor", "n/a", "n/a"],
        ["Mohanty et al. (2026) [2]", "Leaf + UAV", "4", "MaxViT + ConvNeXt ens.", "87.08% (leaf)", "Stratified 70:15:15, image-level", "Not reported"],
        ["Shinde & Attar (2026) [3]", "UAV", "4", "SPGT-ConvTransformer", "99.30%", "Stratified 70:15:15, image-level", "Not reported"],
        ["Nath et al. (2026) [4]", "UAV", "4", "ResNet-50", "99.15%ᵃ", "Not statedᵇ", "Not statedᵇ"],
        [
            "This Work (MHsoy2)",
            "Leaf + UAV",
            "6 / 4",
            "ConvNeXt-T, Swin-T,\nMobileViT-v2",
            "77.62% (6-cls leaf)\n87.37% (4-cls ens.)\n99.47% (4-cls UAV)",
            "Stratified group 5-fold,\nfixed 60/20/20",
            "SHA-256 exact dedup;\n64-bit dHash burst audit",
        ],
    ]
    add_table(
        s3, table1_data,
        x=0.55, y=1.08, w=12.23, h=3.88,
        col_widths=[2.05, 1.00, 0.78, 2.00, 1.90, 2.25, 2.25],
        size=11.0, header_size=11.2, bold_rows=(5,), highlight_rows=(5,),
        left_cols=(0, 3, 4, 5, 6),
    )

    add_text(
        s3, 0.55, 5.04, 12.23, 0.34,
        [{"text": "ᵃReported on an augmented training set.   ᵇThe accessible IEEE ESIC 2026 record does not specify the split recipe or duplicate handling.",
          "size": 10.5, "italic": True, "color": MUTED}],
    )

    add_card(
        s3, 0.55, 5.44, 5.95, 1.44,
        title="Gap 1: Missing Full Six-Class Foliar Baseline",
        title_size=13.5, title_color=NAVY, fill=TINT_BLUE, border=BORDER, accent_color=BLUE,
        paras=[{
            "text": "Prior leaf work evaluated only 4 classes (dropping Septoria & frog-eye). We establish the first benchmark across all 6 foliar classes (77.62% acc / 75.85% macro-F1).",
            "size": 12.2, "line": 1.15,
        }],
    )
    add_card(
        s3, 6.83, 5.44, 5.95, 1.44,
        title="Gap 2: Unaudited Splits vs. Point-Estimate Margins",
        title_size=13.5, title_color=TEAL, fill=TINT_TEAL, border=BORDER, accent_color=TEAL,
        paras=[{
            "text": "Our stricter group-aware split still matches Mohanty et al. on 4-class leaf (87.37% vs 87.08%, p = 0.46) and Shinde/Nath on UAV (99.47% vs 99.30%/99.15%, p = 0.44/0.29).",
            "size": 12.2, "line": 1.15,
        }],
    )
    set_notes(s3, (
        "SLIDE 3 — Literature Comparison (Table 1)\n"
        "Table 1 maps our work directly against all four prior MH-SoyaHealthVision publications. "
        "Shinde & Attar (2025) released the original Mendeley Data V1 dataset across 6 leaf and 4 UAV classes. "
        "Mohanty et al. (2026) reported 87.08% on leaf imagery using a MaxViT + ConvNeXt ensemble, but reduced the task to 4 classes using an image-level 70:15:15 split without reported deduplication. "
        "For aerial UAV frames, Shinde & Attar (2026) reported 99.30% with SPGT-ConvTransformer and Nath et al. (2026) reported 99.15% with ResNet-50 on an augmented training set. "
        "Our benchmark is the only protocol covering all 6 foliar classes alongside matched 4-class leaf and 4-class UAV tasks under SHA-256 deduplication, 64-bit dHash burst clustering, and a fixed group-stratified 60/20/20 split."
    ))

    # =========================================================================
    # SLIDE 4: DATASET AUDIT & ZERO-LEAKAGE SPLITS
    # =========================================================================
    s4 = new_content_slide(
        prs, 4,
        "03 · Data Hygiene & Leakage Control",
        "Dataset Audit & Zero-Leakage Splits",
        pill="5,624 Raw → 5,604 Clean",
    )

    add_card(
        s4, 0.55, 1.04, 6.50, 2.74,
        title="Inventory Audit, Deduplication & Partitioning",
        title_size=13.2, title_color=NAVY, fill=SURFACE, border=BORDER, accent_color=NAVY,
        pad_y=0.08,
        paras=[
            {"runs": [
                {"text": "• Raw Archive (5,624 files, 10 zips, 10.47 GB): ", "bold": True, "size": 11.2},
                {"text": "2,782 leaf + 2,842 UAV frames; 100% readable.", "size": 11.2},
            ], "space_after": 2.5, "line": 1.08},
            {"runs": [
                {"text": "• Shortfalls Discovered: ", "bold": True, "color": CRIMSON, "size": 11.2},
                {"text": "Frog-eye leaf spot has 169 local images vs 222 in descriptor (-53 shortfall); UAV has -3 frames.", "size": 11.2},
            ], "space_after": 2.5, "line": 1.08},
            {"runs": [
                {"text": "• SHA-256 Exact Purge (20 dupes): ", "bold": True, "color": BLUE, "size": 11.2},
                {"text": "13 leaf + 7 UAV byte-identical copies removed → 5,604 curated (2,769 leaf + 2,835 UAV).", "size": 11.2},
            ], "space_after": 2.5, "line": 1.08},
            {"runs": [
                {"text": "• 64-bit dHash Audit (Hamming ≤ 4): ", "bold": True, "color": TEAL, "size": 11.2},
                {"text": "Leaf = 0 near-dup clusters (all singletons). UAV = 71 burst clusters (192 frames) locked to single folds.", "size": 11.2},
            ], "space_after": 2.5, "line": 1.08},
            {"runs": [
                {"text": "• Fixed Group-Stratified 60/20/20 Split: ", "bold": True, "size": 11.2},
                {"text": "Leaf 1,661 / 554 / 554; UAV 1,701 / 567 / 567; Leaf-4 1,399 / 466 / 467.", "size": 11.2},
            ], "line": 1.08},
        ],
    )

    # Three finalized figures (fig13, fig01, fig02)
    add_picture_fit(s4, "fig13_class_examples.png", 7.22, 1.04, 5.56, 2.70, frame=True)
    add_caption(s4, "Fig 13: Centre-cropped 320×320 samples across all 6 foliar classes (necrotic spot overlap).", 7.22, 3.78, 5.56, 9.5)

    add_picture_fit(s4, "fig01_dataset_composition.png", 0.55, 4.08, 6.50, 2.54, frame=True)
    add_caption(s4, "Fig 1: Curated class counts vs. Data in Brief red dashes (-53 frog-eye gap).", 0.55, 6.68, 6.50, 9.5)

    add_picture_fit(s4, "fig02_split_composition.png", 7.22, 4.08, 5.56, 2.54, frame=True)
    add_caption(s4, "Fig 2: Fixed 60/20/20 group-stratified split across the 6 leaf classes.", 7.22, 6.68, 5.56, 9.5)

    set_notes(s4, (
        "SLIDE 4 — Dataset Audit & Zero-Leakage Splits\n"
        "Extracting all 10 Mendeley V1 archives totaling 10.47 GB yielded 5,624 valid raw images: 2,782 ground leaf photos and 2,842 UAV frames. "
        "Our inventory audit uncovered an undocumented 53-image shortfall in frog-eye leaf spot: 169 files are present locally versus 222 reported in Data in Brief, plus a 3-frame UAV shortfall. "
        "Next, SHA-256 cryptographic hashing removed 20 exact duplicates—13 from leaf and 7 from UAV—leaving 5,604 curated images (2,769 leaf and 2,835 UAV). "
        "A 64-bit dHash perceptual check at Hamming distance <= 4 confirmed zero near-duplicate clusters in the leaf set, whereas the UAV set contains 71 burst clusters spanning 192 frames. "
        "Using StratifiedGroupKFold (k=5), we locked whole clusters inside single folds and fixed fold 0 as held-out test (554 leaf / 567 UAV), fold 1 as validation (554 / 567), and folds 2–4 as training (1,661 / 1,701)."
    ))

    # =========================================================================
    # SLIDE 5: EXPERIMENTAL WORKFLOW
    # =========================================================================
    s5 = new_content_slide(
        prs, 5,
        "04 · Methodology Pipeline",
        "End-to-End Experimental Workflow",
        pill="5-Stage Leakage-Free Design",
    )

    add_picture_fit(s5, "fig_flow_clean.png", 0.55, 1.04, 12.23, 4.86, frame=True)

    flow_notes = [
        ("Zero Cross-Fold Leakage", "SHA-256 exact purge (20 clones) + dHash cluster locking (71 UAV burst groups) run before any split assignment.", BLUE),
        ("Strict Selection Hygiene", "Checkpoints selected strictly by validation Macro-F1; test folds (554 leaf / 567 UAV) evaluated once with no TTA.", TEAL),
        ("Clean Hardware Profiling", "Native 320×320 torch.inference_mode() CUDA-event timing (30 warmup + 150 iters) on isolated model instances.", NAVY),
    ]
    fw, fg = 3.94, 0.205
    for i, (ft, fd, col) in enumerate(flow_notes):
        add_card(
            s5, 0.55 + i * (fw + fg), 6.02, fw, 0.94,
            fill=SURFACE, border=BORDER, accent_color=col, pad_y=0.07,
            paras=[
                {"text": ft, "size": 12.2, "bold": True, "color": col, "space_after": 2, "line": 1.0},
                {"text": fd, "size": 10.6, "color": INK, "line": 1.06},
            ],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    set_notes(s5, (
        "SLIDE 5 — Experimental Workflow\n"
        "This five-stage diagram summarizes our finalized pipeline. Stage 1 verifies all 5,624 raw files and reconciles class counts. "
        "Stage 2 runs SHA-256 deduplication and 64-bit dHash perceptual clustering. Stage 3 builds the deterministic 5-fold group-stratified 60/20/20 split. "
        "Stage 4 executes standardized two-phase training at 320x320 using torchvision augmentations, WeightedRandomSampler, and label-smoothed cross-entropy. "
        "Finally, Stage 5 evaluates all three tasks—6-class foliar, matched 4-class foliar, and 4-class UAV—using 2,000-sample bootstrap confidence intervals, "
        "paired exact McNemar tests, three-seed runs, and clean RTX 4050 inference profiling."
    ))

    # =========================================================================
    # SLIDE 6: MODEL ARCHITECTURES & TRAINING RECIPE
    # =========================================================================
    s6 = new_content_slide(
        prs, 6,
        "05 · Architectures & Optimization",
        "Model Architectures & Standardized Training Recipe",
        pill="Shared 15-Epoch Protocol",
    )

    add_picture_fit(s6, "fig_arch_clean.png", 0.55, 1.06, 8.20, 4.55, frame=True)

    # Compact architecture summary bar underneath diagram
    arch_strip = [
        ("ConvNeXt-Tiny", "27.82 M Params · 9.12 GFLOPs @320\nPure CNN (7×7 depthwise) · Local lesion bias", BLUE),
        ("Swin-Tiny", "27.52 M Params · 9.93 GFLOPs @320\nShifted-window ViT · Global mottling context", CRIMSON),
        ("MobileViT-v2", "4.39 M Params · 2.92 GFLOPs @320\nLinear separable attention · 2.3× less VRAM", TEAL),
    ]
    aw, ag = 2.63, 0.155
    for i, (aname, adesc, acol) in enumerate(arch_strip):
        add_card(
            s6, 0.55 + i * (aw + ag), 5.72, aw, 1.18,
            fill=SURFACE, border=BORDER, accent_color=acol, pad_y=0.08,
            paras=[
                {"text": aname, "size": 13.0, "bold": True, "color": acol, "space_after": 3, "line": 1.0},
                {"text": adesc, "size": 10.8, "color": INK, "line": 1.12},
            ],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    # Right column: Standardized Training Recipe Table
    add_text(
        s6, 8.95, 1.06, 3.83, 0.30,
        [{"text": "Standardized Optimization Hyperparameters", "size": 13.5, "bold": True, "color": NAVY}],
    )
    recipe_rows = [
        ["Parameter", "Configuration"],
        ["Pretraining", "ImageNet-1k (0 fallbacks); linear heads"],
        ["Cache / Size", "352 px JPEG cache → 320×320 input"],
        ["Train Aug.", "torchvision RRC (0.55–1.0), H/V flips, ±25°, jitter"],
        ["Eval Crop", "364 px short side → 320×320 centre crop (no TTA)"],
        ["Class Balance", "WeightedRandomSampler (inverse freq.)"],
        ["Loss Function", "Label-Smoothed CE (ε = 0.1)"],
        ["Optimizer", "AdamW (λ = 0.05), grad clip = 1.0, AMP FP16"],
        ["Batch / Epochs", "Batch 16 · 15 epochs (2 frozen + 13 cosine)"],
        ["Learning Rate", "Head 3e-3 · Backbone 3e-4 → η_min = 0"],
        ["Model Select", "Best validation Macro-F1 only; Seeds 42/43/44"],
    ]
    add_table(
        s6, recipe_rows,
        x=8.95, y=1.40, w=3.83, h=5.50,
        col_widths=[1.28, 2.55], size=10.5, header_size=11.0,
        left_cols=(0, 1),
    )

    set_notes(s6, (
        "SLIDE 6 — Model Architectures & Training Recipe\n"
        "We compare three structurally distinct ImageNet-1k pretrained backbones—all loaded cleanly with zero fallback errors and fitted with simple single nn.Linear task heads. "
        "ConvNeXt-Tiny (27.82 M parameters, 9.12 GFLOPs at 320x320) represents a modern pure CNN with 7x7 depthwise convolutions suited for fine necrotic pustules. "
        "Swin-Tiny (27.52 M parameters, 9.93 GFLOPs) uses shifted 7x7 self-attention windows to capture broader foliar context. "
        "MobileViT-v2 (4.39 M parameters, 2.92 GFLOPs) combines inverted residuals with O(N) linear separable self-attention for edge efficiency. "
        "Every run shares one standardized torchvision pipeline at 320x320: WeightedRandomSampler to counter the 5x class imbalance, label-smoothed cross-entropy (epsilon=0.1), "
        "AdamW (weight decay 0.05) with mixed precision, two backbone-frozen warm-up epochs at head LR 3e-3, followed by 13 unfrozen cosine annealing epochs at head LR 3e-3 and backbone LR 3e-4. "
        "Validation and test evaluations use a single 364->320 centre crop with zero test-time augmentation."
    ))

    # =========================================================================
    # SLIDE 7: SIX-CLASS FOLIAR RESULTS & CONFUSION ANALYSIS
    # =========================================================================
    s7 = new_content_slide(
        prs, 7,
        "06 · Six-Class Foliar Results",
        "Six-Class Foliar Results & Confusion Analysis",
        pill="Held-Out Leaf Test (n = 554)",
    )

    leaf6_table = [
        ["Model", "Acc (%)", "Macro-F1 (%)", "95% CI", "Val F1 (%)"],
        ["ConvNeXt-Tiny", "77.62", "75.85", "71.74–79.61", "75.88"],
        ["MobileViT-v2", "75.81", "74.15", "70.24–78.09", "75.19"],
        ["Swin-Tiny", "71.84", "71.13", "67.14–74.86", "74.49"],
    ]
    add_table(
        s7, leaf6_table,
        x=0.55, y=1.06, w=5.65, h=1.80,
        col_widths=[1.45, 0.85, 1.05, 1.35, 0.95], size=11.0, header_size=11.0,
        bold_rows=(1,), highlight_rows=(1,),
    )

    add_picture_fit(s7, "fig03_six_class_performance.png", 0.55, 2.98, 5.65, 3.74, frame=True)
    add_caption(s7, "Fig 3: Six-class accuracy & macro-F1 with 95% bootstrap CIs (overlapping).", 0.55, 6.74, 5.65, 9.5)

    add_picture_fit(s7, "fig05_confusion_six_class_normalised.png", 6.38, 1.06, 6.40, 2.52, frame=True)
    add_caption(s7, "Fig 5: Row-normalized confusion matrices (per-class recall) on n = 554 test leaves.", 6.38, 3.60, 6.40, 9.5)

    add_card(
        s7, 6.38, 3.94, 6.40, 2.98,
        title="Key Diagnostic Findings (Seed 42)",
        title_size=14.0, title_color=NAVY, fill=SURFACE, border=BORDER, accent_color=BLUE,
        paras=[
            {"runs": [
                {"text": "• Healthy Saturated (100% Recall): ", "bold": True, "color": TEAL, "size": 12.5},
                {"text": "All 3 models score 41/41 recall (100.0% F1 ConvNeXt & MobileViT; 98.8% Swin); zero healthy leaves falsely flagged diseased.", "size": 12.5},
            ], "space_after": 6},
            {"runs": [
                {"text": "• ConvNeXt-T Leads/Ties on 5/6 Classes: ", "bold": True, "color": BLUE, "size": 12.5},
                {"text": "Mosaic (88.3% F1), Rust (76.6% tied), Pest (74.1%), Septoria (56.4%); MobileViT-v2 edges Frog-eye (60.0% vs 59.7%, <1 image).", "size": 12.5},
            ], "space_after": 6},
            {"runs": [
                {"text": "• Necrotic-Spot Triad Confusion: ", "bold": True, "color": CRIMSON, "size": 12.5},
                {"text": "ConvNeXt misclassifies 12/53 Septoria → Rust (23%) and 5/34 Frog-eye → Septoria (15%); Swin misclassifies 17/169 Rust → Frog-eye.", "size": 12.5},
            ]},
        ],
    )

    set_notes(s7, (
        "SLIDE 7 — Six-Class Foliar Results & Confusion Analysis\n"
        "On the held-out 6-class foliar test fold (n = 554), ConvNeXt-Tiny leads Seed 42 with 77.62% accuracy and 75.85% macro-F1 (95% bootstrap CI 71.74–79.61%). "
        "MobileViT-v2 follows closely at 75.81% accuracy and 74.15% macro-F1 despite 6.3x fewer parameters, while Swin-Tiny reaches 71.84% accuracy and 71.13% macro-F1. "
        "Because the bootstrap intervals overlap, single-run differences reflect sample uncertainty rather than absolute architectural dominance. "
        "Looking at the row-normalized confusion matrices on the right, every model achieves 100% recall on healthy leaves (41/41). "
        "Mosaic virus (88.3% F1) separates cleanly due to distinct chlorotic mottling, whereas errors concentrate heavily in the necrotic-spot triad: "
        "ConvNeXt-Tiny predicts 12 of 53 Septoria leaves as Rust and 5 of 34 Frog-eye leaves as Septoria, while Swin-Tiny predicts 17 of 169 Rust leaves as Frog-eye."
    ))

    # =========================================================================
    # SLIDE 8: STATISTICAL RIGOR: MCNEMAR & 3-SEED VARIANCE
    # =========================================================================
    s8 = new_content_slide(
        prs, 8,
        "07 · Statistical Significance & Seed Variance",
        "Statistical Rigor: McNemar & 3-Seed Variance",
        pill="Bonferroni α = 0.0167",
    )

    add_picture_fit(s8, "fig11_mcnemar.png", 0.55, 1.06, 5.60, 3.66, frame=True)
    add_caption(s8, "Fig 11: Discordant test predictions & exact McNemar p-values (n = 554).", 0.55, 4.74, 5.60, 9.5)

    add_card(
        s8, 0.55, 5.06, 5.60, 1.88,
        title="Exact McNemar Conclusions (Bonferroni α = 0.05/3 = 0.0167)",
        title_size=13.0, title_color=NAVY, fill=TINT_BLUE, border=BORDER, accent_color=BLUE,
        pad_y=0.08,
        paras=[
            {"text": "• ConvNeXt-T vs Swin-T (61 vs 29): p = 0.0010 — ONLY pair surviving Bonferroni.", "size": 12.0, "space_after": 3},
            {"text": "• MobileViT-v2 vs Swin-T (58 vs 36): p = 0.0298 — nominal p < 0.05, fails Bonferroni.", "size": 12.0, "space_after": 3},
            {"text": "• ConvNeXt-T vs MobileViT-v2 (42 vs 32): p = 0.2954 — statistically indistinguishable.", "size": 12.0},
        ],
    )

    add_picture_fit(s8, "fig10_training_curves.png", 6.38, 1.06, 6.40, 2.91, frame=True)
    add_caption(s8, "Fig 10: Validation Macro-F1 across 15 epochs for (a) 6-class and (b) 4-class leaf runs.", 6.38, 3.99, 6.40, 9.5)

    seed_table = [
        ["Model (3 Seeds: 42, 43, 44)", "Mean Macro-F1", "SD", "Min–Max Range", "Seed 44 F1"],
        ["ConvNeXt-Tiny", "74.17%", "1.69", "72.47–75.85%", "74.18%"],
        ["MobileViT-v2", "73.12%", "2.07", "70.73–74.47%", "74.47% (#1)"],
        ["Swin-Tiny", "72.21%", "1.71", "71.13–74.18%", "74.18%"],
    ]
    add_table(
        s8, seed_table,
        x=6.38, y=4.32, w=6.40, h=1.68,
        col_widths=[2.15, 1.15, 0.70, 1.35, 1.05], size=10.8, header_size=10.8,
        highlight_rows=(2,),
    )

    add_card(
        s8, 6.38, 6.10, 6.40, 0.84,
        fill=TINT_TEAL, border=TEAL, pad_y=0.07,
        paras=[{
            "runs": [
                {"text": "Practical Parity Across Seeds: ", "bold": True, "color": NAVY, "size": 12.0},
                {"text": "Between-seed SD (1.69–2.07 pts) equals between-model gaps (1.96 pts), and MobileViT-v2 ranks #1 at Seed 44 (74.47%). Single-seed leaderboards are unstable.", "size": 12.0},
            ]
        }],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    set_notes(s8, (
        "SLIDE 8 — Statistical Rigor: McNemar & 3-Seed Variance\n"
        "To avoid over-interpreting single-run leaderboard gaps, we ran exact two-sided McNemar tests on per-image correctness and repeated six-class training across three random seeds (42, 43, and 44). "
        "Under Bonferroni correction (alpha = 0.05 / 3 = 0.0167), only ConvNeXt-Tiny versus Swin-Tiny is statistically significant (61 vs 29 discordant images, p = 0.0010). "
        "MobileViT-v2 versus Swin-Tiny (p = 0.0298) does not survive Bonferroni, and ConvNeXt-Tiny versus MobileViT-v2 (42 vs 32, p = 0.2954) is a statistical tie. "
        "Across three seeds, mean Macro-F1 spans just 1.96 points—74.17% for ConvNeXt-Tiny, 73.12% for MobileViT-v2, and 72.21% for Swin-Tiny—with standard deviations of 1.69 to 2.07 points. "
        "Crucially, at Seed 44 MobileViT-v2 ranks first at 74.47%, demonstrating practical parity across architectures on this 2,769-image leaf benchmark."
    ))

    # =========================================================================
    # SLIDE 9: COST OF OMITTING HARD CLASSES & MATCHED 4-CLASS COMPARISONS
    # =========================================================================
    s9 = new_content_slide(
        prs, 9,
        "08 · 4-Class vs 6-Class & UAV Benchmarks",
        "Cost of Omitting Hard Classes & Matched 4-Class Comparisons",
        pill="-13.61 pt Mean Penalty",
        title_size=22.0,
    )

    add_picture_fit(s9, "fig07_six_vs_four.png", 0.55, 1.04, 3.90, 2.82, frame=True)
    add_caption(s9, "Fig 7: 12.34–15.50 pt Macro-F1 penalty (mean 13.61).", 0.55, 3.92, 3.90, 9.5)

    add_picture_fit(s9, "fig08_four_class_vs_published.png", 4.60, 1.04, 4.62, 2.82, frame=True)
    add_caption(s9, "Fig 8: 4-class leaf accuracy vs. Mohanty et al. (87.08%).", 4.60, 3.92, 4.62, 9.5)

    add_card(
        s9, 9.38, 1.04, 3.40, 2.86,
        title="Key Protocol Insights",
        title_size=13.5, title_color=NAVY, fill=TINT_AMBER, border=BORDER, accent_color=AMBER,
        pad_y=0.09,
        paras=[
            {"text": "• 4-class models gain +12.34 to +15.50 F1 pts purely because Septoria & frog-eye are omitted.", "size": 11.8, "space_after": 5},
            {"text": "• Leaf-4 3-model ensemble hits 87.37% (408/467), +1 image above 87.08% (exact binomial p = 0.46).", "size": 11.8, "space_after": 5},
            {"text": "• UAV MobileViT-v2 hits 99.47% (3/567 errors), vs 99.30% (p = 0.44) & 99.15% (p = 0.29). UAV ensemble is 99.29% (4 errors).", "size": 11.8},
        ],
    )

    # Bottom two comparison tables side-by-side
    add_text(
        s9, 0.55, 4.30, 6.00, 0.26,
        [{"text": "Matched 4-Class Foliar Benchmark (n = 467 Test Images)", "size": 12.5, "bold": True, "color": NAVY}],
    )
    leaf4_table = [
        ["Model", "4-Cls Acc (%)", "4-Cls F1 (%)", "6-Cls F1 (%)", "Penalty (pts)"],
        ["ConvNeXt-Tiny", "86.94", "88.86", "75.85", "13.01"],
        ["Swin-Tiny", "84.37", "86.63", "71.13", "15.50"],
        ["MobileViT-v2", "84.15", "86.49", "74.15", "12.34"],
        ["3-Model Ensemble", "87.37", "89.20", "—", "vs 87.08% (p=0.46)"],
    ]
    add_table(
        s9, leaf4_table,
        x=0.55, y=4.60, w=6.00, h=2.30,
        col_widths=[1.48, 0.98, 0.98, 0.98, 1.58], size=10.5, header_size=10.5,
        bold_rows=(4,), highlight_rows=(4,),
    )

    add_text(
        s9, 6.78, 4.30, 6.00, 0.26,
        [{"text": "Four-Class Aerial UAV Canopy Benchmark (n = 567 Test Frames)", "size": 12.5, "bold": True, "color": TEAL}],
    )
    uav4_table = [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "Val F1 (%)", "Errors (n=567)"],
        ["MobileViT-v2", "99.47", "99.57", "99.39", "3 (0 healthy/rust)"],
        ["Swin-Tiny", "99.29", "99.43", "99.12", "4"],
        ["ConvNeXt-Tiny", "98.77", "99.00", "99.27", "7"],
        ["Published Ref.", "99.30 / 99.15", "—", "—", "p = 0.44 / 0.29"],
    ]
    add_table(
        s9, uav4_table,
        x=6.78, y=4.60, w=6.00, h=2.30,
        col_widths=[1.35, 1.15, 1.05, 0.95, 1.50], size=10.5, header_size=10.5,
        bold_rows=(1,), highlight_rows=(1,),
    )

    set_notes(s9, (
        "SLIDE 9 — Cost of Omitting Hard Classes & Matched 4-Class Comparisons\n"
        "Running our identical pipeline on the pruned 4-class foliar subset reveals why published leaf numbers look higher: removing Septoria and frog-eye jumps Macro-F1 by 12.34 to 15.50 points—an average penalty of 13.61 points when restoring all six classes. "
        "On the 4-class leaf fold (n = 467), ConvNeXt-Tiny reaches 86.94% accuracy and 88.86% Macro-F1, while a probability-average ensemble of our three models scores 87.37% (408/467), sitting one image above Mohanty et al.'s 87.08% (exact binomial p = 0.46) under a stricter cluster-grouped split. "
        "On the 4-class aerial UAV task (n = 567), MobileViT-v2 reaches 99.47% accuracy and 99.57% Macro-F1 with just 3 errors (100% recall on healthy and rust), slightly above Shinde & Attar's 99.30% (p = 0.44) and Nath et al.'s 99.15% (p = 0.29). "
        "Because 1–2 image margins are not statistically distinct at these test sizes, we report all literature leads transparently as point estimates."
    ))

    # =========================================================================
    # SLIDE 10: NATIVE 320x320 EDGE HARDWARE PROFILING
    # =========================================================================
    s10 = new_content_slide(
        prs, 10,
        "09 · Hardware Complexity, Latency & VRAM",
        "Native 320×320 Edge Hardware Profiling (RTX 4050)",
        pill="torch.inference_mode()",
    )

    add_picture_fit(s10, "fig14_resource_320.png", 0.55, 1.04, 8.20, 3.26, frame=True)
    add_caption(s10, "Fig 14: RTX 4050 Laptop GPU profiling (batch 1, 320×320, 30 warmup + 150 CUDA-event passes).", 0.55, 4.38, 8.20, 9.5)

    add_card(
        s10, 8.92, 1.04, 3.86, 3.36,
        title="The Parameter–Latency Paradox",
        title_size=14.0, title_color=NAVY, fill=TINT_BLUE, border=BORDER, accent_color=CRIMSON,
        pad_y=0.09,
        paras=[
            {"runs": [
                {"text": "• ConvNeXt-T Fastest (6.30 ms FP16): ", "bold": True, "color": BLUE, "size": 12.2},
                {"text": "Dense 7×7 & 1×1 convolutions saturate GPU tensor cores (>150 FPS) despite 27.82 M params / 9.12 GFLOPs.", "size": 12.2},
            ], "space_after": 6},
            {"runs": [
                {"text": "• MobileViT-v2 Bandwidth-Bound (11.05 ms): ", "bold": True, "color": CRIMSON, "size": 12.2},
                {"text": "6.3× fewer params (4.39 M) and 3.1× fewer FLOPs (2.92 G), yet separable attention kernels face memory-bandwidth overhead at batch 1.", "size": 12.2},
            ], "space_after": 6},
            {"runs": [
                {"text": "• 2.3× VRAM Reduction (60.7 MB): ", "bold": True, "color": TEAL, "size": 12.2},
                {"text": "MobileViT-v2 halves memory vs ConvNeXt (140.7 MB) & Swin (146.8 MB).", "size": 12.2},
            ]},
        ],
    )

    hw_table = [
        ["Model", "Params (M)", "GFLOPs @224", "GFLOPs @320", "FP32 Latency (ms)", "FP16 Latency (ms)", "Peak VRAM (MB)"],
        ["ConvNeXt-Tiny", "27.82", "4.47", "9.12", "6.92 ± 1.47 (P50 6.32)", "6.30 ± 0.83 (P50 5.95)", "140.7"],
        ["Swin-Tiny", "27.52", "4.50", "9.93", "14.53 ± 1.09 (P50 14.12)", "18.25 ± 4.59 (P50 16.05)", "146.8"],
        ["MobileViT-v2", "4.39", "1.46", "2.92", "11.16 ± 1.52 (P50 10.79)", "11.05 ± 0.36 (P50 10.93)", "60.7"],
    ]
    add_table(
        s10, hw_table,
        x=0.55, y=4.78, w=12.23, h=1.80,
        col_widths=[1.55, 1.15, 1.25, 1.25, 2.75, 2.75, 1.53], size=11.0, header_size=11.0,
        bold_rows=(1, 3), highlight_rows=(3,),
    )
    add_text(
        s10, 0.55, 6.66, 12.23, 0.26,
        [{"text": "Measured on NVIDIA GeForce RTX 4050 Laptop GPU (6 GB, sm_89) with isolated thop copies; supersedes earlier autograd-polluted notebook timings.",
          "size": 10.0, "italic": True, "color": MUTED}],
    )

    set_notes(s10, (
        "SLIDE 10 — Native 320x320 Edge Hardware Profiling\n"
        "A key methodological lesson in our project was fixing an earlier autograd-polluted timing routine and profiling cleanly under strict torch.inference_mode() at native 320x320 resolution on an RTX 4050 GPU. "
        "At 320x320, computation scales roughly 2x over 224x224: ConvNeXt-Tiny requires 9.12 GFLOPs, Swin-Tiny 9.93 GFLOPs, and MobileViT-v2 just 2.92 GFLOPs. "
        "Surprisingly, fewer parameters and FLOPs do not translate to faster GPU batch-1 latency: ConvNeXt-Tiny is fastest at 6.30 +/- 0.83 ms in FP16 (6.92 ms FP32, over 150 FPS) because dense convolutions saturate tensor cores cleanly. "
        "MobileViT-v2 runs at 11.05 +/- 0.36 ms in FP16 because fragmented separable-attention kernels are memory-bandwidth bound at batch size 1, while Swin-Tiny reaches 18.25 ms in FP16. "
        "However, MobileViT-v2 slashes peak VRAM by 2.3x—to just 60.7 MB versus 140.7 MB for ConvNeXt and 146.8 MB for Swin—making it ideal for memory-constrained edge devices."
    ))

    # =========================================================================
    # SLIDE 11: ERROR GALLERY & WEB DIAGNOSIS PROTOTYPE
    # =========================================================================
    s11 = new_content_slide(
        prs, 11,
        "10 · Failure Modes & Deployment Prototype",
        "Error Gallery & Live Web Diagnosis Prototype",
        pill="Qualitative Audit + UI",
    )

    add_picture_fit(s11, "fig12_error_gallery.png", 0.55, 1.04, 4.18, 4.92, frame=True)
    add_caption(s11, "Fig 12: Top-9 confident ConvNeXt-T errors (4 Pest→Mosaic, 1 Pest→Rust, 3 Rust→Pest/Frog-eye, 1 Septoria→Rust).", 0.55, 6.02, 4.18, 9.0)

    add_picture_fit(s11, "fig_app_ui.png", 4.92, 1.04, 7.86, 2.66, frame=True)
    add_caption(s11, "Fig_app_ui: Live PyTorch web diagnosis interface showing (a) Source Photo probabilities & (b) Lesion Attention Map overlay.", 4.92, 3.74, 7.86, 9.5)

    add_card(
        s11, 4.92, 4.08, 3.82, 2.86,
        title="Why Confident Errors Happen",
        title_size=13.5, title_color=CRIMSON, fill=TINT_RED, border=BORDER, accent_color=CRIMSON,
        pad_y=0.09,
        paras=[
            {"text": "• Pest vs Mosaic (4/9): Chewing halos trigger yellow chlorosis resembling viral mottling (p = 0.93–0.97).", "size": 11.4, "space_after": 5, "line": 1.1},
            {"text": "• Necrotic Overlap (5/9): Coalescing Rust pustules mimic Frog-eye/Septoria rings (p = 0.93–0.96).", "size": 11.4, "space_after": 5, "line": 1.1},
            {"text": "• Zero Healthy Errors: Model is never confidently wrong on healthy foliage.", "size": 11.4, "line": 1.1},
        ],
    )
    add_card(
        s11, 8.96, 4.08, 3.82, 2.86,
        title="Live Web Diagnosis Studio",
        title_size=13.5, title_color=TEAL, fill=TINT_TEAL, border=BORDER, accent_color=TEAL,
        pad_y=0.09,
        paras=[
            {"text": "• Multi-Backbone Serving: Loads saved leaf6 ConvNeXt-T, MobileViT-v2, and uav4 checkpoints via website/server.py.", "size": 11.4, "space_after": 5, "line": 1.1},
            {"text": "• Visual Saliency & Advice: Generates Class Activation / Lesion Attention overlays plus pathogen-specific agronomic guidance.", "size": 11.4, "space_after": 5, "line": 1.1},
            {"text": "• End-to-End Scope: Browser latency includes upload & heatmap rendering (distinct from Table 10 GPU batch-1 timings).", "size": 11.4, "line": 1.1},
        ],
    )

    set_notes(s11, (
        "SLIDE 11 — Error Gallery & Web Diagnosis Prototype\n"
        "On the left, inspecting the nine highest-confidence errors made by ConvNeXt-Tiny confirms that residual errors stem from genuine phenotypic mimicry rather than training collapse. "
        "Four pest-attack leaves are predicted as Mosaic virus (p = 0.93–0.97) because insect feeding triggers yellowing around torn tissue; one pest image is predicted as Rust; "
        "three Rust images are misclassified as Pest attack or Frog-eye; and one Septoria image is predicted as Rust. Notably, healthy leaves never appear in high-confidence errors. "
        "On the right, we connect our trained checkpoints to a local PyTorch web prototype (website/server.py). Users can switch among ConvNeXt-Tiny, MobileViT-v2, and UAV MobileViT-v2, "
        "inspect calibrated class probability bars alongside a Lesion Attention Map overlay (CAM in the GPU server / saliency fallback offline), and review pathology-specific treatment guidance."
    ))

    # =========================================================================
    # SLIDE 12: CONCLUSION, SCOPE LIMITS & FUTURE WORK
    # =========================================================================
    s12 = new_content_slide(
        prs, 12,
        "11 · Synthesis & Roadmap",
        "Conclusion, Scope Limitations & Future Work",
        pill="Reproducible Benchmark",
    )

    add_card(
        s12, 0.55, 1.06, 3.94, 4.72,
        title="Key Conclusions",
        title_size=15.0, title_color=NAVY, fill=TINT_BLUE, border=BORDER, accent_color=NAVY,
        paras=[
            {"text": "• 6-Class Reality: ConvNeXt-T achieves 77.62% acc / 75.85% F1 (Seed 42), but 3-seed means (74.17 / 73.12 / 72.21%) show practical parity with MobileViT-v2 winning Seed 44 (74.47%).", "size": 12.2, "space_after": 7},
            {"text": "• Pruning Cost: Restoring Septoria & frog-eye incurs a 12.34–15.50 pt (13.61 mean) Macro-F1 drop.", "size": 12.2, "space_after": 7},
            {"text": "• Matched Baselines: 4-class leaf ensemble (87.37%, p=0.46) & UAV MobileViT-v2 (99.47%, 3/567 errors, p=0.44/0.29) match prior art on stricter splits.", "size": 12.2, "space_after": 7},
            {"text": "• Hardware Trade-off: ConvNeXt-T is fastest (6.30 ms FP16); MobileViT-v2 cuts peak VRAM 2.3× (60.7 MB, 2.92 GFLOPs).", "size": 12.2},
        ],
    )

    add_card(
        s12, 4.70, 1.06, 3.94, 4.72,
        title="Scope & Limitations",
        title_size=15.0, title_color=CRIMSON, fill=TINT_RED, border=BORDER, accent_color=CRIMSON,
        paras=[
            {"text": "• Single Region & Dataset: All 5,604 images originate from Maharashtra (Mendeley V1) with no external multi-state test set.", "size": 12.2, "space_after": 7},
            {"text": "• Fixed Partition & Budget: Fixed 60/20/20 split; only 6-class runs repeated across 3 seeds; 15-epoch budget without hyper-tuning or TTA.", "size": 12.2, "space_after": 7},
            {"text": "• Small Minority Supports: Test fold holds only 34 frog-eye & 53 Septoria samples; 169 vs 222 local frog-eye shortfall (-53).", "size": 12.2, "space_after": 7},
            {"text": "• Image-Level Labels Only: No pixel lesion masks or disease severity scores to break necrotic spot ambiguity.", "size": 12.2},
        ],
    )

    add_card(
        s12, 8.85, 1.06, 3.93, 4.72,
        title="Future Work",
        title_size=15.0, title_color=TEAL, fill=TINT_TEAL, border=BORDER, accent_color=TEAL,
        paras=[
            {"text": "• Multi-Region & 5-Fold CV: Expand evaluation to full 5-fold CV across all tasks and external geographic cohorts.", "size": 12.2, "space_after": 8},
            {"text": "• Lesion Masks & Severity Grading: Annotate pixel-level lesions to disambiguate rust, Septoria, and frog-eye and estimate infection severity.", "size": 12.2, "space_after": 8},
            {"text": "• Multi-Spectral Sensing: Combine RGB with calibrated NIR / temporal revisit frames beyond static visual spots.", "size": 12.2, "space_after": 8},
            {"text": "• On-Device INT8 Deployment: Quantize and benchmark MobileViT-v2 & ConvNeXt-T directly on smartphones and UAV edge NPUs.", "size": 12.2},
        ],
    )

    add_card(
        s12, 0.55, 5.92, 12.23, 1.00,
        fill=SURFACE, border=NAVY, accent_color=NAVY, pad_y=0.08,
        paras=[{
            "runs": [
                {"text": "Data & Code Availability (D:\\MHsoy2\\): ", "bold": True, "color": NAVY, "size": 12.5},
                {"text": "Mendeley Data V1 (DOI: 10.17632/hkbgh5s3b7.1, CC BY 4.0). Modular src/ pipeline (prepare_data, models, train, evaluate, profile_hardware, plot_figures), frozen splits.csv, prediction .npz files, checkpoints, & manifest (Python 3.13.16, PyTorch 2.14.1+cu130, timm 1.0.30, RTX 4050).", "size": 12.0, "color": INK},
            ]
        }],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    set_notes(s12, (
        "SLIDE 12 — Conclusion, Scope Limitations & Future Work\n"
        "In summary, on a SHA-256 deduplicated and group-stratified split of MH-SoyaHealthVision, ConvNeXt-Tiny leads Seed 42 on the six-class foliar benchmark (77.62% accuracy, 75.85% Macro-F1), "
        "yet three-seed averages span 72.21% to 74.17% with MobileViT-v2 winning Seed 44—showing practical parity within run-to-run noise. "
        "Restoring Septoria and frog-eye imposes a 13.61-point mean Macro-F1 penalty relative to four-class models, proving four-class numbers cannot substitute for complete foliar triage. "
        "Matched four-class leaf (87.37%) and UAV (99.47%) runs match published baselines within one to two images on stricter leakage-free splits, and RTX 4050 profiling shows ConvNeXt-Tiny runs fastest (6.30 ms FP16) while MobileViT-v2 uses 2.3x less VRAM (60.7 MB). "
        "We remain transparent about scope limits—single Indian region, fixed split, 15-epoch budget, and the 53-image frog-eye archive shortfall—and propose full 5-fold cross-validation, multi-region sampling, pixel lesion masks for severity grading, and INT8 on-device deployment as our next steps. Thank you."
    ))

    # Core document metadata
    prs.core_properties.title = "Soybean Leaf Disease Classification"
    prs.core_properties.subject = "MH-SoyaHealthVision Final Defense Presentation"
    prs.core_properties.comments = (
        "Synced strictly with D:\\MHsoy2\\paper\\main.tex, runs\\edge_cost_clean.csv, "
        "runs\\benchmark_uav4.csv, runs\\report.json, and D:\\MHsoy2\\paper\\figures\\."
    )

    prs.save(str(OUT_PPT))
    print(f"Saved {OUT_PPT} with {len(prs.slides)} slides.")


if __name__ == "__main__":
    build_presentation()
