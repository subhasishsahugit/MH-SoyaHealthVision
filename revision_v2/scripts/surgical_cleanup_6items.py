import re
import shutil
import zipfile
from copy import deepcopy
from pathlib import Path

import pandas as pd
import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


ROOT = Path(r"D:\MHsoy2")
FINAL = ROOT / "final_submission"
RES = ROOT / "revision_v2" / "results"
COMP_DIR = RES / "composite_figs"
DESK = Path(r"C:\Users\NITRO\Desktop")
DESK_FIN = DESK / "FINAL_SUBMISSION"
SUB = DESK / "MH_SoyaHealthVision_SUBMISSION"
ZIP_PATH = DESK / "MH_SoyaHealthVision_SUBMISSION.zip"

SRC_DOCX = FINAL / "Soybean_Leaf_Disease_FINAL.docx"


def set_para_text_preserve_fmt(p, new_text, bold=False, italic=False, size_pt=None, font_name="Times New Roman"):
    pPr = p._p.pPr
    for child in list(p._p):
        if child is not pPr:
            p._p.remove(child)
    r = p.add_run(new_text)
    r.bold = bold
    r.italic = italic
    r.font.name = font_name
    if size_pt is not None:
        r.font.size = Pt(size_pt)
    return r


def make_caption_above_style(p):
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def merge_row_cells(row):
    merged = row.cells[0].merge(row.cells[-1])
    for p in merged.paragraphs:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return merged


def rebuild_omml_math_eq(cell_tc, omml_inner_xml: str):
    p = cell_tc.xpath(".//w:p")[0]
    pPr = p.find(qn("w:pPr"))
    for child in list(p):
        if child is not pPr:
            p.remove(child)
    m_el = parse_xml(
        f'<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<m:oMath>{omml_inner_xml}</m:oMath></m:oMathPara>'
    )
    p.append(m_el)


def mr(text: str, sty: str | None = None, preserve_space: bool = False) -> str:
    sty_xml = f'<m:rPr><m:sty m:val="{sty}"/></m:rPr>' if sty else ""
    sp = ' xml:space="preserve"' if (preserve_space or text.startswith(" ") or text.endswith(" ")) else ""
    t_esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        f'<m:r>{sty_xml}'
        f'<w:rPr><w:rFonts w:ascii="Cambria Math" w:eastAsia="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr>'
        f'<m:t{sp}>{t_esc}</m:t></m:r>'
    )


def msub(base_xml: str, sub_xml: str) -> str:
    return f'<m:sSub><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub></m:sSub>'


def msubsup(base_xml: str, sub_xml: str, sup_xml: str) -> str:
    return f'<m:sSubSup><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub><m:sup>{sup_xml}</m:sup></m:sSubSup>'


def mnary_sum_under(sub_xml: str, expr_xml: str) -> str:
    return (
        f'<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/><m:supHide m:val="1"/></m:naryPr>'
        f'<m:sub>{sub_xml}</m:sub><m:sup/><m:e>{expr_xml}</m:e></m:nary>'
    )


def mdelim(inner_xml: str, beg: str = "(", end: str = ")") -> str:
    return f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'


def mfrac(num_xml: str, den_xml: str) -> str:
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'


def mfunc(fname_xml: str, arg_xml: str) -> str:
    return f'<m:func><m:fName>{fname_xml}</m:fName><m:e>{arg_xml}</m:e></m:func>'


