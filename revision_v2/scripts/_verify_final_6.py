import re
import shutil
import zipfile
from io import BytesIO
from pathlib import Path
from PIL import Image
import docx
import pymupdf
from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn


ROOT = Path(r"D:\MHsoy2")
FINAL = ROOT / "final_submission"
DOCX_PATH = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
PDF_PATH = FINAL / "main_final.pdf"
DESK = Path(r"C:\Users\NITRO\Desktop")
DESK_FIN = DESK / "FINAL_SUBMISSION"
SUB = DESK / "MH_SoyaHealthVision_SUBMISSION"
ZIP_PATH = DESK / "MH_SoyaHealthVision_SUBMISSION.zip"


def main():
    doc = docx.Document(str(DOCX_PATH))

    # Enforce WD_LINE_SPACING.SINGLE on all 12 figure image paragraphs and strip any tblpPr
    for t in doc.tables:
        tblPr = t._tbl.tblPr
        for el in tblPr.findall(qn("w:tblpPr")) + tblPr.findall(qn("w:tblOverlap")):
            tblPr.remove(el)
    for p in doc.paragraphs:
        if p._p.xpath('.//*[local-name()="blip"]'):
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.keep_with_next = True

    # Ensure single clean caption above Table 5 and Table 15 with keep_with_next=True
    for p in doc.paragraphs:
        if re.match(r"^Table\s+(5|15):", p.text.strip()):
            p.paragraph_format.keep_with_next = True

    # Save DOCX & export fresh PDF via Word COM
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

    # Sync mirrors & rebuild ZIP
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

    # Verify BOTH saved .docx AND extracted PDF text + rendered Pages 11 & 25
    d_chk = docx.Document(str(DOCX_PATH))
    pdf = pymupdf.open(str(PDF_PATH))
    pdf_txt = "\n".join(pg.get_text() for pg in pdf)

    # Render Page 11 & Page 25
    qa_dir = ROOT / "revision_v2" / "results" / "pdf_qa_v6"
    qa_dir.mkdir(parents=True, exist_ok=True)
    pdf[10].get_pixmap(dpi=150).save(str(qa_dir / "verify_p11.png"))
    pdf[24].get_pixmap(dpi=150).save(str(qa_dir / "verify_p25.png"))

    # Check 1
    c1 = (pdf_txt.count("MH-SoyaHealth V ") == 0 and pdf_txt.count("MH-SoyaHealth V") == 0)
    # Check 2
    c2 = (pdf_txt.count("194/97/116()") == 0 and pdf_txt.count("alluvialand") == 0 and pdf_txt.count("74.208238°E) Maharashtra") == 0)
    # Check 3: Table 15 full caption ONCE intact ABOVE Table 15 (0 occurrences below Table 15)
    ch = list(d_chk.element.body)
    t15_el = next(t._tbl for t in d_chk.tables if t.rows[0].cells[0].text.strip().startswith("Reference Site"))
    k15 = ch.index(t15_el)
    t15_above = docx.text.paragraph.Paragraph(ch[k15 - 1], d_chk).text.strip()
    t15_below = docx.text.paragraph.Paragraph(ch[k15 + 1], d_chk).text.strip()
    c3 = (
        t15_above == "Table 15: Five verified Ganjam District agricultural reference and KVK experimental sites for future regional validation (plotted in Figure 12b)."
        and "experimental sites for future regional validation" not in t15_below
        and pdf_txt.count("experimental sites for future regional validation") == 1
        and "Table 15:" in pdf[24].get_text()
    )
    # Check 4: Table 5 caption ABOVE Table 5, Figure 5 NO exact line spacing & top 5px white (unclipped)
    t5_el = next(t._tbl for t in d_chk.tables if t.rows[0].cells[0].text.strip() == "Backbone" and len(t.columns) == 7)
    k5 = ch.index(t5_el)
    t5_above = docx.text.paragraph.Paragraph(ch[k5 - 1], d_chk).text.strip().startswith("Table 5:")
    f5_cap_p = next(p for p in d_chk.paragraphs if p.text.strip().startswith("Figure 5:"))
    f5_img_el = f5_cap_p._p.getprevious()
    f5_img_p = docx.text.paragraph.Paragraph(f5_img_el, d_chk)
    sp_el = f5_img_p._p.pPr.find(qn("w:spacing")) if f5_img_p._p.pPr is not None else None
    no_exact = (sp_el is None or sp_el.get(qn("w:lineRule")) != "exact")
    rid5 = f5_img_el.xpath('.//*[local-name()="blip"]')[0].get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
    im5 = Image.open(BytesIO(d_chk.part.rels[rid5].target_part.blob))
    f5_unclipped = (im5.crop((0, 0, im5.width, 5)).convert("L").getextrema()[0] >= 245)
    c4 = (t5_above and no_exact and f5_unclipped and "Table 5:" in pdf[10].get_text() and "Figure 5:" in pdf[10].get_text())
    # Check 5
    inlines = len(d_chk.element.body.xpath('.//*[local-name()="inline"]'))
    tblps = sum(1 for t in d_chk.tables if t._tbl.tblPr.find(qn("w:tblpPr")) is not None)
    c5 = (inlines == 12 and tblps == 0 and sum(len(pg.get_images()) for pg in pdf) == 12)
    # Check 6
    c6 = zip_ok

    results = [
        ("1. MH-SoyaHealth V count in PDF == 0", c1),
        ("2. 194/97/116(), alluvialand, 74.208238°E) Maharashtra count in PDF == 0", c2),
        ("3. Table 15 intact ONCE above Table 15 (0 below, verified on PDF Page 25)", c3),
        ("4. Table 5 above Table 5, Fig 5 no exact line spacing & unclipped (PDF Page 11)", c4),
        ("5. Embedded inline images == 12 (Fig 4 present) & tblpPr == 0", c5),
        ("6. ZIP testzip() is None", c6),
    ]
    for lbl, ok in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {lbl}")
    print(f"PDF_Pages: {len(pdf)} | PDF_MB: {PDF_PATH.stat().st_size/(1024*1024):.2f} | ZIP_MB: {ZIP_PATH.stat().st_size/(1024*1024):.2f} | Zip_Integrity_OK: {zip_ok}")
    assert all(ok for _, ok in results)


if __name__ == "__main__":
    main()
