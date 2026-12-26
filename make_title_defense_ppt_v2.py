# -*- coding: utf-8 -*-
"""
Build the B.Tech Title Defense deck from the university template.

Content is taken from D:\\MHsoy2\\paper\\main.tex and its generated numbers.
The template's master, layouts, colours, fonts, title-slide identities and
footer are kept; only slide content is populated.  Content slides are created
from the template's own 'Title and Content' layout.
"""
from copy import deepcopy
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.opc.packuri import PackURI
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "Title Defense PPT format (minor) (1).pptx"
DST = ROOT / "MHsoy2_Title_Defense_v2.pptx"
FIG = ROOT / "paper" / "figures"

NAVY = RGBColor(0x00, 0x2A, 0x7E)
TITLE_BLUE = RGBColor(0x33, 0x33, 0xCC)
RED = RGBColor(0xEE, 0x00, 0x00)
BLACK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x40, 0x40, 0x40)
MIDGREY = RGBColor(0x7F, 0x7F, 0x7F)
LIGHT = RGBColor(0xEA, 0xF0, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE_RED = RGBColor(0xFD, 0xEC, 0xEC)

FONT = "Calibri"
_next_id = [5000]


def _uid():
    _next_id[0] += 1
    return str(_next_id[0])


def add_footer(slide, footer_el):
    el = deepcopy(footer_el)
    for c in el.iter(qn("p:cNvPr")):
        c.set("id", _uid())
    slide.shapes._spTree.append(el)


def add_text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0, 0, 0, 0)):
    """paras: list of dicts with text/size/bold/italic/color/align/space_before/line."""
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
        p.line_spacing = spec.get("line", 1.0)
        p.space_before = Pt(spec.get("space_before", 0))
        p.space_after = Pt(spec.get("space_after", 0))
        r = p.add_run()
        r.text = spec["text"]
        r.font.name = FONT
        r.font.size = Pt(spec.get("size", 18))
        r.font.bold = spec.get("bold", False)
        r.font.italic = spec.get("italic", False)
        r.font.color.rgb = spec.get("color", BLACK)
    return tb


def add_picture_fit(slide, path, x, y, max_w, max_h):
    im = Image.open(path)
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


def add_table(slide, data, x, y, w, h, col_widths=None, size=14,
              bold_rows=(), first_col_bold=True, row_height=None,
              header_size=None):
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
            cell.margin_left = Inches(0.06)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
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
                p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
                p.line_spacing = 0.95
                for r in p.runs:
                    r.font.name = FONT
                    r.font.size = Pt(header_size if header and header_size else size)
                    r.font.bold = bold
                    r.font.color.rgb = color
    return tbl


def style_content_title(slide):
    for p in slide.shapes.title.text_frame.paragraphs:
        for r in p.runs:
            r.font.name = FONT
            r.font.size = Pt(32)
            r.font.bold = True
            r.font.color.rgb = NAVY


def content_slide(title, items, size=24, line=1.15, space_before=6,
                  left=0.81, top=1.28, width=12.26, height=5.45):
    s = prs.slides.add_slide(content_layout)
    s.shapes.title.text = title
    style_content_title(s)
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
    return s


def blank_slide(title):
    s = prs.slides.add_slide(content_layout)
    s.shapes.title.text = title
    style_content_title(s)
    s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
    add_footer(s, footer_el)
    return s


def caption(slide, text, x, y, w, size=11):
    add_text(slide, x, y, w, 0.30,
             [{"text": text, "size": size, "color": MIDGREY, "align": PP_ALIGN.CENTER}])


# --------------------------------------------------------------------------
prs = Presentation(str(SRC))
content_layout = next(l for l in prs.slide_layouts if l.name == "Title and Content")
title_slide = prs.slides[0]
ref_slide = prs.slides[6]
thanks_slide = prs.slides[7]

footer_el = None
for sh in prs.slides[1].shapes:
    if sh.has_text_frame and "202327528" in sh.text_frame.text:
        footer_el = deepcopy(sh._element)
        break
assert footer_el is not None

title_id = title_slide.slide_id
ref_id = ref_slide.slide_id
thanks_id = thanks_slide.slide_id

# --- Title slide: paper title, subtitle, identities unchanged ---------------
for sh in title_slide.shapes:
    if sh.name == "Text Box 1" and sh.has_text_frame:
        tf = sh.text_frame
        p0 = tf.paragraphs[0]
        p0.alignment = PP_ALIGN.CENTER
        p0.line_spacing = 0.95
        for r in list(p0.runs):
            r._r.getparent().remove(r._r)
        r = p0.add_run()
        r.text = "Six-Class Leaf and Four-Class UAV Soybean Disease Classification"
        r.font.size = Pt(26)
        r.font.bold = True
        r.font.color.rgb = TITLE_BLUE

        p1 = tf.paragraphs[1]
        p1.alignment = PP_ALIGN.CENTER
        p1.line_spacing = 1.0
        p1.space_before = Pt(3)
        for r in list(p1.runs):
            r._r.getparent().remove(r._r)
        r = p1.add_run()
        r.text = "A benchmark of ConvNeXt, Swin and MobileViT on MH-SoyaHealthVision"
        r.font.name = FONT
        r.font.size = Pt(15)
        r.font.italic = True
        r.font.color.rgb = GREY

# Ensure student detail boxes on title slide fit within slide margins
for sh in title_slide.shapes:
    if sh.left.inches + sh.width.inches > 13.25:
        sh.width = Inches(max(1.0, 13.20 - sh.left.inches))

# --- Delete template body slides 2-6, keep title / reference / thank-you ----
sldIdLst = prs.slides._sldIdLst
ids = list(sldIdLst)
for idx in range(5, 0, -1):
    el = ids[idx]
    rId = el.get(qn("r:id"))
    prs.part.drop_rel(rId)
    sldIdLst.remove(el)