def main():
    doc = docx.Document(str(SRC_DOCX))

    # ------------------------------------------------------------------
    # 1. FIX CITATIONS & PROSE TYPOS BEFORE BODY PARAGRAPH INDEX SHIFTS
    # ------------------------------------------------------------------
    # Page 1 (P005): remove back-to-back (Mohanty et al., 2026)
    p5_old = "and reported more than 87% accuracy on four easier classes (Mohanty et al., 2026). Those leaf benchmarks also omitted cross-class exact duplicate filtering, camera EXIF audits, capture-date separation, probability calibration, and zero-shot external validation across independent cameras (Mohanty et al., 2026)."
    p5_new = "and reported more than 87% accuracy on four easier classes (Mohanty et al., 2026). However, that study also omitted cross-class exact duplicate filtering, camera EXIF audits, capture-date separation, probability calibration, and zero-shot external validation across independent cameras."
    for p in doc.paragraphs:
        if p5_old in p.text:
            for r in p.runs:
                if " (Mohanty et al., 2026)" in r.text or "Those leaf benchmarks" in r.text:
                    pass
            set_para_text_preserve_fmt(p, p.text.replace(p5_old, p5_new), size_pt=11)

    # Section 2 (P008): clean PMC13439456
    for p in doc.paragraphs:
        if "(Mohanty et al., 2026; PMC13439456)" in p.text:
            set_para_text_preserve_fmt(p, p.text.replace("(Mohanty et al., 2026; PMC13439456)", "(Mohanty et al., 2026)"), size_pt=11)

    # Page 12 (P044): leaf6 ConvNeXt-Tiny -> six-class ConvNeXt-Tiny
    for p in doc.paragraphs:
        if "leaf6 ConvNeXt-Tiny" in p.text:
            set_para_text_preserve_fmt(p, p.text.replace("leaf6 ConvNeXt-Tiny", "six-class ConvNeXt-Tiny"), size_pt=11)

    # Yadav (2023) -> Yadav et al. (2023) across prose and Table 11 (T13)
    for p in doc.paragraphs:
        if "Yadav (2023)" in p.text:
            set_para_text_preserve_fmt(p, p.text.replace("Yadav (2023)", "Yadav et al. (2023)"), size_pt=11)
    for row in doc.tables[13].rows:
        for cell in row.cells:
            for cp in cell.paragraphs:
                if "Yadav (2023)" in cp.text:
                    set_para_text_preserve_fmt(cp, cp.text.replace("Yadav (2023)", "Yadav et al. (2023)"), size_pt=8.4)

    # Section 6.2 & Table 12 (P089, P090, T14): add Government of Odisha (2025) separately for 2023-24 stats
    for p in doc.paragraphs:
        if "Total Oilseeds 548.98 '000 ha" in p.text or "mean Total Oilseeds yield" in p.text:
            pass
    for p in doc.paragraphs:
        if p.text.startswith("Table 12 lists the soil groups"):
            set_para_text_preserve_fmt(
                p,
                "Table 12 lists the soil groups on which rainfed kharif soybean is cultivated in Odisha and the districts where each group occurs (Orissa Review, 2005). For scale, all-India soybean area reached 12.27 million ha and production 12.99 million tonnes in 2021–22 (fourth advance estimates), with Odisha grouped under \"Others\" in national state tables (Directorate of Economics and Statistics, 2023). Official Odisha Agriculture Statistics volumes tabulate individual district breakdowns only for major oilseeds (groundnut, sesamum, castor, niger, sunflower, safflower, linseed, and mustard) and Total Oilseeds; soybean rounds to 0.00 million tonnes in DES state tables and is omitted from per-district allocations, as confirmed in both the five-decade compilation (Government of Odisha, 2020) and the 2023–24 state oilseed series (Government of Odisha, 2025). Table 12 therefore compiles district-level cultivated land by topography and Kharif irrigation ('000 ha; Government of Odisha, 2020), mean Total Oilseeds yields (kg/ha, 2006–2019; Pal et al., 2025), and the 2023–24 state Total Oilseeds benchmark (Government of Odisha, 2025).",
                size_pt=11,
            )
        elif p.text.startswith("Table 12:"):
            set_para_text_preserve_fmt(
                p,
                "Table 12: Soil groups, cultivated land topography, Kharif irrigation, and Total Oilseeds yields across Odisha districts relevant to rainfed kharif soybean (Orissa Review, 2005; Government of Odisha, 2020; Pal et al., 2025; Directorate of Economics and Statistics, 2023; Government of Odisha, 2025).",
                italic=True,
                size_pt=9.5,
            )
    # Update Table 12 last row r7c3 explicitly citing (Government of Odisha, 2025)
    t12 = doc.tables[14]
    t12_last_txt = (
        "6,180 '000 ha total cultivated (2,914 highland, 1,755 medium, 1,511 lowland; 3,648 Kharif irrigated; Government of Odisha, 2020); "
        "Total Oilseeds 548.98 '000 ha / 601.84 '000 t in 2023–24 (Government of Odisha, 2025), with soybean unallocated at district level (0.00 Mt rounded in state tables)."
    )
    set_para_text_preserve_fmt(t12.rows[-1].cells[-1].paragraphs[0], t12_last_txt, size_pt=7.8)

    # ------------------------------------------------------------------
    # 2. FIX TABLE 2 ('10 Win. Editor'), TABLE 6 (HEADERS/MERGE/WIDTH), TABLE 9 (FOLD-0 RES-HNSR + MERGE)
    # ------------------------------------------------------------------
    # Table 2 (T01): 10 WinEditor -> 10 Win. Editor
    t2 = doc.tables[1]
    for row in t2.rows:
        for cell in row.cells:
            for cp in cell.paragraphs:
                if "WinEditor" in cp.text:
                    set_para_text_preserve_fmt(cp, cp.text.replace("WinEditor", "Win. Editor"), size_pt=9.5)

    # Table 6 (T08, Landscape): update headers Params (M) & FP16 (ms), widen p_raw (p_holm), merge Post-hoc Diag row
    t6 = doc.tables[8]
    t6_widths_in = [1.30, 0.42, 0.72, 0.50, 0.50, 0.52, 0.58, 0.50, 0.50, 0.62, 0.62, 0.58, 0.72, 1.46]
    # Sum = 9.54 in (fits 11.0 - 1.4 = 9.60 in landscape cleanly!)
    for old_g in t6._tbl.findall(qn("w:tblGrid")):
        t6._tbl.remove(old_g)
    new_grid6 = OxmlElement("w:tblGrid")
    for w_in in t6_widths_in:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w_in * 1440))))
        new_grid6.append(gc)
    t6._tbl.insert(1, new_grid6)

    for ri, row in enumerate(t6.rows):
        for ci, cell in enumerate(row.cells):
            cell.width = Inches(t6_widths_in[ci])
    # Update header names
    h_p2 = t6.rows[0].cells[2].paragraphs[0]
    set_para_text_preserve_fmt(h_p2, "Params (M)", bold=True, size_pt=9.0)
    h_p12 = t6.rows[0].cells[12].paragraphs[0]
    set_para_text_preserve_fmt(h_p12, "FP16 (ms)", bold=True, size_pt=9.0)
    # Center align header row cells cleanly
    for ci in range(len(t6.columns)):
        t6.rows[0].cells[ci].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    # Format 3.2e-15 (2.5e-14) with 9pt so zero wrapping occurs
    p_conv2 = t6.rows[9].cells[13].paragraphs[0]
    set_para_text_preserve_fmt(p_conv2, "3.2e-15 (2.5e-14)", size_pt=8.8)
    # Merge Post-hoc Diag row r10 across all 14 columns
    if len(set(id(c._tc) for c in t6.rows[10].cells)) > 1:
        m10 = merge_row_cells(t6.rows[10])
        set_para_text_preserve_fmt(m10.paragraphs[0], "Post-hoc Learning-Rate Diagnostic Check", bold=True, italic=True, size_pt=9.0)

    # Table 9 (T11): Read exact Fold-0 Res-HNSR from cv_residual_hnsr_5fold.csv
    df_rh = pd.read_csv(RES / "cv_residual_hnsr_5fold.csv")
    f0_rh = df_rh[(df_rh["Fold"] == 0) & (df_rh["Arch"] == "convnext_tiny")].iloc[0]

    t9 = doc.tables[11]
    # Current r3: Flat Control (448 px) -> clean last cell 'p = 0.349 vs. 320'
    set_para_text_preserve_fmt(t9.rows[3].cells[7].paragraphs[0], "p = 0.349 vs. 320", size_pt=8.5)
    t9.rows[3].cells[7].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    # Current r4: Hard-HNSR (Fold 0) -> fix last cell 'p = 0.044 vs. Flat 448'
    set_para_text_preserve_fmt(t9.rows[4].cells[7].paragraphs[0], "p = 0.044 vs. Flat 448", size_pt=8.5)
    t9.rows[4].cells[7].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Check if Fold-0 Res-HNSR row already exists; if not, insert right after r4 (index 4 -> insert before index 5)
    has_f0_res = any("Res-HNSR (Fold 0)" in row.cells[0].text for row in t9.rows)
    if not has_f0_res:
        # Clone row 4 XML and insert directly below r4
        new_tr = deepcopy(t9.rows[4]._tr)
        t9.rows[4]._tr.addnext(new_tr)
        new_row_vals = [
            "ConvNeXt-T Res-HNSR (Fold 0)",
            f"{f0_rh['ResNLL_Acc']:.2f}",
            f"{f0_rh['ResNLL_F1']:.2f}",
            f"{f0_rh['ResNLL_Rust']:.2f}",
            f"{f0_rh['ResNLL_Sept']:.2f}",
            f"{f0_rh['ResNLL_Frog']:.2f}",
            f"{f0_rh['ResNLL_ECE']:.4f}",
            "p = 0.072 vs. Flat 448",
        ]
        inserted_row = t9.rows[5]
        for ci, val in enumerate(new_row_vals):
            cp = inserted_row.cells[ci].paragraphs[0]
            cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
            set_para_text_preserve_fmt(cp, val, bold=(ci == 0), size_pt=8.5)

    # Merge both divider rows in Table 9 ('Fold-0 Resolution Control' at idx 1 and '5-Fold Group CV' at idx 6)
    for row in t9.rows:
        txt0 = row.cells[0].text.strip()
        if txt0.startswith(("Fold-0 Resolution", "5-Fold Group CV")):
            if len(set(id(c._tc) for c in row.cells)) > 1:
                m_div = merge_row_cells(row)
                set_para_text_preserve_fmt(m_div.paragraphs[0], txt0, bold=True, italic=True, size_pt=8.5)

    # ------------------------------------------------------------------
    # 3. FIX EQUATIONS (2), (3), (4) FORMATTING & MATH CLARITY (T04, T05, P035)
    # ------------------------------------------------------------------
    # Widen middle column of T03, T04, T05 so = { never wraps to a new line
    for eq_tbl in (doc.tables[3], doc.tables[4], doc.tables[5]):
        eq_widths = [0.35, 6.20, 0.40]
        for old_g in eq_tbl._tbl.findall(qn("w:tblGrid")):
            eq_tbl._tbl.remove(old_g)
        ng = OxmlElement("w:tblGrid")
        for w_in in eq_widths:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_in * 1440))))
            ng.append(gc)
        eq_tbl._tbl.insert(1, ng)
        for row in eq_tbl.rows:
            for ci, w_in in enumerate(eq_widths):
                row.cells[ci].width = Inches(w_in)

    # Equation (2) clean OMML (compact eqArr without maxDist stretching so = { stays on one line)
    pA_c = msub(mr("p"), mr("A")) + mr("(c|x)")
    pB_c = msub(mr("p"), mr("B")) + mr("(c|x)")
    pA_s = msub(mr("p"), mr("A")) + mr("(s|x)")
    sum_mass = mdelim(mnary_sum_under(mr("s ∈ S"), pA_s))
    eq2_cases = (
        f'<m:d><m:dPr><m:begChr m:val="{{"/><m:endChr m:val=""/></m:dPr>'
        f'<m:e><m:eqArr>'
        f'<m:e>{pA_c}{mr(", ", preserve_space=True)}{mr("for ", sty="p", preserve_space=True)}{mr("c ∉ S")}</m:e>'
        f'<m:e>{sum_mass}{mr(" ", preserve_space=True)}{pB_c}{mr(", ", preserve_space=True)}{mr("for ", sty="p", preserve_space=True)}{mr("c ∈ S")}</m:e>'
        f'</m:eqArr></m:e></m:d>'
    )
    eq2_xml = msub(mr("p"), mr("Hard", sty="p")) + mr("(c|x) = ") + eq2_cases
    rebuild_omml_math_eq(doc.tables[4].rows[0].cells[1]._tc, eq2_xml)

    # Equation (3) unambiguous bold vector p_A(S|x) + s in S beneath Sigma
    # Placing bold p_A(S|x) / sum_{s in S} p_A(s|x) inside mdelim avoids nested built-up m:f compression so s in S sits beneath Sigma!
    lhs3 = mfunc(mr("log", sty="p"), msubsup(mr("p", sty="b"), mr("S"), mr("(res)", sty="p")) + mr("(x)"))
    pA_S_bold = msub(mr("p", sty="b"), mr("A")) + mr("(S|x)")
    norm_inner = pA_S_bold + mr(" / ", preserve_space=True) + mnary_sum_under(mr("s ∈ S"), pA_s)
    term3a = mr("α · ", preserve_space=True) + mfunc(mr("log", sty="p"), mdelim(norm_inner))
    zB_over_TB = mfrac(msub(mr("z", sty="b"), mr("B")) + mr("(x)"), msub(mr("T"), mr("B")))
    term3b = mr(" + (1 − α) · ", preserve_space=True) + mfunc(mr("log", sty="p"), mr("softmax", sty="p") + mdelim(zB_over_TB))
    eq3_xml = lhs3 + mr(" = ", preserve_space=True) + term3a + term3b
    rebuild_omml_math_eq(doc.tables[5].rows[0].cells[1]._tc, eq3_xml)

    # Equation (4) compact OMML without maxDist stretching so = { stays aligned on one line
    softmax_arg = mfunc(mr("log", sty="p"), msubsup(mr("p", sty="b"), mr("S"), mr("(res)", sty="p")) + mr("(x)"))
    softmax_c = msub(mr("softmax", sty="p") + mdelim(softmax_arg), mr("c"))
    eq4_cases = (
        f'<m:d><m:dPr><m:begChr m:val="{{"/><m:endChr m:val=""/></m:dPr>'
        f'<m:e><m:eqArr>'
        f'<m:e>{sum_mass}{mr(" · ", preserve_space=True)}{softmax_c}{mr(", ", preserve_space=True)}{mr("for ", sty="p", preserve_space=True)}{mr("c ∈ S")}</m:e>'
        f'<m:e>{pA_c}{mr(", ", preserve_space=True)}{mr("for ", sty="p", preserve_space=True)}{mr("c ∉ S")}</m:e>'
        f'</m:eqArr></m:e></m:d>'
    )
    eq4_xml = msub(mr("p"), mr("Res", sty="p")) + mr("(c|x) = ") + eq4_cases
    rebuild_omml_math_eq(doc.tables[5].rows[1].cells[1]._tc, eq4_xml)

    # Make P035 prose match bold vectors cleanly
    p35 = doc.paragraphs[35]
    # Replace inline oMath p_A(S|x), z_B(x), log p_S^(res)(x) inside P035? Leaving P035 readable and clean (no broken runs) is great; bolding p_A(S|x) text run if plain text or leaving P035 intact
    # ------------------------------------------------------------------
    # 4. FIX P052 / P053 SECTION BREAKS SO LAST LINE NEVER STRETCHES & MOVE ALL 15 TABLE CAPTIONS ABOVE TABLES
    # ------------------------------------------------------------------
    # Detach <w:sectPr> from P052 onto an empty transition paragraph AFTER P052
    p52 = doc.paragraphs[52]
    sect52 = p52._p.pPr.find(qn("w:sectPr")) if p52._p.pPr is not None else None
    if sect52 is not None:
        p52._p.pPr.remove(sect52)
        p_br52 = OxmlElement("w:p")
        pPr_br52 = OxmlElement("w:pPr")
        sp_br52 = OxmlElement("w:spacing")
        sp_br52.set(qn("w:before"), "0"); sp_br52.set(qn("w:after"), "0")
        pPr_br52.append(sp_br52)
        pPr_br52.append(sect52)
        p_br52.append(pPr_br52)
        p52._p.addnext(p_br52)

    # Detach <w:sectPr> from P053 (Table 6 caption) onto an empty transition paragraph AFTER Table 6 (T08)
    p53 = doc.paragraphs[53]
    sect53 = p53._p.pPr.find(qn("w:sectPr")) if p53._p.pPr is not None else None
    if sect53 is not None:
        p53._p.pPr.remove(sect53)
        p_br53 = OxmlElement("w:p")
        pPr_br53 = OxmlElement("w:pPr")
        sp_br53 = OxmlElement("w:spacing")
        sp_br53.set(qn("w:before"), "0"); sp_br53.set(qn("w:after"), "0")
        pPr_br53.append(sp_br53)
        pPr_br53.append(sect53)
        p_br53.append(pPr_br53)
        doc.tables[8]._tbl.addnext(p_br53)

    # Move ALL Table 1..14 captions ABOVE their respective tables (Table 15 is already above T17)
    # Build (tbl_element, caption_p_element) pairs before mutating tree order
    body = doc.element.body
    children = list(body)
    tbl_cap_pairs = []
    for idx_c, el in enumerate(children):
        if el.tag.endswith("}tbl"):
            # Look at the immediately following paragraph; if it's a Table N: caption, pair them
            if idx_c + 1 < len(children) and children[idx_c + 1].tag.endswith("}p"):
                nxt = children[idx_c + 1]
                nxt_txt = "".join(nxt.itertext()).strip()
                if re.match(r"^Table\s+\d+:", nxt_txt):
                    tbl_cap_pairs.append((el, nxt))
            # Check Table 6 which now has p_br53 inserted right after el!
            elif idx_c + 2 < len(children) and children[idx_c + 2].tag.endswith("}p"):
                nxt2 = children[idx_c + 2]
                nxt2_txt = "".join(nxt2.itertext()).strip()
                if re.match(r"^Table\s+6:", nxt2_txt):
                    tbl_cap_pairs.append((el, nxt2))

    for tbl_el, cap_el in tbl_cap_pairs:
        body.remove(cap_el)
        tbl_el.addprevious(cap_el)

    # Ensure EVERY table caption (Table 1..Table 15) has consistent ABOVE styling + keep_with_next = True
    for p in doc.paragraphs:
        if re.match(r"^Table\s+\d+:", p.text.strip()):
            make_caption_above_style(p)
            # Bold "Table N:" and italicize title cleanly
            cap_txt = p.text.strip()
            ci = cap_txt.find(":")
            pPr = p._p.pPr
            for ch in list(p._p):
                if ch is not pPr:
                    p._p.remove(ch)
            rb = p.add_run(cap_txt[: ci + 1])
            rb.bold = True; rb.italic = False; rb.font.name = "Times New Roman"; rb.font.size = Pt(9.5)
            ri = p.add_run(cap_txt[ci + 1 :])
            ri.bold = False; ri.italic = True; ri.font.name = "Times New Roman"; ri.font.size = Pt(9.5)

    # Keep header row attached to body rows across all data tables (skip equation tables T03, T04, T05)
    for ti, tbl in enumerate(doc.tables):
        if ti in (3, 4, 5):
            continue
        r0_trPr = tbl.rows[0]._tr.get_or_add_trPr()
        if r0_trPr.find(qn("w:tblHeader")) is None:
            r0_trPr.append(OxmlElement("w:tblHeader"))
        for row in tbl.rows:
            trPr = row._tr.get_or_add_trPr()
            if trPr.find(qn("w:cantSplit")) is None:
                trPr.append(OxmlElement("w:cantSplit"))
        for cell in tbl.rows[0].cells:
            for cp in cell.paragraphs:
                cp.paragraph_format.keep_with_next = True

    # ------------------------------------------------------------------
    # 5. REPLACE SPLIT MULTI-PANEL FIGURES WITH SINGLE COMPACT COMPOSITES (keep_with_next = True)
    # ------------------------------------------------------------------
    # Identify each Figure N: caption in doc and replace preceding image paragraphs cleanly
    fig_widths = {
        1: 5.8,   # 3-panel 2+1
        2: 6.5,   # single
        3: 5.8,   # 3-panel 2+1
        4: 6.7,   # 2-panel side-by-side
        5: 6.7,   # 2-panel side-by-side
        6: 6.7,   # 2-panel side-by-side
        7: 6.7,   # 2-panel side-by-side
        8: 5.8,   # 3-panel 2+1
        9: 6.7,   # 2-panel side-by-side
        10: 6.5,  # single
        11: 5.8,  # 3-panel 2+1
        12: 6.6,  # single 2-panel composite
    }
    comp_files = {
        1: COMP_DIR / "fig01_comp.png",
        3: COMP_DIR / "fig03_comp.png",
        4: COMP_DIR / "fig04_comp.png",
        5: COMP_DIR / "fig05_comp.png",
        6: COMP_DIR / "fig06_comp.png",
        7: COMP_DIR / "fig07_comp.png",
        8: COMP_DIR / "fig08_comp.png",
        9: COMP_DIR / "fig09_comp.png",
        11: COMP_DIR / "fig11_comp.png",
    }

    # Walk XML paragraphs to replace preceding consecutive image-only paragraphs cleanly
    p_els = [el for el in body if el.tag.endswith("}p")]
    for idx_p, pel in enumerate(p_els):
        ptxt = "".join(pel.itertext()).strip()
        m_fig = re.match(r"^Figure\s+(\d+):", ptxt)
        if not m_fig:
            continue
        fnum = int(m_fig.group(1))
        # Collect contiguous preceding image paragraphs
        img_pels = []
        back = idx_p - 1
        while back >= 0:
            prev_el = p_els[back]
            if len(prev_el.xpath('.//*[local-name()="blip"]')) > 0 and "".join(prev_el.itertext()).strip() == "":
                img_pels.append(prev_el)
                back -= 1
            else:
                break
        img_pels.reverse()
        if not img_pels:
            continue

        # Ensure keep_with_next on caption = False (next text can break cleanly), and keep_with_next on image = True!
        if fnum in comp_files:
            # Remove extra image paragraphs, keep img_pels[0], and populate with single compact composite PNG
            for extra in img_pels[1:]:
                body.remove(extra)
            first_p = docx.text.paragraph.Paragraph(img_pels[0], doc)
            pPr = first_p._p.pPr
            for ch in list(first_p._p):
                if ch is not pPr:
                    first_p._p.remove(ch)
            first_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            first_p.paragraph_format.keep_with_next = True
            first_p.paragraph_format.space_before = Pt(4)
            first_p.paragraph_format.space_after = Pt(2)
            first_p.add_run().add_picture(str(comp_files[fnum]), width=Inches(fig_widths[fnum]))
        else:
            # Single-image figures (2, 10, 12): enforce keep_with_next = True
            for ip in img_pels:
                fp = docx.text.paragraph.Paragraph(ip, doc)
                fp.paragraph_format.keep_with_next = True

    # ------------------------------------------------------------------
    # 6. FIX REFERENCES IN SECTION References
    # ------------------------------------------------------------------
    ref_heading_idx = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "References")
    refs = []
    for p in doc.paragraphs[ref_heading_idx + 1 :]:
        t = p.text.strip()
        if not t:
            continue
        if t.startswith("Pal, B.,"):
            t = "Pal, P. P., Nayak, P. P., Mahanta, B., & Mallick, R. K. (2025). Agricultural productivity in Odisha: A comparison between coastal and non-coastal districts. Food and Agri Economics Review, 5(1), 15–23. https://doi.org/10.26480/faer.01.2025.15.23"
        elif t.startswith("Priyadarshini, P.,"):
            t = "Priyadarshini, S., Nath, S. K., Sarangi, D., & Mohanty, S. K. (2025). Yield assessment of finger millet (Eleusine coracana L.) variety Arjun in Ganjam district, Odisha, India. e-planet, 23(1), 47–50."
        elif t.startswith("Yadav, D. L."):
            t = "Yadav, D. L., Singh, P., Jadon, C. K., & Meena, H. (2023). Evaluation of new generation molecules against frogeye leaf spot and pod blight disease in soybean under field condition. Pesticide Science and Pest Control, 2(1). https://doi.org/10.58489/2833-0943/017"
        elif t.startswith("Government of Odisha. (2025)"):
            continue
        refs.append(t)

    refs.append(
        "Government of Odisha. (2025). Odisha agriculture statistics 2023–24. Directorate of Agriculture and Food Production, Government of Odisha."
    )
    refs = sorted(set(refs), key=lambda s: s.lower())

    for rp in list(doc.paragraphs[ref_heading_idx + 1 :]):
        rp._p.getparent().remove(rp._p)
    for rt in refs:
        nr = doc.add_paragraph()
        nr.paragraph_format.space_before = Pt(0)
        nr.paragraph_format.space_after = Pt(2)
        nr.paragraph_format.left_indent = Inches(0.25)
        nr.paragraph_format.first_line_indent = Inches(-0.25)
        set_para_text_preserve_fmt(nr, rt, size_pt=9.5)

    # Ensure zero yellow highlights anywhere
    hl_cnt = 0
    for p in doc.paragraphs:
        for r in p.runs:
            if r._r.rPr is not None:
                for h in r._r.rPr.findall(qn("w:highlight")):
                    r._r.rPr.remove(h); hl_cnt += 1
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if r._r.rPr is not None:
                            for h in r._r.rPr.findall(qn("w:highlight")):
                                r._r.rPr.remove(h); hl_cnt += 1

    # Save master clean DOCX
    docx_out = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
    doc.save(str(docx_out))

    # Re-export main_final.pdf via MS Word COM
    import win32com.client
    pdf_out = FINAL / "main_final.pdf"
    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    wdoc = word.Documents.Open(str(docx_out.resolve()))
    wdoc.Repaginate()
    pdf_pages = wdoc.ComputeStatistics(2)
    wdoc.SaveAs(str(pdf_out.resolve()), FileFormat=17)
    wdoc.Close(False)
    word.Quit()

    # Save cleaned Soybean_Paper_with_Odisha_District_Map.docx + .pdf on Desktop AND sync FINAL_SUBMISSION & MH_SoyaHealthVision_SUBMISSION
    shutil.copy2(docx_out, DESK / "Soybean_Paper_with_Odisha_District_Map.docx")
    shutil.copy2(pdf_out, DESK / "Soybean_Paper_with_Odisha_District_Map.pdf")
    for dst in (DESK_FIN, SUB / "01_manuscript"):
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(docx_out, dst / "Soybean_Leaf_Disease_FINAL.docx")
        shutil.copy2(pdf_out, dst / "main_final.pdf")

    for pc in SUB.rglob("__pycache__"):
        if pc.is_dir():
            shutil.rmtree(pc)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(SUB.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=str(Path("MH_SoyaHealthVision_SUBMISSION") / f.relative_to(SUB)))
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zip_ok = (zf.testzip() is None)

    # Automated verification directly on saved DOCX + PDF
    d_chk = docx.Document(str(docx_out))
    hl_left = sum(
        len(r._r.rPr.findall(qn("w:highlight")))
        for p in d_chk.paragraphs for r in p.runs if r._r.rPr is not None
    ) + sum(
        len(r._r.rPr.findall(qn("w:highlight")))
        for t in d_chk.tables for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs if r._r.rPr is not None
    )

    body_chk = d_chk.element.body
    cap_above_count = 0
    cap_below_count = 0
    ch = list(body_chk)
    for k, el in enumerate(ch):
        if el.tag.endswith("}tbl"):
            if k - 1 >= 0 and ch[k - 1].tag.endswith("}p") and re.match(r"^Table\s+\d+:", "".join(ch[k - 1].itertext()).strip()):
                cap_above_count += 1
            if k + 1 < len(ch) and ch[k + 1].tag.endswith("}p") and re.match(r"^Table\s+\d+:", "".join(ch[k + 1].itertext()).strip()):
                cap_below_count += 1

    all_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for row in t.rows for c in row.cells])
    ph_toks = ["[district figures", "[village name]", "[article title", "Global Agriculture", "scribd.com", "[[", "]]", "WinEditor", "leaf6 ConvNeXt-Tiny", "PMC13439456"]
    ph_left = {t: all_txt.count(t) for t in ph_toks if all_txt.count(t) > 0}

    # Check Table 9 Fold-0 Res-HNSR row
    t9_f0 = [r.cells[0].text for r in d_chk.tables[11].rows]
    t9_res_row = [[c.text.strip() for c in r.cells] for r in d_chk.tables[11].rows if "Res-HNSR (Fold 0)" in r.cells[0].text]

    # Check multi-panel image paragraphs remaining
    fig_imgs_counts = []
    p_lst = [el for el in body_chk if el.tag.endswith("}p")]
    for ip, pel in enumerate(p_lst):
        pt = "".join(pel.itertext()).strip()
        mf = re.match(r"^Figure\s+(\d+):", pt)
        if mf:
            cnt = 0
            bk = ip - 1
            while bk >= 0 and len(p_lst[bk].xpath('.//*[local-name()="blip"]')) > 0 and "".join(p_lst[bk].itertext()).strip() == "":
                cnt += 1; bk -= 1
            fig_imgs_counts.append((int(mf.group(1)), cnt))

    print(f"Refs_Verified: Pal2025={'Pal, P. P.' in all_txt}, Priyadarshini2025={'Priyadarshini, S.' in all_txt}, Yadav2023={'Yadav, D. L., Singh, P.' in all_txt}, Jahagirdar2018={'10.5958/2229-4473.2018.00048.4' in all_txt}, GovOdisha2025={'Government of Odisha. (2025).' in all_txt}")
    print(f"Table9_Fold0_ResHNSR_Row: {t9_res_row}")
    print(f"Table_Captions_Unified: ABOVE={cap_above_count}/15 | BELOW={cap_below_count}")
    print(f"Fig_Panel_Counts (all must be 1): {fig_imgs_counts}")
    print(f"Updated_PDF_Pages: {pdf_pages} | Size_MB: {pdf_out.stat().st_size / (1024*1024):.2f}")
    print(f"Yellow_Highlights: {hl_left} | Unwanted_Tokens: {ph_left}")
    print(f"ZIP_Size_MB: {ZIP_PATH.stat().st_size / (1024*1024):.2f} | Zip_Integrity_OK: {zip_ok}")


if __name__ == "__main__":
    main()
