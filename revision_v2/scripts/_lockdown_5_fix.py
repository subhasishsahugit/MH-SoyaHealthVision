import re
import shutil
import zipfile
from pathlib import Path

import docx
import pymupdf
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(r"D:\MHsoy2")
FINAL = ROOT / "final_submission"
COMP_FIG4 = ROOT / "revision_v2" / "results" / "composite_figs" / "fig04_comp.png"
DOCX_PATH = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
PDF_PATH = FINAL / "main_final.pdf"
DESK = Path(r"C:\Users\NITRO\Desktop")
DESK_FIN = DESK / "FINAL_SUBMISSION"
SUB = DESK / "MH_SoyaHealthVision_SUBMISSION"
ZIP_PATH = DESK / "MH_SoyaHealthVision_SUBMISSION.zip"


def main():
    doc = docx.Document(str(DOCX_PATH))
    body = doc.element.body

    # 1. RESTORE MISSING FIGURE 4 IMAGE RIGHT ABOVE "Figure 4:" CAPTION
    fig4_cap_p = next(p for p in doc.paragraphs if p.text.strip().startswith("Figure 4:"))
    prev_el = fig4_cap_p._p.getprevious()
    has_fig4_img = (
        prev_el is not None
        and prev_el.tag.endswith("}p")
        and len(prev_el.xpath('.//*[local-name()="blip"]')) > 0
    )
    if not has_fig4_img:
        p_fig4 = fig4_cap_p.insert_paragraph_before("")
        p_fig4.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fig4.paragraph_format.space_before = Pt(6)
        p_fig4.paragraph_format.space_after = Pt(2)
        p_fig4.paragraph_format.keep_with_next = True
        p_fig4.add_run().add_picture(str(COMP_FIG4), width=Inches(6.5))

    # 2. REMOVE FLOATING WRAP (<w:tblpPr> / <w:tblOverlap>) FROM ALL TABLES + LOCK TABLE 15 CAPTION
    for tbl in doc.tables:
        tblPr = tbl._tbl.tblPr
        for tag in ("w:tblpPr", "w:tblOverlap"):
            for el in tblPr.findall(qn(tag)):
                tblPr.remove(el)
    for p in doc.paragraphs:
        if re.match(r"^Table\s+\d+:", p.text.strip()):
            p.paragraph_format.keep_with_next = True

    # 3. ENSURE ALL 12 FIGURE IMAGES ARE STRICTLY INLINE WITH CLEAN SPACING & KEEP_WITH_NEXT=True
    p_els = [el for el in body if el.tag.endswith("}p")]
    for idx, pel in enumerate(p_els):
        p_obj = docx.text.paragraph.Paragraph(pel, doc)
        txt = p_obj.text.strip()
        if re.match(r"^Figure\s+\d+:", txt):
            p_obj.paragraph_format.keep_with_next = False
            p_obj.paragraph_format.space_before = Pt(2)
            p_obj.paragraph_format.space_after = Pt(10)
            p_obj.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if idx - 1 >= 0 and len(p_els[idx - 1].xpath('.//*[local-name()="blip"]')) > 0:
                img_p = docx.text.paragraph.Paragraph(p_els[idx - 1], doc)
                img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                img_p.paragraph_format.keep_with_next = True
                img_p.paragraph_format.space_before = Pt(6)
                img_p.paragraph_format.space_after = Pt(2)

    # 4. FIX EXACT TEXT TYPOS ACROSS PARAS & TABLES (merging runs safely)
    # Table 3 header: N_test -> Test N
    t3 = next(t for t in doc.tables if t.rows[0].cells[0].text.strip().startswith("Metadata Feature Set"))
    for cell in t3.rows[0].cells:
        if "N_test" in cell.text:
            cp = cell.paragraphs[0]
            pPr = cp._p.pPr
            for ch in list(cp._p):
                if ch is not pPr:
                    cp._p.remove(ch)
            r = cp.add_run("Test N")
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)

    # Section 3 & Table 12 normalized run safeguard
    for p in doc.paragraphs:
        if "MH-SoyaHealth V " in p.text or "74.208238°E) Maharashtra" in p.text or "17.293703°N." in p.text:
            nt = (
                p.text.replace("MH-SoyaHealth V ", "MH-SoyaHealthVision ")
                .replace("74.208238°E) Maharashtra", "74.208238°E), Maharashtra")
                .replace("17.293703°N.", "17.293703°N,")
            )
            pPr = p._p.pPr
            for ch in list(p._p):
                if ch is not pPr:
                    p._p.remove(ch)
            r = p.add_run(nt)
            r.font.name = "Times New Roman"
            r.font.size = Pt(11)

    t12 = next(t for t in doc.tables if t.rows[0].cells[0].text.strip().startswith("Soil group"))
    for row in t12.rows[1:]:
        for cell in row.cells:
            for cp in cell.paragraphs:
                if any(b in cp.text for b in ["194/97/116()", "alluvialand"]):
                    nt = cp.text.replace("194/97/116()", "(194 / 97 / 116)").replace("alluvialand", "alluvial and")
                    pPr = cp._p.pPr
                    for ch in list(cp._p):
                        if ch is not pPr:
                            cp._p.remove(ch)
                    r = cp.add_run(nt)
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(8.0)

    # 5. SAVE, RE-EXPORT PDF VIA WORD COM, SYNC MIRRORS & REBUILD ZIP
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
    # MANDATORY 8/8 PYTHON ASSERTION CHECK ON SAVED DOCX + EXPORTED PDF
    # ------------------------------------------------------------------
    d_chk = docx.Document(str(DOCX_PATH))
    ch_chk = list(d_chk.element.body)
    inlines_cnt = len(d_chk.element.body.xpath('.//*[local-name()="inline"]'))
    blips_cnt = len(d_chk.element.body.xpath('.//*[local-name()="blip"]'))
    anchors_cnt = len(d_chk.element.body.xpath('.//*[local-name()="anchor"]'))
    tblp_cnt = sum(1 for t in d_chk.tables if t._tbl.tblPr.find(qn("w:tblpPr")) is not None)

    # Verify Fig 4 image directly precedes Figure 4 caption
    f4_cap_el = next(p._p for p in d_chk.paragraphs if p.text.strip().startswith("Figure 4:"))
    f4_prev = f4_cap_el.getprevious()
    f4_img_ok = (f4_prev is not None and len(f4_prev.xpath('.//*[local-name()="inline"]')) == 1 and len(f4_prev.xpath('.//*[local-name()="blip"]')) == 1)
    c1 = (blips_cnt == 12 and inlines_cnt == 12 and f4_img_ok)

    # Check Table 15 caption intact directly above Table 15
    t15_el = next(t._tbl for t in d_chk.tables if t.rows[0].cells[0].text.strip().startswith("Reference Site"))
    t15_idx = ch_chk.index(t15_el)
    t15_prev_txt = docx.text.paragraph.Paragraph(ch_chk[t15_idx - 1], d_chk).text.strip()
    t15_next_txt = docx.text.paragraph.Paragraph(ch_chk[t15_idx + 1], d_chk).text.strip()
    c4 = (t15_prev_txt == "Table 15: Five verified Ganjam District agricultural reference and KVK experimental sites for future regional validation (plotted in Figure 12b)." and "experimental sites" not in t15_next_txt)

    all_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for r in t.rows for c in r.cells])
    hl_cnt = sum(len(r._r.rPr.findall(qn("w:highlight"))) for p in d_chk.paragraphs for r in p.runs if r._r.rPr is not None) + \
             sum(len(r._r.rPr.findall(qn("w:highlight"))) for t in d_chk.tables for r in t.rows for c in r.cells for p in c.paragraphs for r in p.runs if r._r.rPr is not None)

    pdf = pymupdf.open(str(PDF_PATH))
    pdf_imgs_total = sum(len(page.get_images()) for page in pdf)
    f4_pdf_pages = [i + 1 for i, pg in enumerate(pdf) if "Figure 4:" in pg.get_text()]
    f4_pdf_has_img = (len(f4_pdf_pages) == 1 and len(pdf[f4_pdf_pages[0] - 1].get_images()) >= 1)

    checks = [
        ("1. Inline images in DOCX == 12 & Fig 4 right before caption (also verified in PDF)", c1 and f4_pdf_has_img),
        ("2. <w:tblpPr> across ALL tables == 0", tblp_cnt == 0),
        ("3. Floating wp:anchor image nodes == 0", anchors_cnt == 0),
        ("4. Table 15 intact caption directly above Table 15", c4),
        ("5. MH-SoyaHealth V == 0 and N_test == 0", all_txt.count("MH-SoyaHealth V ") == 0 and all_txt.count("N_test") == 0),
        ("6. 194/97/116() == 0 and alluvialand == 0", all_txt.count("194/97/116()") == 0 and all_txt.count("alluvialand") == 0),
        ("7. Zero yellow highlights and zero [[/]]/PENDING/TODO", hl_cnt == 0 and all(all_txt.count(x) == 0 for x in ["[[", "]]", "PENDING", "TODO"])),
        ("8. Updated PDF pages & ZIP integrity", len(pdf) == pdf_pages and pdf_pages >= 29 and zip_ok),
    ]
    for lbl, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {lbl}")
    print(f"PDF_Pages: {len(pdf)} | PDF_Images_Count: {pdf_imgs_total} | Fig4_PDF_Page: {f4_pdf_pages}")
    print(f"Updated_PDF_MB: {PDF_PATH.stat().st_size / (1024*1024):.2f} | Updated_ZIP_MB: {ZIP_PATH.stat().st_size / (1024*1024):.2f} | Zip_Integrity_OK: {zip_ok}")
    assert all(ok for _, ok in checks), "ASSERTION FAILED!"


if __name__ == "__main__":
    main()