# Give the two retained slides partnames that cannot collide with the
# sequential names assigned to the new content slides.
ref_slide.part.partname = PackURI("/ppt/slides/slide100.xml")
thanks_slide.part.partname = PackURI("/ppt/slides/slide101.xml")

# ==========================================================================
# 2. PROBLEM STATEMENT
# ==========================================================================
content_slide(
    "PROBLEM STATEMENT",
    [
        "Soybean is a major oilseed crop; Maharashtra alone grows it on about 3.8 million hectares, and foliar disease plus pest attack cut yield.",
        "Rust, Septoria brown spot and frog-eye leaf spot form similar necrotic lesions, so damage is often noticed only after it spreads.",
        "Manual scouting is slow, observer-dependent and hard to repeat; UAV and smartphone imagery is cheaper but cluttered by soil, weeds, shadows and highlights.",
        "MH-SoyaHealthVision provides six leaf and four UAV conditions, but follow-up leaf work keeps only four classes \u2014 dropping the two hardest.",
        "The headline 99.30% and 99.15% scores are UAV results; they cannot be compared with leaf-image scores.",
        "Missing: one leakage-controlled six-class protocol, a matched four-class baseline, and a UAV benchmark on the same footing.",
    ],
    size=19.0, line=1.10, space_before=8,
)

# ==========================================================================
# 3. RELATED WORK
# ==========================================================================
content_slide(
    "RELATED WORK",
    [
        ("Handcrafted features \u2192 CNN:", " PlantVillage enabled large supervised training; CNN pipelines neared perfection on lab imagery but dropped sharply on field photographs."),
        ("Transfer learning:", " ImageNet fine-tuning became standard; dataset size and variety mattered more than architecture, and PlantDoc made evaluation more realistic."),
        ("Lightweight models:", " MobileNetV2/V3, EfficientNet and MobileViT made smartphone deployment plausible; parameters and FLOPs are size descriptors, not latency."),
        ("Transformers and modern CNNs:", " Swin uses shifted local windows; ConvNeXt modernises the CNN; ConvNeXt V2 and MobileViT-v2 add stronger pre-training and linear attention."),
        ("On this dataset:", " MaxViT + ConvNeXt reaches 87.08% on four-class leaf; SPGT-ConvTransformer reaches 99.30% and ResNet-50 99.15% on four-class UAV."),
        ("Gap:", " no six-class leaf result, no stated duplicate-aware split, and no paired comparison under one protocol."),
    ],
    size=18.0, line=1.07, space_before=9,
)

# ==========================================================================
# 4. PRIOR RESULTS AND GAP
# ==========================================================================
s = blank_slide("PRIOR RESULTS AND THE GAP")
add_table(
    s,
    [
        ["Study", "Imagery", "Classes", "Model", "Reported"],
        ["Shinde & Attar (2025)", "leaf + UAV", "6 / 4", "Dataset descriptor", "\u2014"],
        ["Mohanty et al. (2026)", "leaf + UAV", "4", "MaxViT + ConvNeXt ensemble", "87.08% (leaf)"],
        ["Shinde & Attar (2026)", "UAV", "4", "SPGT-ConvTransformer", "99.30%"],
        ["Nath et al. (2026)", "UAV", "4", "ResNet-50", "99.15%*"],
        ["This work", "leaf + UAV", "6 / 4", "ConvNeXt-T, Swin-T, MobileViT-v2", "87.37% leaf; 99.47% UAV"],
    ],
    x=0.60, y=1.48, w=12.15, h=4.00,
    col_widths=[2.55, 1.15, 0.85, 3.05, 4.55],
    size=11.5, header_size=12, row_height=0.64, bold_rows=(5,),
)
add_text(
    s, 0.60, 5.62, 12.15, 0.45,
    [{"text": "*Reported on an augmented training set; the accessible record does not state the split recipe or duplicate handling.",
      "size": 11, "italic": True, "color": MIDGREY}],
)
add_text(
    s, 0.60, 6.10, 12.15, 0.65,
    [
        {"text": "No prior study reports a six-class leaf result, and none states that its split is duplicate-aware.", "size": 15, "bold": True, "color": NAVY},
        {"text": "This work fills the first gap and states the split protocol explicitly; published margins are treated as point estimates.", "size": 14, "space_before": 3},
    ],
)

# ==========================================================================
# 5. OBJECTIVES AND CONTRIBUTIONS
# ==========================================================================
content_slide(
    "OBJECTIVES AND CONTRIBUTIONS",
    [
        ("1. Six-class benchmark:", " all 2,769 leaf images, exact-duplicate removal, fixed three-way split, every metric on the held-out fold."),
        ("2. Matched four-class rerun:", " same pipeline and split, giving a within-study four- versus six-class comparison."),
        ("3. UAV benchmark:", " four-class aerial component under the same protocol, aligned with the published 99.30% and 99.15%."),
        ("4. Statistical rigour:", " percentile bootstrap intervals, exact McNemar tests and three training seeds."),
        ("5. Honest resource reporting:", " parameters and FLOPs only; no latency claim because the timing routine tracked autograd."),
    ],
    size=19.5, line=1.12, space_before=10,
)

