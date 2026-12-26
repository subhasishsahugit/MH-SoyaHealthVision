# -*- coding: utf-8 -*-
"""
Build the B.Tech Title Defense deck from the university template.

The template's master, layouts, colours, fonts, title slide identities and
footer are kept exactly as supplied.  Only slide content is populated and
additional content slides are created from the template's own
'Title and Content' layout.
"""
from copy import deepcopy
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.opc.packuri import PackURI
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "Title Defense PPT format (minor) (1).pptx"
DST = ROOT / "MHsoy2_Title_Defense.pptx"
FIG = ROOT / "paper" / "figures"

NAVY = RGBColor(0x00, 0x2A, 0x7E)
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
              bold_rows=(), first_col_bold=True, row_height=None):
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
                    r.font.size = Pt(size)
                    r.font.bold = bold
                    r.font.color.rgb = color
    return tbl


def content_slide(title, items, size=24, line=1.15, space_before=6,
                  left=0.81, top=1.28, width=12.26, height=5.45,
                  layout=None):
    s = prs.slides.add_slide(layout if layout is not None else content_layout)
    s.shapes.title.text = title
    for p in s.shapes.title.text_frame.paragraphs:
        for r in p.runs:
            r.font.name = FONT
            r.font.size = Pt(32)
            r.font.bold = True
            r.font.color.rgb = NAVY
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


