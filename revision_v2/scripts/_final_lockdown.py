import hashlib
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np
import win32com.client
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.text.paragraph import Paragraph
from PIL import Image

MASTER_DOCX = Path(r"D:\MHsoy2\final_submission\Soybean_Leaf_Disease_FINAL.docx")
MASTER_PDF = Path(r"D:\MHsoy2\final_submission\main_final.pdf")
BACKUP_DIR = Path(r"D:\MHsoy2\_old_manuscript_backups")
DESKTOP_DIR = Path(r"C:\Users\NITRO\Desktop")
DESKTOP_PDF = DESKTOP_DIR / "main_final.pdf"
SUB_DIR = DESKTOP_DIR / "MH_SoyaHealthVision_SUBMISSION"
SUB_DOCX = SUB_DIR / "01_manuscript" / "Soybean_Leaf_Disease_FINAL.docx"
SUB_PDF = SUB_DIR / "01_manuscript" / "main_final.pdf"
SUB_ZIP = DESKTOP_DIR / "MH_SoyaHealthVision_SUBMISSION.zip"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_duplicates() -> list[str]:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    moved = []
    # Archive stray Desktop duplicates
    candidates = [
        DESKTOP_DIR / "Soybean_Leaf_Disease_revised (1).docx",
        DESKTOP_DIR / "Soybean_Paper_with_Odisha_District_Map.docx",
        DESKTOP_DIR / "Soybean_Paper_with_Odisha_District_Map.pdf",
        DESKTOP_DIR / "FINAL_SUBMISSION",
    ]
    for p in DESKTOP_DIR.iterdir():
        if p.is_file() and not p.name.startswith("~$"):
            fl = p.name.lower()
            if (fl.endswith(".docx") and "soybean" in fl) or (
                fl.startswith("main_final") and fl.endswith(".pdf") and p != DESKTOP_PDF
            ):
                if p not in candidates:
                    candidates.append(p)
    # Also check D:\MHsoy2\final_submission for any stray duplicates
    for p in MASTER_DOCX.parent.iterdir():
        if p.is_file() and not p.name.startswith("~$"):
            fl = p.name.lower()
            if p not in (MASTER_DOCX, MASTER_PDF) and (
                (fl.endswith(".docx") and p.name != "RESPONSE_TO_REVIEWER.docx")
                or (fl.startswith("main_final") and fl.endswith(".pdf"))
            ):
                candidates.append(p)

    for src in candidates:
        if src.exists():
            dst = BACKUP_DIR / src.name
            if dst.exists():
                dst = BACKUP_DIR / f"{src.stem}_{int(time.time())}{src.suffix}"
            shutil.move(str(src), str(dst))
            moved.append(f"{src} -> {dst}")
    return moved


def replace_paragraph_preserving_style(p: Paragraph, new_text: str) -> None:
    if not p.runs:
        p.add_run(new_text)
        return
    r0 = p.runs[0]
    for r in p.runs[1:]:
        r._element.getparent().remove(r._element)
    r0.text = new_text


def sanitize_text(txt: str) -> str:
    norm = txt.replace("\xa0", " ")
    out = re.sub(r"MH-SoyaHealth\s+V(?!ision)", "MH-SoyaHealthVision", norm)
    out = out.replace("74.208238°E) Maharashtra", "74.208238°E), Maharashtra")
    out = re.sub(r"Sambalpur\s*194/97/116\s*\(\)", "Sambalpur (194/97/116)", out)
    out = out.replace("194/97/116()", "(194/97/116)")
    out = out.replace("Deltaic alluvialand", "Deltaic alluvial and")
    out = out.replace("alluvialand", "alluvial and")
    return out


def fix_master_docx() -> None:
    doc = Document(str(MASTER_DOCX))
    body = doc._body._body

    # 1. Strip any <w:tblpPr>, <w:framePr>, <w:tblOverlap>, <a:srcRect>
    for tag in (f".//{{{W}}}tblpPr", f".//{{{W}}}framePr", f".//{{{W}}}tblOverlap", f".//{{{A}}}srcRect"):
        for el in list(body.findall(tag)):
            el.getparent().remove(el)

    # 2. Sanitize all paragraphs and table cell paragraphs on full concatenated text
    for p in doc.paragraphs:
        new_t = sanitize_text(p.text)
        if new_t != p.text:
            replace_paragraph_preserving_style(p, new_t)

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    new_t = sanitize_text(p.text)
                    if new_t != p.text:
                        replace_paragraph_preserving_style(p, new_t)

    # 3. Ensure every inline image paragraph uses SINGLE line spacing and keep_with_next
    for p_el in body.findall(f".//{{{W}}}p"):
        if p_el.findall(f".//{{{A}}}blip"):
            p = Paragraph(p_el, doc)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.keep_with_next = True

    # 4. Ensure Table 5 and Table 15 captions are intact and strictly above their tables
    t15_target = (
        "Table 15: Five verified Ganjam District agricultural reference and KVK "
        "experimental sites for future regional validation (plotted in Figure 12b)."
    )
    t5_target = (
        "Table 5: Full 5-Fold \u00d7 3-Seed Group vs. Date-Blocked cross-validation summary "
        "(90 runs, N = 2,769), leading with 5-Diseased-Only Macro-F1."
    )
    for p in doc.paragraphs:
        pt = p.text.strip()
        if pt.startswith("Table 5:"):
            replace_paragraph_preserving_style(p, t5_target)
            p.paragraph_format.keep_with_next = True
        elif pt.startswith("Table 15:"):
            replace_paragraph_preserving_style(p, t15_target)
            p.paragraph_format.keep_with_next = True

    doc.save(str(MASTER_DOCX))