# ==========================================================================
# 6. DATASET AND CLASSES
# ==========================================================================
s = content_slide(
    "DATASET AND CLASSES",
    [
        "MH-SoyaHealthVision V1 (Mendeley, DOI 10.17632/hkbgh5s3b7.1): ground-level leaf photos plus UAV frames from Maharashtra; CC BY 4.0.",
        "The components are not merged: six leaf classes and four UAV classes are benchmarked separately.",
        "Leaf: 2,782 downloaded \u2192 2,769 after exact-duplicate removal; 169\u2013845 images per class.",
        "UAV: 2,842 downloaded \u2192 2,835; 277\u20131,000 images per class.",
        "Frog-eye has 169 local images vs 222 reported \u2014 a 53-image discrepancy in the downloaded V1 leaf subset, not verified archive-wide.",
    ],
    size=18.0, line=1.07, space_before=8,
    left=0.81, top=1.30, width=6.95, height=5.35,
)
add_table(
    s,
    [
        ["Class", "Images", "Test"],
        ["Healthy", "204", "41"],
        ["Mosaic virus", "706", "141"],
        ["Rust", "845", "169"],
        ["Septoria brown spot", "268", "53"],
        ["Frog-eye leaf spot", "169", "34"],
        ["Pest attack", "577", "116"],
        ["Total", "2,769", "554"],
    ],
    x=8.05, y=1.50, w=4.55, h=3.70,
    col_widths=[2.20, 1.10, 1.25], size=12.0,
    bold_rows=(7,), row_height=0.42,
)
caption(s, "Six-class leaf subset after exact-duplicate removal", 8.05, 5.35, 4.55, 10.5)
add_text(
    s, 8.05, 5.75, 4.55, 0.55,
    [{"text": "UAV (images): healthy 277, mosaic 772, pest 786, rust 1,000.",
      "size": 11.5, "italic": True, "color": GREY}],
)

# ==========================================================================
# 7. CLASS EXAMPLES
# ==========================================================================
s = blank_slide("WHAT THE SIX CLASSES LOOK LIKE")
add_picture_fit(s, FIG / "fig13_class_examples.png", 0.80, 1.38, 11.80, 5.00)
caption(s, "Three training images per class; rust, Septoria and frog-eye share necrotic lesions, while mosaic shows mottling and pest attack shows feeding damage.",
        0.80, 6.48, 11.80, 10.5)

# ==========================================================================
# 8. DATA INTEGRITY AND SPLITS
# ==========================================================================
s = content_slide(
    "DATA INTEGRITY AND SPLITS",
    [
        "Every image opened and verified; none unreadable.",
        "SHA-256 removed 13 byte-identical leaf images and 7 UAV images.",
        "64-bit dHash (Hamming \u2264 4): all 2,769 leaf images are singletons \u2014 no near-duplicate leakage in the leaf subset.",
        "UAV: 71 near-duplicate groups (192 images); whole groups stay in one fold.",
        "Stratified group 5-fold: fold 0 test (554), fold 1 validation (554), folds 2\u20134 train (1,661).",
        "One fixed split for every model; the test fold never influenced training or checkpoint selection.",
    ],
    size=17.5, line=1.05, space_before=6,
    left=0.81, top=1.30, width=6.70, height=5.35,
)
add_picture_fit(s, FIG / "fig02_split_composition.png", 7.70, 1.55, 5.15, 3.55)
caption(s, "Train / validation / test composition, six leaf classes", 7.70, 5.32, 5.15, 10.5)

# ==========================================================================
# 9. PREPROCESSING
# ==========================================================================
content_slide(
    "PREPROCESSING",
    [
        ("Cache:", " decode once, short side 352 px, JPEG quality 92 \u2014 this reduces I/O and does not cap resolution."),
        ("Train:", " random-resized crop to 320\u00d7320, scale 0.55\u20131.0, aspect ratio 0.8\u20131.25."),
        ("Augment:", " horizontal and vertical flips, rotation up to \u00b125\u00b0, colour jitter (brightness/contrast/saturation 0.3, hue 0.05)."),
        ("Evaluate:", " short side 364 px [int(320\u00d71.14)], then a 320\u00d7320 centre crop."),
        ("No TTA:", " every reported score is single-view, so multi-view voting does not inflate the result."),
    ],
    size=20.5, line=1.12, space_before=12,
)

# ==========================================================================
# 10. ARCHITECTURES
# ==========================================================================
s = blank_slide("ARCHITECTURES")
cards = [
    ("ConvNeXt-Tiny", "27.82 M parameters",
     "Pure CNN: 7\u00d77 depthwise convolutions, inverted bottlenecks, LayerNorm. Natural baseline for lesion texture."),
    ("Swin-Tiny", "27.52 M parameters",
     "Hierarchical transformer: local self-attention windows, shifted between blocks. Natural baseline for whole-leaf patterns such as mottling."),
    ("MobileViT-v2", "4.39 M parameters",
     "Depthwise-separable convolutions plus linear separable self-attention. Compact candidate for mobile use."),
]
for i, (name, params, body) in enumerate(cards):
    x = 0.85 + i * 3.95
    add_text(
        s, x, 1.55, 3.65, 3.25,
        [
            {"text": name, "size": 22, "bold": True, "color": NAVY},
            {"text": params, "size": 13, "bold": True, "color": GREY, "space_before": 2},
            {"text": body, "size": 15, "space_before": 10, "line": 1.08},
        ],
    )
add_text(
    s, 0.85, 4.95, 11.70, 1.55,
    [
        {"text": "All models start from ImageNet-1k weights: torchvision ConvNeXt_Tiny / Swin_T and timm mobilevitv2_100. Heads are replaced with 6- or 4-way linear layers.",
         "size": 13.5, "line": 1.05},
        {"text": "The code falls back to random initialisation if weight loading fails; resolved weights and hashes are not recorded, so the exact initialisation cannot be verified. The two large models have almost equal capacity.",
         "size": 12.5, "italic": True, "color": GREY, "space_before": 6, "line": 1.05},
    ],
)

# ==========================================================================
# 11. TRAINING PROTOCOL
# ==========================================================================
s = content_slide(
    "TRAINING PROTOCOL",
    [
        "All nine primary runs (3 architectures \u00d7 3 tasks) used one recipe.",
        "15 epochs, batch 16, AdamW (weight decay 0.05), label smoothing 0.1, gradient clipping 1.0, mixed precision.",
        "Two head-only warm-up epochs at 3\u00d710\u207b\u00b3; then head 3\u00d710\u207b\u00b3 and backbone 3\u00d710\u207b\u2074 with cosine decay to zero over 13 epochs.",
        "A weighted random sampler draws each class with probability proportional to inverse frequency.",
        "Only the best validation macro-F1 checkpoint is evaluated on the test fold.",
        "One 6 GB RTX 4050 Laptop GPU; 7.5\u201310.3 min per six-class model.",
    ],
    size=18.5, line=1.08, space_before=8,
    top=1.30, height=4.55,
)
# schedule bar
bar_y, bar_h = 5.98, 0.46
warm = 11.90 * (2 / 15)
add_text(s, 0.90, 5.62, 8.0, 0.28,
         [{"text": "15-epoch schedule", "size": 11.5, "bold": True, "color": GREY}])
