import re
import shutil
import zipfile
from copy import deepcopy
from pathlib import Path

import docx
import pymupdf
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


ROOT = Path(r"D:\MHsoy2")
FINAL = ROOT / "final_submission"
DOCX_PATH = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
PDF_PATH = FINAL / "main_final.pdf"
DESK = Path(r"C:\Users\NITRO\Desktop")
DESK_FIN = DESK / "FINAL_SUBMISSION"
SUB = DESK / "MH_SoyaHealthVision_SUBMISSION"
ZIP_PATH = DESK / "MH_SoyaHealthVision_SUBMISSION.zip"


def remove_borders(tbl):
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))


def make_2col_eq_table(doc, math_p_clone, eq_num_str):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    remove_borders(tbl)
    widths = [6.40, 0.50]
    for old_g in tbl._tbl.findall(qn("w:tblGrid")):
        tbl._tbl.remove(old_g)
    ng = OxmlElement("w:tblGrid")
    for w_in in widths:
        gc = OxmlElement("w:gridCol"); gc.set(qn("w:w"), str(int(round(w_in * 1440))))
        ng.append(gc)
    tbl._tbl.insert(1, ng)

    c0, c1 = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    c0.width = Inches(widths[0]); c1.width = Inches(widths[1])
    for c in (c0, c1):
        tcPr = c._tc.get_or_add_tcPr()
        va = tcPr.find(qn("w:vAlign"))
        if va is None:
            va = OxmlElement("w:vAlign"); tcPr.append(va)
        va.set(qn("w:val"), "center")

    # Populate c0 with deepcopied centered math paragraph (indented +0.50 in left to visually center across 6.90 in text width!)
    p0 = c0.paragraphs[0]
    c0._tc.remove(p0._p)
    p_m = deepcopy(math_p_clone)
    pPr = p_m.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr"); p_m.insert(0, pPr)
    jc = pPr.find(qn("w:jc"))
    if jc is None:
        jc = OxmlElement("w:jc"); pPr.append(jc)
    jc.set(qn("w:val"), "center")
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind"); pPr.append(ind)
    ind.set(qn("w:left"), "720")  # offset 0.50 in to balance 0.50 in right eq-number col!
    c0._tc.append(p_m)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(3); p1.paragraph_format.space_after = Pt(3)
    r1 = p1.add_run(eq_num_str)
    r1.font.name = "Times New Roman"; r1.font.size = Pt(11)
    return tbl