def caption(slide, text, x, y, w, size=11):
    add_text(slide, x, y, w, 0.28,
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

# --- Title slide: add a one-line subtitle, keep every identity element ----
for sh in title_slide.shapes:
    if sh.name == "Text Box 1" and sh.has_text_frame:
        tf = sh.text_frame
        p = tf.paragraphs[1]
        p.alignment = PP_ALIGN.CENTER
        p.line_spacing = 1.0
        p.space_before = Pt(2)
        for r in list(p.runs):
            r._r.getparent().remove(r._r)

add_text(
    title_slide, 0.41, 1.86, 12.55, 0.32,
    [{"text": "A six-class leaf and four-class UAV benchmark on MH-SoyaHealthVision",
      "size": 16, "italic": True, "color": GREY, "align": PP_ALIGN.CENTER}],
)

# --- Delete template body slides 2-6, keep title / reference / thank-you --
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
s = content_slide(
    "PROBLEM STATEMENT",
    [
        "Soybean foliar disease cuts yield; rust, Septoria and frog-eye form similar necrotic spots, so damage is often noticed late.",
        "Manual scouting is slow, observer-dependent and hard to repeat; UAV and smartphone imagery is cheaper but cluttered.",
        "Published leaf evaluations on MH-SoyaHealthVision keep only four classes, dropping Septoria brown spot and frog-eye leaf spot \u2014 the two hardest classes.",
        "The 99.30% and 99.15% headline scores are UAV results; they cannot be compared with leaf-image results.",
        "Missing: one leakage-controlled protocol covering all six classes, a matched four-class baseline, and UAV results on the same footing.",
    ],
    size=24, line=1.12, space_before=7,
)

# ==========================================================================
# 3. OBJECTIVE
# ==========================================================================
s = content_slide(
    "OBJECTIVE",
    [
        ("Full six-class benchmark:", " 2,769 leaf images, duplicate audit, fixed split, and every metric on a held-out test fold."),
        ("Matched four-class rerun:", " same pipeline and split, so four- and six-class tasks are compared within the study."),
        ("UAV benchmark:", " the same protocol on 2,835 aerial images, aligned with the published 99.30% and 99.15%."),
        ("Statistical rigour:", " bootstrap confidence intervals, exact McNemar tests and three training seeds."),
        ("Honest resource reporting:", " parameters and FLOPs only; no latency claim because the timing routine tracked autograd."),
    ],
    size=24, line=1.12, space_before=7,
)

# ==========================================================================
# 4. DATASET
# ==========================================================================
s = content_slide(
    "DATASET",
    [
        "MH-SoyaHealthVision (Mendeley Data V1): ground-level leaf photographs plus UAV frames from Maharashtra.",
        "Leaf: 2,782 downloaded \u2192 2,769 after exact-duplicate removal; six classes, 169\u2013845 images each.",
        "UAV: 2,842 downloaded \u2192 2,835; four classes, 277\u20131,000 images each.",
        "Frog-eye leaf spot has 169 local images vs 222 reported \u2014 a 53-image discrepancy in the downloaded V1 leaf subset.",
        "Leaf test fold 554; UAV test fold 567; both fixed before training.",
    ],
    size=20, line=1.08, space_before=7,
    left=0.81, top=1.30, width=7.05, height=5.35,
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
    x=8.10, y=1.55, w=4.65, h=3.75,
    col_widths=[2.25, 1.10, 1.30], size=12.5,
    bold_rows=(7,), row_height=0.42,
)
caption(s, "Six-class leaf subset after exact-duplicate removal", 8.10, 5.48, 4.65, 10.5)

# ==========================================================================
# 5. DATA INTEGRITY & SPLITS
# ==========================================================================
s = content_slide(
    "DATA INTEGRITY & SPLITS",
    [
        "Every image opened and checked; none unreadable.",
        "SHA-256 removed 13 byte-identical leaf images (and 7 UAV images).",
        "64-bit dHash at Hamming \u2264 4: all 2,769 leaf images are singletons \u2014 no near-duplicate leakage in the leaf subset.",
        "UAV has 71 near-duplicate groups (192 images); whole groups stay in one fold.",
        "Fixed stratified group 5-fold: fold 0 test (554), fold 1 validation (554), folds 2\u20134 train (1,661).",
        "Identical images for every model; the test fold never influenced training or checkpoint selection.",
    ],
    size=19.5, line=1.05, space_before=5,
    left=0.81, top=1.30, width=6.80, height=5.35,
)
add_picture_fit(s, FIG / "fig02_split_composition.png", 7.75, 1.55, 5.10, 3.55)
caption(s, "Train / validation / test composition, six leaf classes", 7.75, 5.30, 5.10, 10.5)

# ==========================================================================
# 6. METHODOLOGY
# ==========================================================================
s = content_slide(
    "METHODOLOGY",
    [
        ("STEP-1:", " Dataset audit \u2014 every image opened; SHA-256 and dHash duplicate checks."),
        ("STEP-2:", " Split \u2014 stratified group 5-fold; fold 0 test, fold 1 validation, folds 2\u20134 train."),
        ("STEP-3:", " Preprocessing \u2014 320 px random-resized crops, flips, \u00b125\u00b0 rotation, colour jitter."),
        ("STEP-4:", " Models \u2014 ConvNeXt-T, Swin-T and MobileViT-v2, all ImageNet-1k pretrained."),
        ("STEP-5:", " Training \u2014 15 epochs, batch 16, AdamW, cosine schedule, mixed precision."),
        ("STEP-6:", " Evaluation \u2014 accuracy, macro-F1, 2,000-resample bootstrap CI, exact McNemar."),
        ("STEP-7:", " UAV rerun \u2014 identical recipe on the four-class aerial subset."),
        ("STEP-8:", " Resource descriptors \u2014 parameters and FLOPs at 224 px; no latency claim."),
    ],
    size=21, line=1.05, space_before=6,
)

# ==========================================================================
# 7. EXPERIMENTAL PROTOCOL
# ==========================================================================
s = content_slide(
    "EXPERIMENTAL PROTOCOL",
    [
        ("Models:", " ConvNeXt-Tiny 27.82 M, Swin-Tiny 27.52 M, MobileViT-v2 4.39 M; ImageNet-1k pretrained."),
        ("Recipe:", " 15 epochs, batch 16, AdamW (weight decay 0.05), label smoothing 0.1, mixed precision."),
        ("Schedule:", " two head-only warm-up epochs at 3e-3; then head 3e-3 / backbone 3e-4 with cosine decay to zero."),
        ("Selection:", " best validation macro-F1 only; test fold untouched; no test-time augmentation."),
        ("Statistics:", " percentile bootstrap (2,000 resamples) and exact McNemar; seeds 42/43/44 for six-class."),
    ],
    size=23, line=1.12, space_before=8,
)

# ==========================================================================
# 8. RESULTS AT A GLANCE
# ==========================================================================
s = content_slide("RESULTS AT A GLANCE", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)

cards = [
    ("77.62%", "Six-class leaf accuracy", "ConvNeXt-Tiny \u00b7 75.85 macro-F1"),
    ("87.37%", "Four-class leaf ensemble", "+0.29 pt vs published 87.08% \u00b7 one image"),
    ("99.47%", "Four-class UAV accuracy", "MobileViT-v2 \u00b7 3 errors / 567"),
    ("4.39 M", "MobileViT-v2 parameters", "1.46 GFLOPs at 224 px \u00b7 no latency claim"),
]
for i, (big, label, detail) in enumerate(cards):
    x = 0.90 + (i % 2) * 6.00
    y = 1.50 + (i // 2) * 2.15
    add_text(
        s, x, y, 5.35, 1.90,
        [
            {"text": big, "size": 46, "bold": True, "color": NAVY, "line": 0.95},
            {"text": label, "size": 17, "bold": True, "color": BLACK, "space_before": 4},
            {"text": detail, "size": 13, "color": GREY, "space_before": 2},
        ],
    )
add_text(
    s, 0.90, 6.10, 11.55, 0.55,
    [{"text": "All margins over published scores are one or two test images and are reported as point estimates, not significant improvements (p = 0.46, 0.44, 0.29).",
      "size": 12, "italic": True, "color": MIDGREY, "line": 1.0}],
)

# ==========================================================================
# 9. SIX-CLASS BENCHMARK
# ==========================================================================
s = content_slide("SIX-CLASS BENCHMARK", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "95% CI"],
        ["ConvNeXt-T", "77.62", "75.85", "71.74\u201379.61"],
        ["Swin-T", "71.84", "71.13", "67.14\u201374.86"],
        ["MobileViT-v2", "75.81", "74.15", "70.24\u201378.09"],
    ],
    x=0.85, y=1.55, w=6.20, h=2.20,
    col_widths=[1.70, 1.45, 1.55, 1.50], size=13.5, row_height=0.44,
)
add_text(
    s, 0.85, 4.05, 6.20, 2.45,
    [
        {"text": "ConvNeXt-Tiny leads this run on both metrics.", "size": 18, "bold": True, "color": NAVY},
        {"text": "The bootstrap intervals overlap, so this is an ordering rather than a decisive ranking.", "size": 17, "space_before": 8},
        {"text": "n = 554 held-out leaf images; test fold never used for model selection.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 10},
    ],
)
add_picture_fit(s, FIG / "fig03_six_class_performance.png", 7.35, 1.45, 5.55, 3.95)
caption(s, "Accuracy and macro-F1 with 95% bootstrap CI", 7.35, 5.55, 5.55, 10.5)

# ==========================================================================
# 10. PER-CLASS BEHAVIOUR
# ==========================================================================
s = content_slide("PER-CLASS BEHAVIOUR", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig06_per_class_f1.png", 0.95, 1.45, 7.05, 4.10)
caption(s, "Per-class F1, six-class test fold", 0.95, 5.70, 7.05, 10.5)
add_text(
    s, 8.15, 1.55, 4.65, 5.05,
    [
        {"text": "Healthy is saturated: 100% F1 for all three models (41/41).", "size": 17, "space_after": 10},
        {"text": "ConvNeXt-T is best or tied on five of six classes.", "size": 17, "space_after": 10},
        {"text": "MobileViT-v2's only nominal win is frog-eye: 60.0 vs 59.7, under one image.", "size": 17, "space_after": 10},
        {"text": "Septoria and frog-eye stay below 60% F1 for every model.", "size": 17, "space_after": 10},
        {"text": "The two smallest classes have only 53 and 34 test images.", "size": 17, "italic": True, "color": GREY},
    ],
)

# ==========================================================================
# 11. CONFUSION ANALYSIS
# ==========================================================================
s = content_slide("CONFUSION ANALYSIS", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig04_confusion_six_class.png", 0.85, 1.40, 11.80, 4.55)
add_text(
    s, 0.85, 6.10, 11.65, 0.65,
    [{"text": "Errors sit in the three necrotic-spot classes: for ConvNeXt-T, 12/53 Septoria \u2192 rust and 5/34 frog-eye \u2192 Septoria. Healthy is never predicted as diseased.",
      "size": 14.5, "color": BLACK, "line": 1.0}],
)

# ==========================================================================
# 12. ERROR ANALYSIS
# ==========================================================================
s = content_slide("ERROR ANALYSIS", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig12_error_gallery.png", 8.45, 1.40, 4.20, 5.15)
add_text(
    s, 0.85, 1.55, 7.15, 5.10,
    [
        {"text": "Nine most confident ConvNeXt-T errors; all involve pest attack, rust or Septoria.", "size": 19, "space_after": 9},
        {"text": "4 pest images \u2192 mosaic virus (p 0.93\u20130.97); 1 pest \u2192 rust (p 0.96).", "size": 19, "space_after": 9},
        {"text": "3 rust images \u2192 pest or frog-eye (p 0.93\u20130.95); 1 Septoria \u2192 rust (p 0.93).", "size": 19, "space_after": 9},
        {"text": "The model is never confidently wrong on healthy leaves.", "size": 19, "space_after": 9},
        {"text": "The pattern points to lesion and label ambiguity, not optimisation failure; further gains need lesion-level supervision.", "size": 19, "space_after": 9},
    ],
)

# ==========================================================================
# 13. STATISTICAL ROBUSTNESS
# ==========================================================================
s = content_slide("STATISTICAL ROBUSTNESS", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig11_mcnemar.png", 0.90, 1.45, 5.50, 3.85)
caption(s, "Discordant test images and exact McNemar p", 0.90, 5.42, 5.50, 10.5)
add_table(
    s,
    [
        ["Model", "Mean macro-F1", "SD", "Range"],
        ["ConvNeXt-T", "74.17", "1.69", "72.47\u201375.85"],
        ["Swin-T", "72.21", "1.71", "71.13\u201374.18"],
        ["MobileViT-v2", "73.12", "2.07", "70.73\u201374.47"],
    ],
    x=6.55, y=1.45, w=6.20, h=1.95,
    col_widths=[1.65, 1.80, 0.90, 1.85], size=12.5, row_height=0.39,
)
add_text(
    s, 6.55, 3.60, 6.20, 3.05,
    [
        {"text": "ConvNeXt vs Swin p = 0.0010; survives Bonferroni 0.0167. The other pairs do not.", "size": 16, "space_after": 7},
        {"text": "Three seeds on the fixed split: the ordering reverses at seed 44, where MobileViT is highest (74.47).", "size": 16, "space_after": 7},
        {"text": "Between-seed spread is as large as the between-model gap.", "size": 16, "bold": True, "color": NAVY},
    ],
)

# ==========================================================================
# 14. FOUR-CLASS LEAF BENCHMARK
# ==========================================================================
s = content_slide("FOUR-CLASS LEAF BENCHMARK", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)"],
        ["ConvNeXt-T", "86.94", "88.86"],
        ["Swin-T", "84.37", "86.63"],
        ["MobileViT-v2", "84.15", "86.49"],
        ["Ensemble", "87.37", "89.20"],
    ],
    x=0.85, y=1.48, w=6.10, h=2.25,
    col_widths=[2.10, 2.00, 2.00], size=13.5, row_height=0.45, bold_rows=(4,),
)
add_text(
    s, 0.85, 3.95, 6.10, 2.75,
    [
        {"text": "Best single model: 86.94%, 0.14 pt below the published 87.08%.", "size": 17, "space_after": 7},
        {"text": "The three-model probability ensemble reaches 87.37% / 89.20 macro-F1.", "size": 17, "space_after": 7},
        {"text": "One test image above the threshold; exact binomial p = 0.46. A point estimate, not a significant win.", "size": 17, "space_after": 7},
        {"text": "n = 467 held-out leaf images.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 4},
    ],
)
add_picture_fit(s, FIG / "fig08_four_class_vs_published.png", 7.30, 1.45, 5.60, 4.05)
caption(s, "Four-class accuracy vs the published 87.08%", 7.30, 5.62, 5.60, 10.5)

# ==========================================================================
# 15. FOUR VS SIX CLASSES
# ==========================================================================
s = content_slide("FOUR VS SIX CLASSES", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig07_six_vs_four.png", 0.90, 1.40, 5.50, 4.35)
caption(s, "Macro-F1 on the same models and split", 0.90, 5.80, 5.50, 10.5)
add_text(
    s, 6.85, 1.55, 5.95, 5.10,
    [
        {"text": "Same models, same split, same recipe; only the label set changes.", "size": 20, "space_after": 11},
        {"text": "Restoring Septoria and frog-eye costs 12.34\u201315.50 macro-F1 points (mean 13.61).", "size": 20, "space_after": 11},
        {"text": "The four-class task is easier because the two hardest classes are removed, not because the models improve.", "size": 20, "space_after": 11},
        {"text": "A matched-protocol description, not a causal estimate of adding two labels.", "size": 20, "italic": True, "color": GREY},
    ],
)

# ==========================================================================
# 16. UAV BENCHMARK
# ==========================================================================
s = content_slide("UAV BENCHMARK", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_table(
    s,
    [
        ["Model", "Accuracy (%)", "Macro-F1 (%)", "Errors"],
        ["ConvNeXt-T", "98.77", "99.00", "7"],
        ["Swin-T", "99.29", "99.43", "4"],
        ["MobileViT-v2", "99.47", "99.57", "3"],
    ],
    x=0.85, y=1.50, w=6.10, h=2.00,
    col_widths=[1.90, 1.55, 1.55, 1.10], size=13.5, row_height=0.40,
)
add_text(
    s, 0.85, 3.75, 6.10, 2.85,
    [
        {"text": "Swin 99.29% (4 errors); ConvNeXt 98.77% (7 errors).", "size": 16.5, "space_after": 7},
        {"text": "All 3 MobileViT errors are non-rust \u2192 rust; rust and healthy recall are 100%.", "size": 16.5, "space_after": 7},
        {"text": "n = 567 held-out UAV images; same 15-epoch recipe.", "size": 12, "italic": True, "color": MIDGREY, "space_before": 4},
    ],
)
add_text(
    s, 7.25, 1.45, 5.55, 5.00,
    [
        {"text": "99.47%", "size": 44, "bold": True, "color": NAVY, "line": 0.95},
        {"text": "MobileViT-v2 \u00b7 3 errors / 567", "size": 17, "bold": True, "space_before": 4},
        {"text": "Published: 99.30% (Shinde & Attar 2026) and 99.15% (Nath et al. 2026).", "size": 15, "space_before": 12},
        {"text": "Margins: +0.17 and +0.32 pt \u2014 one and two images.", "size": 15, "space_before": 8},
        {"text": "Exact binomial p = 0.44 and 0.29 \u2192 point estimate, not a significant improvement.", "size": 15, "space_before": 8},
        {"text": "A three-model UAV ensemble reaches 99.29%, so the single model is retained.", "size": 15, "space_before": 8},
    ],
)

# ==========================================================================
# 17. EDGE COST
# ==========================================================================
s = content_slide("EDGE COST", [], size=1)
s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
add_picture_fit(s, FIG / "fig09_edge_cost.png", 0.90, 1.50, 7.95, 4.55)
caption(s, "Parameters and FLOPs at 224 px", 0.90, 5.90, 7.95, 10.5)
add_text(
    s, 9.10, 1.55, 3.80, 5.10,
    [
        {"text": "MobileViT-v2: 4.39 M, 1.46 GFLOPs.", "size": 16, "space_after": 8},
        {"text": "ConvNeXt-T: 27.82 M, 4.47 GFLOPs.", "size": 16, "space_after": 8},
        {"text": "Swin-T: 27.52 M, 4.50 GFLOPs.", "size": 16, "space_after": 8},
        {"text": "6.3\u00d7 fewer parameters and 3.1\u00d7 fewer FLOPs.", "size": 16, "bold": True, "color": NAVY, "space_after": 8},
        {"text": "No latency claim: the timing routine tracked autograd, so its outputs describe size, not speed.", "size": 15, "italic": True, "color": GREY, "space_before": 4},
    ],
)

# ==========================================================================
# 18. DISCUSSION
# ==========================================================================
s = content_slide(
    "DISCUSSION",
    [
        "Six classes are materially harder: 75.85 vs 88.86 macro-F1 for the same ConvNeXt-T.",
        "The architecture ranking is weak: intervals overlap and seed means differ by one to two points, reversing at seed 44.",
        "Published margins are real but tiny: +0.29 pt on leaf, +0.17 pt on UAV \u2014 one to two images, p = 0.46 / 0.44.",
        "Residual leaf error is label and lesion ambiguity among rust, Septoria and frog-eye, not model capacity.",
        "UAV and leaf imagery are different tasks: field-level patterns separate cleanly; individual lesions do not.",
        "MobileViT's size advantage does not give it a consistent accuracy advantage on the harder task.",
    ],
    size=20, line=1.08, space_before=6,
)

# ==========================================================================
# 19. LIMITATIONS
# ==========================================================================
s = content_slide(
    "LIMITATIONS",
    [
        "One dataset, one region, one fixed partition; no external test set.",
        "Small test folds: 554 leaf, 467 four-class, 567 UAV; margins of one or two images.",
        "Only six-class runs were repeated over three seeds; four-class and UAV are single-seed.",
        "15-epoch budget, no hyperparameter search or TTA; scores are not the best attainable.",
        "No lesion masks or severity labels; frog-eye is 169 local vs 222 reported.",
        "No inference-only timing or deployment benchmark, so no latency or edge-readiness claim.",
    ],
    size=22, line=1.12, space_before=9,
)

# ==========================================================================
# 20. CONCLUSION & FUTURE WORK
# ==========================================================================
s = content_slide(
    "CONCLUSION & FUTURE WORK",
    [
        "Full six-class leaf benchmark: ConvNeXt-T 77.62% accuracy, 75.85 macro-F1 on 554 held-out images.",
        "Matched four-class ensemble: 87.37%, one image above the published 87.08% (p = 0.46).",
        "UAV: MobileViT-v2 99.47% with 3 errors in 567, above 99.30% and 99.15% (p = 0.44 / 0.29).",
        "Three architectures are comparable within noise; the dataset and label ambiguity, not the backbone, set the ceiling.",
        "Next: repeated splits and seeds, lesion-level labels, severity grading, inference-only timing, INT8 phone benchmark.",
    ],
    size=21, line=1.10, space_before=8,
)

# ==========================================================================
# REFERENCES (reuse the template's reference slide)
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
        "7. Mehta, S., & Rastegari, M. (2023). ",
        "Separable self-attention for mobile vision transformers. ",
        "Transactions on Machine Learning Research. ",
        "https://arxiv.org/abs/2206.02680",
        "https://scholar.google.com/scholar?q=Separable+Self-Attention+for+Mobile+Vision+Transformers",
    ),
]

ref_body = ref_slide.placeholders[1]
tf = ref_body.text_frame
tf.word_wrap = True
tf.clear()
for i, (authors, title, venue, link, scholar) in enumerate(refs):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 1.0
    p.space_before = Pt(0)
    p.space_after = Pt(6)
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", "0")
    pPr.set("indent", "0")
    if pPr.find(qn("a:buNone")) is None:
        pPr.append(etree.Element(qn("a:buNone")))
    r = p.add_run(); r.text = authors
    r.font.name = FONT; r.font.size = Pt(14); r.font.color.rgb = BLACK
    r = p.add_run(); r.text = title
    r.font.name = FONT; r.font.size = Pt(14); r.font.color.rgb = BLACK
    r = p.add_run(); r.text = venue
    r.font.name = FONT; r.font.size = Pt(14); r.font.italic = True; r.font.color.rgb = BLACK
    r = p.add_run(); r.text = "DOI" if link.startswith("https://doi") else "arXiv"
    r.font.name = FONT; r.font.size = Pt(14); r.font.color.rgb = NAVY
    r.hyperlink.address = link
    r = p.add_run(); r.text = "  \u00b7  Google Scholar"
    r.font.name = FONT; r.font.size = Pt(14); r.font.color.rgb = NAVY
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
prs.core_properties.title = "Deep Learning-Based Detection and Classification of Bean Leaf Diseases"
prs.core_properties.subject = "B.Tech Title Defense Presentation 2026-27"
prs.core_properties.author = "Priti Priyadarshani; Rahul Kumar Panda; Subhasish Sahu; Asish Choudhury"
prs.core_properties.comments = "Built from the NIST University minor Title Defense template; results from the MHsoy2 manuscript."

prs.save(str(DST))
print("saved", DST)
print("slides", len(prs.slides))
for i, s in enumerate(prs.slides, 1):
    print(i, s.shapes.title.text if s.shapes.title is not None else "(no title)")