for x, w, fill, label, color in [
    (0.90, warm, LIGHT, "warm-up 2 epochs \u00b7 head 3e-3", NAVY),
    (0.90 + warm, 11.90 - warm, NAVY, "end-to-end 13 epochs \u00b7 cosine: head 3e-3 / backbone 3e-4 \u2192 0", WHITE),
]:
    shp = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(bar_y), Inches(w), Inches(bar_h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = label
    r.font.name = FONT
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = color

# ==========================================================================
# 12. METRICS AND STATISTICAL TESTS
# ==========================================================================
content_slide(
    "METRICS AND STATISTICAL TESTS",
    [
        "Macro-F1 is primary: each class contributes equally although class sizes differ fivefold. Accuracy is reported for comparability with prior work.",
        "Percentile bootstrap over test images, 2,000 resamples and a fixed seed \u2014 an interval for each score, not for a difference.",
        "Exact McNemar on per-image correctness compares overall accuracy; it does not test macro-F1.",
        "Three pairwise tests, Bonferroni \u03b1 = 0.05/3 = 0.0167.",
        "No ANOVA or paired t-tests across folds: fold scores share training data and are not independent samples.",
        "Only the six-class runs were repeated over seeds 42/43/44; four-class and UAV are single-seed.",
    ],
    size=18.0, line=1.07, space_before=9,
)

# ==========================================================================
# 13. RESULTS AT A GLANCE
# ==========================================================================
s = blank_slide("RESULTS AT A GLANCE")
cards = [
    ("77.62%", "Six-class leaf accuracy", "ConvNeXt-Tiny \u00b7 75.85 macro-F1"),
    ("87.37%", "Four-class leaf ensemble", "+0.29 pt vs published 87.08% \u00b7 one image"),
    ("99.47%", "Four-class UAV accuracy", "MobileViT-v2 \u00b7 3 errors / 567"),
    ("4.39 M", "MobileViT-v2 parameters", "1.46 GFLOPs at 224 px \u00b7 no latency claim"),
]
for i, (big, label, detail) in enumerate(cards):
    x = 0.90 + (i % 2) * 6.00
    y = 1.55 + (i // 2) * 2.10
    add_text(
        s, x, y, 5.35, 1.85,
        [
            {"text": big, "size": 44, "bold": True, "color": NAVY, "line": 0.95},
            {"text": label, "size": 17, "bold": True, "color": BLACK, "space_before": 4},
            {"text": detail, "size": 13, "color": GREY, "space_before": 2},
        ],
    )
add_text(
    s, 0.90, 6.15, 11.55, 0.50,
    [{"text": "All margins over published scores are one or two test images and are reported as point estimates, not significant improvements (p = 0.46, 0.44, 0.29).",
      "size": 12, "italic": True, "color": MIDGREY, "line": 1.0}],
)

# ==========================================================================
# 14. SIX-CLASS BENCHMARK
# ==========================================================================
s = blank_slide("SIX-CLASS BENCHMARK")
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "95% CI", "Val. F1 (%)"],
        ["ConvNeXt-T", "77.62", "75.85", "71.74\u201379.61", "75.88"],
        ["Swin-T", "71.84", "71.13", "67.14\u201374.86", "74.49"],
        ["MobileViT-v2", "75.81", "74.15", "70.24\u201378.09", "75.19"],
    ],
    x=0.80, y=1.55, w=6.90, h=2.00,
    col_widths=[1.55, 1.20, 1.25, 1.55, 1.35], size=11.5, header_size=11.5,
    row_height=0.42,
)
add_text(
    s, 0.80, 3.95, 6.90, 2.70,
    [
        {"text": "ConvNeXt-Tiny leads this run on both metrics.", "size": 16, "bold": True, "color": NAVY},
        {"text": "The bootstrap intervals overlap substantially: this is an ordering, not a decisive ranking.", "size": 15, "space_before": 7},
        {"text": "Validation and test macro-F1 agree within ~1 point for ConvNeXt and MobileViT; Swin's validation score is 3.4 points higher.", "size": 15, "space_before": 7},
        {"text": "n = 554 held-out leaf images; the test fold was never used for model selection.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 8},
    ],
)
add_picture_fit(s, FIG / "fig03_six_class_performance.png", 7.95, 1.50, 4.95, 3.65)
caption(s, "Accuracy and macro-F1 with 95% bootstrap CI", 7.95, 5.22, 4.95, 10.5)

# ==========================================================================
# 15. PER-CLASS BEHAVIOUR
# ==========================================================================
s = blank_slide("PER-CLASS BEHAVIOUR")
add_picture_fit(s, FIG / "fig06_per_class_f1.png", 0.95, 1.50, 6.85, 4.00)
caption(s, "Per-class F1, six-class test fold", 0.95, 5.62, 6.85, 10.5)
add_text(
    s, 8.05, 1.55, 4.80, 5.10,
    [
        {"text": "Healthy: 100% F1 for all three models (41/41).", "size": 15.5, "space_after": 8},
        {"text": "ConvNeXt-T is best or tied on 5/6 classes; MobileViT's only nominal win is frog-eye, 60.0 vs 59.7 (under one image).", "size": 15.5, "space_after": 8},
        {"text": "ConvNeXt: 12/53 Septoria \u2192 rust and 5/34 frog-eye \u2192 Septoria.", "size": 15.5, "space_after": 8},
        {"text": "Swin: 17/169 rust \u2192 frog-eye; only 23/34 frog-eye images are correct.", "size": 15.5, "space_after": 8},
        {"text": "Both small classes stay below 60% F1 for every model; their test supports are 53 and 34.", "size": 15.5, "space_after": 8},
    ],
)

# ==========================================================================
# 16. CONFUSION ANALYSIS
# ==========================================================================
s = blank_slide("CONFUSION ANALYSIS")
add_picture_fit(s, FIG / "fig04_confusion_six_class.png", 0.75, 1.42, 11.95, 4.55)
add_text(
    s, 0.85, 6.05, 11.70, 0.75,
    [{"text": "Errors sit in the three necrotic-spot classes: for ConvNeXt-T, 12/53 Septoria \u2192 rust and 5/34 frog-eye \u2192 Septoria. Healthy is never predicted as diseased.",
      "size": 14, "color": BLACK, "line": 1.0}],
)

# ==========================================================================
# 17. STATISTICAL ROBUSTNESS
# ==========================================================================
s = blank_slide("STATISTICAL ROBUSTNESS")
add_text(s, 0.80, 1.42, 5.80, 0.30,
         [{"text": "Exact McNemar on overall accuracy (n = 554)", "size": 13, "bold": True, "color": GREY}])
add_table(
    s,
    [
        ["Pair", "Only A", "Only B", "p"],
        ["ConvNeXt vs Swin", "61", "29", "0.0010"],
        ["ConvNeXt vs MobileViT", "42", "32", "0.2954"],
        ["MobileViT vs Swin", "58", "36", "0.0298"],
    ],
    x=0.80, y=1.78, w=5.80, h=1.75,
    col_widths=[2.55, 1.00, 1.00, 1.25], size=12, row_height=0.42,
)
add_text(s, 6.95, 1.42, 5.85, 0.30,
         [{"text": "Six-class macro-F1 over three seeds", "size": 13, "bold": True, "color": GREY}])
add_table(
    s,
    [
        ["Model", "Mean", "SD", "Range"],
        ["ConvNeXt-T", "74.17", "1.69", "72.47\u201375.85"],
        ["Swin-T", "72.21", "1.71", "71.13\u201374.18"],
        ["MobileViT-v2", "73.12", "2.07", "70.73\u201374.47"],
    ],
    x=6.95, y=1.78, w=5.85, h=1.75,
    col_widths=[1.75, 1.05, 0.85, 2.20], size=12, row_height=0.42,
)
add_text(
    s, 0.80, 3.95, 12.00, 2.55,
    [
        {"text": "ConvNeXt vs Swin is the only pair below Bonferroni 0.0167; it tests accuracy, not macro-F1.", "size": 15, "space_after": 6},
        {"text": "MobileViT vs Swin falls below 0.05 but not Bonferroni; ConvNeXt vs MobileViT is not significant.", "size": 15, "space_after": 6},
        {"text": "Seed means span 72.21\u201374.17; the ordering reverses at seed 44, where MobileViT is highest (74.47).", "size": 15, "space_after": 6},
        {"text": "Between-seed spread is as large as the between-model gap; a single-run ranking is one draw, not a property of the architecture.", "size": 15, "space_after": 6},
        {"text": "Bootstrap intervals and seed SDs are different sources of uncertainty; both are imprecise at this sample size.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 2},
    ],
)

# ==========================================================================
# 18. FOUR-CLASS LEAF BENCHMARK
# ==========================================================================
s = blank_slide("FOUR-CLASS LEAF BENCHMARK")
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "Six-class F1 (%)", "Difference"],
        ["ConvNeXt-T", "86.94", "88.86", "75.85", "13.01"],
        ["Swin-T", "84.37", "86.63", "71.13", "15.50"],
        ["MobileViT-v2", "84.15", "86.49", "74.15", "12.34"],
        ["Ensemble", "87.37", "89.20", "\u2014", "\u2014"],
    ],
    x=0.80, y=1.53, w=6.55, h=2.70,
    col_widths=[1.55, 1.20, 1.25, 1.35, 1.20], size=11, header_size=10.5,
    bold_rows=(4,), row_height=0.45,
)
add_text(
    s, 0.80, 4.45, 6.55, 2.10,
    [
        {"text": "Best single model: 86.94%, 0.14 pt below the published 87.08%.", "size": 14.5, "space_after": 6},
        {"text": "Three-model probability ensemble: 87.37% / 89.20 macro-F1, +0.29 pt = one test image; exact binomial p = 0.46.", "size": 14.5, "space_after": 6},
        {"text": "A point-estimate win, not a significant improvement; protocols differ in split and training share. Test n = 467.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 3},
    ],
)
add_picture_fit(s, FIG / "fig08_four_class_vs_published.png", 7.60, 1.50, 5.30, 3.70)
caption(s, "Four-class accuracy vs the published 87.08%", 7.60, 5.28, 5.30, 10.5)

# ==========================================================================
# 19. FOUR VS SIX CLASSES
# ==========================================================================
s = blank_slide("FOUR VS SIX CLASSES")
add_picture_fit(s, FIG / "fig07_six_vs_four.png", 0.90, 1.45, 5.35, 4.35)
caption(s, "Macro-F1 on the same models, split and recipe", 0.90, 5.85, 5.35, 10.5)
add_text(
    s, 6.65, 1.50, 6.20, 5.15,
    [
        {"text": "Same models, same split, same recipe; only the label set changes.", "size": 18, "space_after": 10},
        {"text": "Gaps: ConvNeXt 13.01, Swin 15.50, MobileViT 12.34 points; mean 13.61.", "size": 18, "space_after": 10},
        {"text": "Four classes are easier because the two hardest classes are removed, not because the models improve.", "size": 18, "space_after": 10},
        {"text": "A matched-protocol description, not a causal estimate of adding two labels.", "size": 17, "italic": True, "color": GREY},
    ],
)

# ==========================================================================
# 20. UAV BENCHMARK
# ==========================================================================
s = blank_slide("UAV BENCHMARK")
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "Val. F1 (%)", "Errors"],
        ["ConvNeXt-T", "98.77", "99.00", "99.27", "7"],
        ["Swin-T", "99.29", "99.43", "99.12", "4"],
        ["MobileViT-v2", "99.47", "99.57", "99.39", "3"],
    ],
    x=0.80, y=1.50, w=6.45, h=2.10,
    col_widths=[1.80, 1.20, 1.20, 1.30, 0.95], size=11, header_size=10.5,
    row_height=0.45,
)
add_text(
    s, 0.80, 3.95, 6.45, 2.60,
    [
        {"text": "Swin 99.29% (4 errors); ConvNeXt 98.77% (7 errors).", "size": 14.5, "space_after": 7},
        {"text": "All 3 MobileViT errors are non-rust \u2192 rust; healthy and rust recall are 100%, mosaic 98.7% and pest 99.4%.", "size": 14.5, "space_after": 7},
        {"text": "n = 567 held-out UAV images; same 15-epoch recipe; single seed.", "size": 11.5, "italic": True, "color": MIDGREY, "space_before": 2},
        {"text": "UAV and leaf imagery are separate tasks and are not pooled.", "size": 11.5, "italic": True, "color": MIDGREY, "space_before": 3},
    ],
)
add_text(
    s, 7.55, 1.45, 5.30, 5.25,
    [
        {"text": "99.47%", "size": 40, "bold": True, "color": NAVY, "line": 0.95},
        {"text": "MobileViT-v2 \u00b7 3 errors / 567", "size": 16, "bold": True, "space_before": 3},
        {"text": "Above 99.30% by +0.17 pt (one image) and 99.15% by +0.32 pt (two images).", "size": 14, "space_before": 10},
        {"text": "Exact binomial p = 0.44 and 0.29 \u2014 point estimates, not significant improvements.", "size": 14, "space_before": 6},
        {"text": "A three-model UAV ensemble reaches 99.29% with 4 errors, so the single model is retained.", "size": 14, "space_before": 6},
    ],
)