def export_pdf_word_com(docx_path: Path, pdf_path: Path) -> None:
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(str(docx_path), ReadOnly=True)
        doc.ExportAsFixedFormat(str(pdf_path), 17)  # wdExportFormatPDF = 17
        doc.Close(False)
    finally:
        word.Quit()


def rebuild_zip() -> None:
    excluded_parts = {
        ".git", ".gemini", ".claude", ".cursor", ".agy", ".antigravity",
        ".vscode", ".ipynb_checkpoints", "__pycache__", ".venv",
    }
    excluded_names = {
        "PROJECT_AUDIT_REPORT.txt", "FINAL_QA_AUDIT_REPORT.txt",
        "FINAL_POLISH_QA.txt", "SUBMISSION_PACKAGE_AUDIT.txt",
        "CRITIQUE_RESOLUTION_AUDIT.txt", "AGENTS.md", "CLAUDE.md", "GEMINI.md",
    }
    tmp_zip = SUB_ZIP.with_suffix(".zip.tmp")
    if tmp_zip.exists():
        tmp_zip.unlink()
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for dp, _, fns in os.walk(SUB_DIR):
            dp_path = Path(dp)
            if any(part in excluded_parts for part in dp_path.parts):
                continue
            for fn in sorted(fns):
                if fn in excluded_names or fn.startswith("WAVE") or fn.endswith(".pt") or fn.endswith(".pth"):
                    continue
                fp = dp_path / fn
                arcname = fp.relative_to(SUB_DIR.parent)
                zf.write(fp, arcname)
    if SUB_ZIP.exists():
        SUB_ZIP.unlink()
    tmp_zip.rename(SUB_ZIP)