def main():
    doc = docx.Document(str(DOCX_PATH))

    # ------------------------------------------------------------------
    # 1. STRIP ANY <w:tblpPr> / <w:tblOverlap>, FIX TABLE 4 WIDTH (6.90 in), STRIP <w:w> CHAR SCALING
    # ------------------------------------------------------------------
    for tbl in doc.tables:
        tblPr = tbl._tbl.tblPr
        for tag in ("w:tblpPr", "w:tblOverlap"):
            for el in tblPr.findall(qn(tag)):
                tblPr.remove(el)
        # Deduplicate cantSplit in trPr
        for row in tbl.rows:
            trPr = row._tr.trPr
            if trPr is not None:
                cs = trPr.findall(qn("w:cantSplit"))
                for extra in cs[1:]:
                    trPr.remove(extra)

    # Remove <w:w> font width compression/expansion across all runs
    for el in list(doc.element.body.iter()):
        if el.tag.endswith("}w") and el.getparent().tag.endswith("}rPr"):
            el.getparent().remove(el)

    # Identify Table 4 dynamically (header == 'Model (Fold 0, Seed 42)')
    t4 = next(t for t in doc.tables if len(t.rows) == 4 and t.rows[0].cells[0].text.strip().startswith("Model (Fold 0"))
    t4_widths = [1.34, 1.38, 1.38, 1.40, 1.40]  # sum = 6.90 in = 9936 dxa
    tblW = t4._tbl.tblPr.find(qn("w:tblW"))
    if tblW is not None:
        tblW.set(qn("w:w"), "9936"); tblW.set(qn("w:type"), "dxa")
    for old_g in t4._tbl.findall(qn("w:tblGrid")):
        t4._tbl.remove(old_g)
    ng4 = OxmlElement("w:tblGrid")
    for w_in in t4_widths:
        gc = OxmlElement("w:gridCol"); gc.set(qn("w:w"), str(int(round(w_in * 1440))))
        ng4.append(gc)
    t4._tbl.insert(1, ng4)
    for row in t4.rows:
        for ci, w_in in enumerate(t4_widths):
            row.cells[ci].width = Inches(w_in)
            tcPr = row.cells[ci]._tc.get_or_add_tcPr()
            for tw in tcPr.findall(qn("w:tcW")):
                tw.set(qn("w:w"), str(int(round(w_in * 1440))))

    # Verify Table 4 caption sits directly above Table 4 and remove empty trailing paragraph below Table 4 if orphaned
    body = doc.element.body
    t4_el = t4._tbl
    nxt = t4_el.getnext()
    if nxt is not None and nxt.tag.endswith("}p") and "".join(nxt.itertext()).strip() == "":
        body.remove(nxt)
    for p in doc.paragraphs:
        if p.text.strip().startswith("Table 4:"):
            p.paragraph_format.keep_with_next = True

    # ------------------------------------------------------------------
    # 2. VERIFY SECTION 3 STRINGS EXACTLY (single-run normalize if needed)
    # ------------------------------------------------------------------
    for p in doc.paragraphs:
        if "Banawadi:" in p.text or "MH-SoyaHealthVision omits" in p.text:
            assert "17.3179823°N" in p.text and "17.293703°N," in p.text and "74.208238°E), Maharashtra" in p.text if "Banawadi:" in p.text else True

    # Identify Table 12, Table 13, Table 6 dynamically (safe whether 3 or 4 eq tables exist)
    t12 = next(t for t in doc.tables if t.rows[0].cells[0].text.strip().startswith("Soil group"))
    for ri, row in enumerate(t12.rows):
        for ci, cell in enumerate(row.cells):
            for p in cell.paragraphs:
                txt = " ".join(p.text.split())
                pPr = p._p.pPr
                for ch in list(p._p):
                    if ch is not pPr:
                        p._p.remove(ch)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(txt)
                r.font.name = "Times New Roman"
                r.font.size = Pt(8.0)
                if ri == 0:
                    r.bold = True
                    from docx.shared import RGBColor
                    r.font.color.rgb = RGBColor(255, 255, 255)
                elif ci == 0 and ri == len(t12.rows) - 1:
                    r.bold = True

    # Clean Table 13 r9c1 single-run verify 'MACS 1407 (104 days, 2.1 t/ha).'
    t13 = next(t for t in doc.tables if t.rows[0].cells[0].text.strip() == "Factor")
    for row in t13.rows[1:]:
        for cell in row.cells:
            for p in cell.paragraphs:
                txt = " ".join(p.text.split())
                pPr = p._p.pPr
                for ch in list(p._p):
                    if ch is not pPr:
                        p._p.remove(ch)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(txt)
                r.font.name = "Times New Roman"
                r.font.size = Pt(9.0)

    # Ensure Table 6 divider row r10 has single clean merged centered bold cell
    t6 = next(t for t in doc.tables if len(t.columns) == 14 and t.rows[0].cells[0].text.strip() == "Backbone")
    r10 = t6.rows[10]
    if len(set(id(c._tc) for c in r10.cells)) > 1:
        r10.cells[0].merge(r10.cells[-1])
    c10 = r10.cells[0]
    p10 = c10.paragraphs[0]
    p10.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ------------------------------------------------------------------
    # 4. REPLACE EQ (1), (2), (3), (4) TABLES WITH CLEAN SINGLE-ROW 2-COL BORDERLESS TABLES (IDEMPOTENT)
    # ------------------------------------------------------------------
    if not (len(doc.tables[3].rows) == 1 and len(doc.tables[3].columns) == 2 and len(doc.tables[5].rows) == 1):
        t_eq1, t_eq2, t_eq34 = doc.tables[3], doc.tables[4], doc.tables[5]
        math_p1 = t_eq1.rows[0].cells[1]._tc.xpath(".//w:p")[0]
        math_p2 = t_eq2.rows[0].cells[1]._tc.xpath(".//w:p")[0]
        math_p3 = t_eq34.rows[0].cells[1]._tc.xpath(".//w:p")[0]
        math_p4 = t_eq34.rows[1].cells[1]._tc.xpath(".//w:p")[0]

        new_eq1 = make_2col_eq_table(doc, math_p1, "(1)")
        new_eq2 = make_2col_eq_table(doc, math_p2, "(2)")
        new_eq3 = make_2col_eq_table(doc, math_p3, "(3)")
        new_eq4 = make_2col_eq_table(doc, math_p4, "(4)")

        t_eq1._tbl.addnext(new_eq1._tbl)
        body.remove(t_eq1._tbl)

        t_eq2._tbl.addnext(new_eq2._tbl)
        body.remove(t_eq2._tbl)

        t_eq34._tbl.addnext(new_eq4._tbl)
        t_eq34._tbl.addnext(new_eq3._tbl)
        body.remove(t_eq34._tbl)

    # Save master DOCX & export PDF via MS Word COM
    doc.save(str(DOCX_PATH))

    import win32com.client
    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    wdoc = word.Documents.Open(str(DOCX_PATH.resolve()))
    wdoc.Repaginate()
    pdf_pages = wdoc.ComputeStatistics(2)
    wdoc.SaveAs(str(PDF_PATH.resolve()), FileFormat=17)
    wdoc.Close(False)
    word.Quit()

    # Sync Desktop mirrors & rebuild ZIP
    shutil.copy2(DOCX_PATH, DESK / "Soybean_Paper_with_Odisha_District_Map.docx")
    shutil.copy2(PDF_PATH, DESK / "Soybean_Paper_with_Odisha_District_Map.pdf")
    for dst in (DESK_FIN, SUB / "01_manuscript"):
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DOCX_PATH, dst / "Soybean_Leaf_Disease_FINAL.docx")
        shutil.copy2(PDF_PATH, dst / "main_final.pdf")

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

    # ------------------------------------------------------------------
    # SELF-CHECK VERIFICATION ON SAVED DOCX & ZIP
    # ------------------------------------------------------------------
    d_chk = docx.Document(str(DOCX_PATH))
    full_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for r in t.rows for c in r.cells])
    tblp_cnt = sum(1 for t in d_chk.tables if t._tbl.tblPr.find(qn("w:tblpPr")) is not None)
    ch = list(d_chk.element.body)
    t4_tbl_el = next(t._tbl for t in d_chk.tables if len(t.rows) == 4 and t.rows[0].cells[0].text.strip().startswith("Model (Fold 0"))
    t4_idx = ch.index(t4_tbl_el)
    prev_p_txt = docx.text.paragraph.Paragraph(ch[t4_idx - 1], d_chk).text.strip()
    next_p_txt = docx.text.paragraph.Paragraph(ch[t4_idx + 1], d_chk).text.strip()
    t4_above = (prev_p_txt == "Table 4: Controlled 6-to-4 class-space decomposition and 5-diseased-only evaluation on Fold 0 (Seed 42).")
    t4_orphan = ("class-space decomposition and 5-diseased-only evaluation on Fold 0 (Seed 42)." in next_p_txt)

    # Identify Table 6 (now shifted by +1 table index because Eq 3 & Eq 4 are two separate 1-row tables!)
    t6_chk = next(t for t in d_chk.tables if len(t.rows) > 0 and t.rows[0].cells[0].text.strip() == "Backbone" and len(t.columns) == 14)
    div_ok = (len(set(id(c._tc) for c in t6_chk.rows[10].cells)) == 1 and "Post-hoc" in t6_chk.rows[10].cells[0].text)
    cnv2_1e4_ok = (t6_chk.rows[11].cells[5].text.strip() == "69.47" and t6_chk.rows[11].cells[6].text.strip() == "100.00")

    checks = [
        ("Table 4 zero tblpPr & caption directly above", tblp_cnt == 0 and t4_above and not t4_orphan),
        ("17.3179823 present & MH-SoyaHealth V == 0", "17.3179823" in full_txt and full_txt.count("MH-SoyaHealth V ") == 0),
        ("2.1 t/ha). present & Table 12 zero fused tokens", "2.1 t/ha)." in full_txt and all(full_txt.count(x) == 0 for x in ["294NAS", "Nand P", "Pand K", "alluvialand", "Na yagarh", "Cuttack(188"])),
        ("Table 6 divider merged & ConvNeXt-V2 (1e-4) 69.47 / 100.00", div_ok and cnv2_1e4_ok),
        ("Eq (2) & Eq (4) in single-row 2-col borderless tables", all(len(t.rows) == 1 and len(t.columns) == 2 for t in d_chk.tables[3:7])),
        ("PDF exported & ZIP testzip() is None", pdf_pages > 0 and zip_ok),
    ]
    for lbl, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {lbl}")
    print(f"PDF_Pages: {pdf_pages} | PDF_MB: {PDF_PATH.stat().st_size / (1024*1024):.2f} | ZIP_MB: {ZIP_PATH.stat().st_size / (1024*1024):.2f} | Zip_Integrity_OK: {zip_ok}")
    assert all(ok for _, ok in checks)


if __name__ == "__main__":
    main()