# ==========================================================================
# 21. EDGE COST
# ==========================================================================
s = blank_slide("EDGE COST")
add_picture_fit(s, FIG / "fig09_edge_cost.png", 0.85, 1.55, 7.85, 4.45)
caption(s, "Parameters and FLOPs at 224 px", 0.85, 5.95, 7.85, 10.5)
add_text(
    s, 9.05, 1.55, 3.85, 5.15,
    [
        {"text": "MobileViT-v2: 4.39 M, 1.46 GFLOPs.", "size": 14, "space_after": 5},
        {"text": "ConvNeXt-T: 27.82 M, 4.47 GFLOPs.", "size": 14, "space_after": 5},
        {"text": "Swin-T: 27.52 M, 4.50 GFLOPs.", "size": 14, "space_after": 5},
        {"text": "6.3\u00d7 fewer parameters and 3.1\u00d7 fewer FLOPs.", "size": 14, "bold": True, "color": NAVY, "space_after": 7},
        {"text": "Size descriptors only: they do not establish inference latency.", "size": 13, "space_after": 5},
        {"text": "The timing routine kept autograd on, so its outputs include graph-construction overhead and are excluded.", "size": 13, "space_after": 5},
        {"text": "No inference-mode replacement exists; no latency or edge-readiness claim is made.", "size": 13, "italic": True, "color": GREY},
    ],
)