def verify_all() -> bool:
    results = []

    # 1. SHA256_MATCH
    h_master = sha256_file(MASTER_PDF)
    h_desk = sha256_file(DESKTOP_PDF)
    h_sub = sha256_file(SUB_PDF)
    h_doc_m = sha256_file(MASTER_DOCX)
    h_doc_s = sha256_file(SUB_DOCX)
    c1 = (h_master == h_desk == h_sub) and (h_doc_m == h_doc_s)
    results.append(("1. SHA256_MATCH", c1, f"PDF={h_master[:12]}"))

    # 2. NO_STRAY_DUPLICATES
    stray = []
    for p in DESKTOP_DIR.iterdir():
        fl = p.name.lower()
        if p.name == "FINAL_SUBMISSION":
            stray.append(p.name)
        elif p.is_file() and not p.name.startswith("~$"):
            if (fl.endswith(".docx") and "soybean" in fl) or (
                fl.startswith("main_final") and fl.endswith(".pdf") and p != DESKTOP_PDF
            ):
                stray.append(p.name)
    c2 = len(stray) == 0
    results.append(("2. NO_STRAY_DUPLICATES", c2, f"stray={stray}"))

    # Inspect Desktop main_final.pdf with PyMuPDF
    pdf = fitz.open(str(DESKTOP_PDF))
    n_pages = len(pdf)
    full_pdf_text = "\n".join(page.get_text("text") for page in pdf)
    norm_pdf_text = full_pdf_text.replace("\xa0", " ")

    # 3. PDF_TEXT_CLEAN
    cnt_mh = len(re.findall(r"MH-SoyaHealth\s+V(?!ision)", norm_pdf_text))
    cnt_samb = norm_pdf_text.count("194/97/116()")
    cnt_alluv = norm_pdf_text.count("alluvialand")
    c3 = (cnt_mh == 0 and cnt_samb == 0 and cnt_alluv == 0)
    results.append(("3. PDF_TEXT_CLEAN", c3, f"mh={cnt_mh}, samb={cnt_samb}, alluv={cnt_alluv}"))

    # 4. TABLE15_INTACT
    t15_phrase = "experimental sites for future regional validation (plotted in Figure 12b)."
    flat_pdf = re.sub(r"\s+", " ", norm_pdf_text)
    cnt_t15 = flat_pdf.count(t15_phrase)
    pos_t15 = flat_pdf.find(t15_phrase)
    pos_kus = flat_pdf.find("Kusumi")
    c4 = (cnt_t15 == 1 and pos_t15 != -1 and pos_kus != -1 and pos_t15 < pos_kus)
    results.append(("4. TABLE15_INTACT", c4, f"cnt={cnt_t15}, before_kusumi={pos_t15 < pos_kus}"))

    # 5. TABLE5_ABOVE
    p_t5 = flat_pdf.find("Table 5:")
    # Find ConvNeXt-Tiny occurrence inside Table 5 (after Table 5:)
    # Also ensure "Table 5:" appears before the Table 5 block ("Backbone Protocol (5F")
    p_t5_hdr = flat_pdf.find("Backbone Protocol (5F")
    c5 = (p_t5 != -1 and p_t5_hdr != -1 and p_t5 < p_t5_hdr)
    results.append(("5. TABLE5_ABOVE", c5, f"pos_t5={p_t5} < pos_hdr={p_t5_hdr}"))

    # 6. ALL_12_IMAGES_PRESENT
    doc = Document(str(MASTER_DOCX))
    body = doc._body._body
    n_inline = len(body.findall(f".//{{{WP}}}inline"))
    n_anchor = len(body.findall(f".//{{{WP}}}anchor"))
    n_blip = len(body.findall(f".//{{{A}}}blip"))
    n_tblp = len(body.findall(f".//{{{W}}}tblpPr"))
    c6 = (n_inline == 12 and n_blip == 12 and n_anchor == 0 and n_tblp == 0)
    results.append(("6. ALL_12_IMAGES_PRESENT", c6, f"inline={n_inline}, blip={n_blip}, anchor={n_anchor}, tblpPr={n_tblp}"))

    # 7. FIG5_UNCLIPPED
    fig5_page_idx = None
    for idx, page in enumerate(pdf):
        if "Figure 5:" in page.get_text("text"):
            fig5_page_idx = idx
            break
    c7 = False
    fig5_info = "not_found"
    if fig5_page_idx is not None:
        page = pdf[fig5_page_idx]
        pix = page.get_pixmap(dpi=150)
        qa_dir = Path(r"D:\MHsoy2\revision_v2\results\pdf_qa_v6")
        qa_dir.mkdir(parents=True, exist_ok=True)
        out_img = qa_dir / "lockdown_fig5_page.png"
        pix.save(str(out_img))
        # Find bbox of Figure 5 image on the PDF page
        img_rects = [page.get_image_bbox(info) for info in page.get_images(full=True)]
        if img_rects:
            # Figure 5 is the large image on this page
            r = max(img_rects, key=lambda x: x.width * x.height)
            # Crop top 12% of the embedded image from rendered page (where panel titles (a)/(b) sit)
            im = Image.open(out_img).convert("RGB")
            sx = im.width / page.rect.width
            sy = im.height / page.rect.height
            x0, x1 = int(r.x0 * sx), int(r.x1 * sx)
            y0, y1 = int(r.y0 * sy), int((r.y0 + 0.14 * r.height) * sy)
            band = np.asarray(im.crop((x0, y0, x1, y1)))
            # Panel title pixels are dark text on white background (<180 gray)
            dark_pixels = int((band.mean(axis=2) < 180).sum())
            c7 = dark_pixels > 200 and r.y0 > 200  # below Table 5 and non-empty title band
            fig5_info = f"page={fig5_page_idx+1}, y0={r.y0:.1f}, title_dark_px={dark_pixels}"

        # Also render Table 15 page for visual record
        for idx2, p2 in enumerate(pdf):
            if "Table 15:" in p2.get_text("text"):
                p2.get_pixmap(dpi=150).save(str(qa_dir / "lockdown_t15_page.png"))
                break
    results.append(("7. FIG5_UNCLIPPED", c7, fig5_info))

    # 8. ZERO_PLACEHOLDERS
    hl = len(body.findall(f".//{{{W}}}highlight"))
    cnt_bad = sum(norm_pdf_text.count(w) for w in ["[[", "]]", "PENDING", "TODO", "before submission"])
    c8 = (hl == 0 and cnt_bad == 0)
    results.append(("8. ZERO_PLACEHOLDERS", c8, f"highlights={hl}, bad_tokens={cnt_bad}"))

    # 9. ZIP_OK
    with zipfile.ZipFile(SUB_ZIP, "r") as zf:
        bad_zip = zf.testzip()
    c9 = (bad_zip is None)
    results.append(("9. ZIP_OK", c9, f"testzip={bad_zip}"))

    all_ok = all(ok for _, ok, _ in results)
    for name, ok, info in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} | {info}")
    print(
        f"10. SUMMARY | PDF_Pages={n_pages} | PDF_MB={DESKTOP_PDF.stat().st_size/(1024*1024):.2f} | "
        f"Desktop_PDF_SHA256={h_desk} | ZIP_MB={SUB_ZIP.stat().st_size/(1024*1024):.2f}"
    )
    return all_ok


def main() -> None:
    moved = archive_duplicates()
    print(f"Archived_Duplicates={len(moved)}")
    for m in moved:
        print("  MOVED:", m)

    fix_master_docx()
    export_pdf_word_com(MASTER_DOCX, MASTER_PDF)

    SUB_DOCX.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MASTER_DOCX, SUB_DOCX)
    shutil.copy2(MASTER_PDF, SUB_PDF)
    shutil.copy2(MASTER_PDF, DESKTOP_PDF)

    rebuild_zip()
    ok = verify_all()
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
