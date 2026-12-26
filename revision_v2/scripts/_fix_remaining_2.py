import re
import shutil
import zipfile
from pathlib import Path
import docx
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(r"D:\MHsoy2")
FINAL = ROOT / "final_submission"
DOCX_PATH = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
PDF_PATH = FINAL / "main_final.pdf"
DESK = Path(r"C:\Users\NITRO\Desktop")
DESK_FIN = DESK / "FINAL_SUBMISSION"
SUB = DESK / "MH_SoyaHealthVision_SUBMISSION"
ZIP_PATH = DESK / "MH_SoyaHealthVision_SUBMISSION.zip"


def set_para_text(p, txt, bold=False, italic=False, size_pt=11):
    pPr = p._p.pPr
    for ch in list(p._p):
        if ch is not pPr:
            p._p.remove(ch)
    r = p.add_run(txt)
    r.bold = bold
    r.italic = italic
    r.font.name = "Times New Roman"
    r.font.size = Pt(size_pt)
    return r


def main():
    doc = docx.Document(str(DOCX_PATH))

    # 1. Remove '; PMC13439456' cleanly in P008
    for p in doc.paragraphs:
        if "PMC13439456" in p.text:
            new_t = re.sub(r";\s*PMC13439456", "", p.text)
            set_para_text(p, new_t, size_pt=11)

    # 2. Bold 'p' in inline OMML p_A(S|x) inside P035 to match Equation (3) bold vector notation
    for p in doc.paragraphs:
        if "is the vector of generalist probabilities" in p.text:
            omaths = p._p.xpath('.//*[local-name()="oMath"]')
            for om in omaths:
                # Look for oMath containing p_A(S|x)
                txt = "".join(om.itertext())
                if "pA(S|x)" in txt:
                    for ssub in om.xpath('.//*[local-name()="sSub"]'):
                        mr = ssub.xpath('./*[local-name()="e"]/*[local-name()="r"]')[0]
                        mrPr = mr.find(qn("m:rPr"))
                        if mrPr is None:
                            mrPr = OxmlElement("m:rPr")
                            mr.insert(0, mrPr)
                        sty = mrPr.find(qn("m:sty"))
                        if sty is None:
                            sty = OxmlElement("m:sty")
                            mrPr.append(sty)
                        sty.set(qn("m:val"), "b")

    # 3. Fix Table 6 Landscape Section Breaks & Move Table 6 Caption ABOVE Table 6 (T08)
    body = doc.element.body
    t6_tbl = doc.tables[8]._tbl  # Table 6 (9-arch leaderboard)
    # Locate the two sectPr elements currently sitting on body children 056 (Portrait) & 057 (Table 6: Landscape)
    p_portrait_sect = None
    p_t6_cap = None
    sect_portrait = None
    sect_landscape = None

    for el in list(body):
        if not el.tag.endswith("}p"):
            continue
        txt = "".join(el.itertext()).strip()
        sects = el.xpath('.//*[local-name()="sectPr"]')
        if sects:
            sp = sects[0]
            pg = sp.find(qn("w:pgSz"))
            if pg is not None and pg.get(qn("w:orient")) == "landscape":
                sect_landscape = sp
                el.find(qn("w:pPr")).remove(sp)
            else:
                sect_portrait = sp
                el.find(qn("w:pPr")).remove(sp)
                if txt == "":
                    p_portrait_sect = el
        if txt.startswith("Table 6:"):
            p_t6_cap = el

    # Remove p_portrait_sect from after t6_tbl if present; insert clean empty transition paragraph BEFORE t6_cap + t6_tbl
    if p_portrait_sect is not None and p_portrait_sect.getparent() is body:
        body.remove(p_portrait_sect)

    # Create fresh Portrait-ending section break paragraph RIGHT BEFORE Table 6 caption
    p_pre = OxmlElement("w:p")
    pPr_pre = OxmlElement("w:pPr")
    sp_pre = OxmlElement("w:spacing"); sp_pre.set(qn("w:before"), "0"); sp_pre.set(qn("w:after"), "0")
    pPr_pre.append(sp_pre)
    pPr_pre.append(sect_portrait)
    p_pre.append(pPr_pre)

    # Create fresh Landscape-ending section break paragraph RIGHT AFTER Table 6 (t6_tbl)
    p_post = OxmlElement("w:p")
    pPr_post = OxmlElement("w:pPr")
    sp_post = OxmlElement("w:spacing"); sp_post.set(qn("w:before"), "0"); sp_post.set(qn("w:after"), "0")
    pPr_post.append(sp_post)
    pPr_post.append(sect_landscape)
    p_post.append(pPr_post)

    # Move p_t6_cap right before t6_tbl, p_pre right before p_t6_cap, and p_post right after t6_tbl
    if p_t6_cap.getparent() is body:
        body.remove(p_t6_cap)
    t6_tbl.addprevious(p_pre)
    t6_tbl.addprevious(p_t6_cap)
    t6_tbl.addnext(p_post)

    # Remove any extra empty blank paragraph immediately before t6_tbl if present
    prev_of_pre = p_pre.getprevious()
    if prev_of_pre is not None and prev_of_pre.tag.endswith("}p") and "".join(prev_of_pre.itertext()).strip() == "" and len(prev_of_pre.xpath('.//*[local-name()="blip"]')) == 0:
        body.remove(prev_of_pre)

    # Style Table 6 caption (p_t6_cap) consistently ABOVE Table 6 with keep_with_next=True
    cp_t6 = docx.text.paragraph.Paragraph(p_t6_cap, doc)
    cp_t6.paragraph_format.space_before = Pt(4)
    cp_t6.paragraph_format.space_after = Pt(3)
    cp_t6.paragraph_format.keep_with_next = True
    cp_t6.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # 4. Make Table 9 (T11) data row fonts 100% uniform (bold=True only for model name col 0, bold=False for numbers cols 1..7)
    t9 = doc.tables[11]
    for row in t9.rows[1:]:
        if len(set(id(c._tc) for c in row.cells)) == 1:
            # Section divider banner
            continue
        for ci, cell in enumerate(row.cells):
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.bold = (ci == 0)
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(8.5)

    # 5. Save and export PDF via Word COM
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

    # Sync everywhere cleanly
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

    # Final Audit Check directly on saved DOCX & PDF
    d_chk = docx.Document(str(DOCX_PATH))
    ch = list(d_chk.element.body)
    above_cnt = 0
    below_cnt = 0
    for k, el in enumerate(ch):
        if el.tag.endswith("}tbl"):
            if k - 1 >= 0 and ch[k - 1].tag.endswith("}p") and re.match(r"^Table\s+\d+:", "".join(ch[k - 1].itertext()).strip()):
                above_cnt += 1
            if k + 1 < len(ch) and ch[k + 1].tag.endswith("}p") and re.match(r"^Table\s+\d+:", "".join(ch[k + 1].itertext()).strip()):
                below_cnt += 1

    hl_left = sum(len(r._r.rPr.findall(qn("w:highlight"))) for p in d_chk.paragraphs for r in p.runs if r._r.rPr is not None) + \
              sum(len(r._r.rPr.findall(qn("w:highlight"))) for t in d_chk.tables for rw in t.rows for c in rw.cells for p in c.paragraphs for r in p.runs if r._r.rPr is not None)
    all_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for rw in t.rows for c in rw.cells])
    unwanted = {tok: all_txt.count(tok) for tok in ["[district figures", "[village name]", "[article title", "Global Agriculture", "scribd.com", "[[", "]]", "WinEditor", "leaf6 ConvNeXt-Tiny", "PMC13439456"] if all_txt.count(tok) > 0}

    print(f"Table_Captions_Unified: ABOVE={above_cnt}/15 | BELOW={below_cnt}")
    print(f"Unwanted_Tokens: {unwanted} | Yellow_Highlights: {hl_left}")
    print(f"Updated_PDF_Pages: {pdf_pages} | PDF_MB: {PDF_PATH.stat().st_size / (1024*1024):.2f}")
    print(f"ZIP_MB: {ZIP_PATH.stat().st_size / (1024*1024):.2f} | Zip_Integrity_OK: {zip_ok}")


if __name__ == "__main__":
    main()