# ==========================================================================
# 22. ERROR ANALYSIS
# ==========================================================================
s = blank_slide("ERROR ANALYSIS")
add_picture_fit(s, FIG / "fig12_error_gallery.png", 8.35, 1.40, 4.30, 5.20)
add_text(
    s, 0.85, 1.55, 7.15, 5.10,
    [
        {"text": "Nine most confident ConvNeXt-T errors; all involve pest attack, rust or Septoria.", "size": 17, "space_after": 8},
        {"text": "4 pest images \u2192 mosaic virus (p 0.93\u20130.97); 1 pest \u2192 rust (p 0.96).", "size": 17, "space_after": 8},
        {"text": "3 rust images \u2192 pest or frog-eye (p 0.93\u20130.95); 1 Septoria \u2192 rust (p 0.93).", "size": 17, "space_after": 8},
        {"text": "The model is never confidently wrong on healthy leaves.", "size": 17, "space_after": 8},
        {"text": "The pattern points to lesion and label ambiguity, not optimisation failure; further gains need lesion-level supervision.", "size": 17, "space_after": 8},
    ],
)

# ==========================================================================
# 23. DISCUSSION
# ==========================================================================
content_slide(
    "DISCUSSION",
    [
        "Task: six-class 75.85 vs four-class 88.86 macro-F1; the 12.34\u201315.50 point gap (mean 13.61) shows the label spaces are genuinely different tasks.",
        "Imagery: leaf ensemble 87.37 vs UAV single 99.47; aerial field patterns separate cleanly, individual lesions overlap. The components should not be pooled.",
        "Ranking: confidence intervals overlap; seed means 74.17 / 73.12 / 72.21 reverse at seed 44; ConvNeXt\u2013Swin p = 0.0010 is an accuracy test only.",
        "Per-class: ConvNeXt is best or tied on 5/6 classes; MobileViT wins only frog-eye by under one image; Swin wins none; small classes have 34\u201353 test images.",
        "Resources: MobileViT is smallest and best on UAV but second on leaf over seeds; its size does not give a consistent accuracy advantage.",
        "Dataset: frog-eye 169 vs 222 is a 53-image local V1 leaf-subset discrepancy, not a verified archive-wide defect.",
    ],
    size=16.5, line=1.05, space_before=8,
)

# ==========================================================================
# 24. LIMITATIONS
# ==========================================================================
content_slide(
    "LIMITATIONS",
    [
        ("Size and scope:", " 2,769 leaf and 2,835 UAV images; test folds 554 and 567; one dataset, one region, no external test set."),
        ("One partition:", " the split is fixed; only six-class was repeated over seeds; four-class and UAV are single-seed; split variance is not estimated."),
        ("Training budget:", " 15 epochs, no hyperparameter search and no TTA; scores are what this budget produces, not the best attainable."),
        ("Label quality:", " the spot classes have boundary ambiguity; no lesion masks or severity labels; the frog-eye count discrepancy limits that class."),
        ("Edge measurement:", " autograd-enabled timing is excluded and there is no inference-only rerun, so no latency or precision speed-up claim."),
        ("Class imbalance:", " the weighted sampler equalises training influence, but the test set remains imbalanced (41 vs 169); macro-F1 and per-class scores are shown."),
    ],
    size=16.5, line=1.04, space_before=8,
)

# ==========================================================================
# 25. CONCLUSION AND FUTURE WORK
# ==========================================================================
s = blank_slide("CONCLUSION AND FUTURE WORK")
add_text(s, 0.85, 1.45, 5.85, 0.35,
         [{"text": "What we found", "size": 18, "bold": True, "color": NAVY}])
add_text(
    s, 0.85, 1.90, 5.85, 4.80,
    [
        {"text": "ConvNeXt-T: 77.62% / 75.85 macro-F1 on 554 six-class test images (95% CI 71.74\u201379.61).", "size": 13.5, "space_after": 7},
        {"text": "MobileViT-v2: 74.15 macro-F1 with 4.39 M parameters; seed means span 72.21\u201374.17 and no architecture is a stable winner.", "size": 13.5, "space_after": 7},
        {"text": "Four-class ensemble: 87.37% / 89.20, +0.29 pt (one image) over 87.08, p = 0.46.", "size": 13.5, "space_after": 7},
        {"text": "UAV: MobileViT-v2 99.47% (3/567), above 99.30 and 99.15 by one and two images, p = 0.44 / 0.29.", "size": 13.5, "space_after": 7},
        {"text": "Every margin over a published score is a point estimate, not a significant improvement.", "size": 13.5, "italic": True, "color": GREY},
    ],
)
add_text(s, 6.95, 1.45, 5.85, 0.35,
         [{"text": "Next steps", "size": 18, "bold": True, "color": NAVY}])
add_text(
    s, 6.95, 1.90, 5.85, 4.80,
    [
        {"text": "\u2022  Repeat runs across more seeds and multiple splits to estimate variance.", "size": 14, "space_after": 8},
        {"text": "\u2022  Lesion-level annotations for rust, Septoria and frog-eye.", "size": 14, "space_after": 8},
        {"text": "\u2022  Severity grading once lesion masks exist.", "size": 14, "space_after": 8},
        {"text": "\u2022  Inference-only GPU timing and INT8 measurements on a phone.", "size": 14, "space_after": 8},
        {"text": "\u2022  An external test set from another location or sensor.", "size": 14, "space_after": 8},
    ],
)

# ==========================================================================
# 26. DATA AND CODE AVAILABILITY
# ==========================================================================
content_slide(
    "DATA AND CODE AVAILABILITY",
    [
        "Dataset: Mendeley Data Version 1, DOI 10.17632/hkbgh5s3b7.1, available under CC BY 4.0.",
        "Provided with the submission: the executed notebook, split assignments, image-keyed predictions, trained checkpoints, run records and scripts for every table and figure.",
        "The notebook reproduces the leaf runs; UAV runs use benchmark_runner.py with the same recipe because the notebook does not call that task.",
        "No public repository or software DOI; the reported metrics can be recomputed from the supplied predictions and run records.",
        "Initialisation caveat: resolved weight identifiers, checkpoint hashes, fallback logs and exact torchvision/timm versions are absent, so the weights actually used cannot be verified.",
        "Environment: Python 3.13.16, PyTorch 2.14.1+cu130, NVIDIA RTX 4050 Laptop GPU (6 GB); the full manifest is not included.",
    ],
    size=16.0, line=1.04, space_before=8,
)

# ==========================================================================
# 27. REFERENCES (reuse the template's reference slide)
# ==========================================================================
refs = [
    (
        "1. Shinde, S., & Attar, V. (2025). ",
        "An Indian UAV and leaf image dataset for integrated crop health assessment of soybean crop. ",
        "Data in Brief, 60, 111517. ",
        "https://doi.org/10.1016/j.dib.2025.111517",
        "https://scholar.google.com/scholar?q=An+Indian+UAV+and+leaf+image+dataset+for+integrated+crop+health+assessment+of+soybean+crop",
    ),
    (
        "2. Mohanty, S. S., Maheshwari, V., Aithal, P. K., & Jathanna, R. D. (2026). ",
        "A multi-scale supervised contrastive framework for cross-domain soybean disease classification using leaf and UAV imagery. ",
        "Scientific Reports, 16, 24027. ",
        "https://doi.org/10.1038/s41598-026-56162-9",
        "https://scholar.google.com/scholar?q=A+multi-scale+supervised+contrastive+framework+for+cross-domain+soybean+disease+classification+using+leaf+and+UAV+imagery",
    ),
    (
        "3. Shinde, S., & Attar, V. Z. (2026). ",
        "A data-centric SPGT-ConvTransformer framework for UAV-based soybean disease classification. ",
        "IEEE Access, 14, 87881\u201387898. ",
        "https://doi.org/10.1109/ACCESS.2026.3701278",
        "https://scholar.google.com/scholar?q=A+Data-Centric+SPGT-ConvTransformer+Framework+for+UAV-Based+Soybean+Disease+Classification",
    ),
    (
        "4. Nath, S., Biswas, S. K., Majumdar, S., Kumar, K., & Acharjee, T. (2026). ",
        "Smart farming using deep learning: detection of soybean leaf disease from UAV-captured images. ",
        "Proc. ESIC 2026, 109\u2013114. ",
        "https://doi.org/10.1109/ESIC68176.2026.11495636",
        "https://scholar.google.com/scholar?q=Smart+Farming+Using+Deep+Learning+Detection+of+Soybean+Leaf+Disease+from+UAV-Captured+Images",
    ),
    (
        "5. Liu, Z., Mao, H., Wu, C.-Y., Feichtenhofer, C., Darrell, T., & Xie, S. (2022). ",
        "A ConvNet for the 2020s. ",
        "Proc. CVPR, 11976\u201311986. ",
        "https://arxiv.org/abs/2201.03545",
        "https://scholar.google.com/scholar?q=A+ConvNet+for+the+2020s",
    ),
    (
        "6. Liu, Z., Lin, Y., Cao, Y., Hu, H., Wei, Y., Zhang, Z., Lin, S., & Guo, B. (2021). ",
        "Swin Transformer: hierarchical vision transformer using shifted windows. ",
        "Proc. ICCV, 10012\u201310022. ",
        "https://arxiv.org/abs/2103.14030",
        "https://scholar.google.com/scholar?q=Swin+Transformer+Hierarchical+Vision+Transformer+using+Shifted+Windows",
    ),
    (
        "7. Mehta, S., & Rastegari, M. (2022). ",
        "MobileViT: light-weight, general-purpose, and mobile-friendly vision transformer. ",
        "ICLR 2022. ",
        "https://arxiv.org/abs/2110.02178",
        "https://scholar.google.com/scholar?q=MobileViT+Light-weight+General-purpose+and+Mobile-friendly+Vision+Transformer",
    ),
    (
        "8. Mehta, S., & Rastegari, M. (2023). ",
        "Separable self-attention for mobile vision transformers. ",
        "Transactions on Machine Learning Research. ",
        "https://arxiv.org/abs/2206.02680",
        "https://scholar.google.com/scholar?q=Separable+Self-Attention+for+Mobile+Vision+Transformers",
    ),
    (
        "9. Mohanty, S. P., Hughes, D. P., & Salath\u00e9, M. (2016). ",
        "Using deep learning for image-based plant disease detection. ",
        "Frontiers in Plant Science, 7, 1419. ",
        "https://doi.org/10.3389/fpls.2016.01419",
        "https://scholar.google.com/scholar?q=Using+deep+learning+for+image-based+plant+disease+detection",
    ),
    (
        "10. Hughes, D. P., & Salath\u00e9, M. (2015). ",
        "An open access repository of images on plant health to enable the development of mobile disease diagnostics. ",
        "arXiv preprint. ",
        "https://arxiv.org/abs/1511.08060",
        "https://scholar.google.com/scholar?q=An+open+access+repository+of+images+on+plant+health+to+enable+the+development+of+mobile+disease+diagnostics",
    ),
    (
        "11. Efron, B., & Tibshirani, R. J. (1993). ",
        "An Introduction to the Bootstrap. ",
        "Chapman & Hall/CRC, New York. ",
        "",
        "https://scholar.google.com/scholar?q=An+Introduction+to+the+Bootstrap+Efron+Tibshirani",
    ),
    (
        "12. McNemar, Q. (1947). ",
        "Note on the sampling error of the difference between correlated proportions or percentages. ",
        "Psychometrika, 12(2), 153\u2013157. ",
        "https://doi.org/10.1007/BF02295996",
        "https://scholar.google.com/scholar?q=Note+on+the+sampling+error+of+the+difference+between+correlated+proportions+or+percentages",
    ),
]

ref_body = ref_slide.placeholders[1]
tf = ref_body.text_frame
tf.word_wrap = True
tf.clear()
for i, (authors, title, venue, link, scholar) in enumerate(refs):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 0.98
    p.space_before = Pt(0)
    p.space_after = Pt(3.5)
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", "0")
    pPr.set("indent", "0")
    if pPr.find(qn("a:buNone")) is None:
        pPr.append(etree.Element(qn("a:buNone")))
    r = p.add_run(); r.text = authors
    r.font.name = FONT; r.font.size = Pt(11.5); r.font.color.rgb = BLACK
    r = p.add_run(); r.text = title
    r.font.name = FONT; r.font.size = Pt(11.5); r.font.color.rgb = BLACK
    r = p.add_run(); r.text = venue
    r.font.name = FONT; r.font.size = Pt(11.5); r.font.italic = True; r.font.color.rgb = BLACK
    if link:
        r = p.add_run(); r.text = "DOI" if link.startswith("https://doi") else "arXiv"
        r.font.name = FONT; r.font.size = Pt(11.5); r.font.color.rgb = NAVY
        r.hyperlink.address = link
        r = p.add_run(); r.text = "  \u00b7  "
        r.font.name = FONT; r.font.size = Pt(11.5); r.font.color.rgb = BLACK
    r = p.add_run(); r.text = "Google Scholar"
    r.font.name = FONT; r.font.size = Pt(11.5); r.font.color.rgb = NAVY
    r.hyperlink.address = scholar

# ==========================================================================
# Reorder slides: title -> content -> reference -> thank you
# ==========================================================================
order = [title_id] + [s.slide_id for s in prs.slides if s.slide_id not in (title_id, ref_id, thanks_id)] + [ref_id, thanks_id]
elems = {int(el.get("id")): el for el in list(sldIdLst)}
for el in list(sldIdLst):
    sldIdLst.remove(el)
for sid in order:
    sldIdLst.append(elems[sid])

# Core properties
prs.core_properties.title = "Six-Class Leaf and Four-Class UAV Soybean Disease Classification"
prs.core_properties.subject = "B.Tech Title Defense Presentation 2026-27"
prs.core_properties.author = "Priti Priyadarshani; Rahul Kumar Panda; Subhasish Sahu; Asish Choudhury"
prs.core_properties.comments = "Built from the NIST University minor Title Defense template; content from the MHsoy2 manuscript."

prs.save(str(DST))
print("saved", DST)
print("slides", len(prs.slides))
for i, s in enumerate(prs.slides, 1):
    print(i, s.shapes.title.text if s.shapes.title is not None else "(no title)")
