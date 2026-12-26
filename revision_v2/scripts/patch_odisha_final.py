import os
import re
import shutil
import zipfile
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


ROOT = Path(r"D:\MHsoy2")
SRC_DOCX = Path(r"C:\Users\NITRO\Desktop\Soybean_Paper_with_Odisha_District_Map.docx")
FINAL = ROOT / "final_submission"
FIG_DIR = FINAL / "figures"
DESK_FIN = Path(r"C:\Users\NITRO\Desktop\FINAL_SUBMISSION")
SUB = Path(r"C:\Users\NITRO\Desktop\MH_SoyaHealthVision_SUBMISSION")
ZIP_PATH = Path(r"C:\Users\NITRO\Desktop\MH_SoyaHealthVision_SUBMISSION.zip")

FIG12_PNG = FIG_DIR / "fig12_odisha_ganjam_map.png"
FIG12_PDF = FIG_DIR / "fig12_odisha_ganjam_map.pdf"


def set_para_text(p, text, bold=False, italic=False, size_pt=None, font_name="Times New Roman"):
    pPr = p._p.pPr
    for child in list(p._p):
        if child is not pPr:
            p._p.remove(child)
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.name = font_name
    if size_pt is not None:
        r.font.size = Pt(size_pt)
    return r


def set_caption_text(p, caption, size_pt=9.5):
    pPr = p._p.pPr
    for child in list(p._p):
        if child is not pPr:
            p._p.remove(child)
    ci = caption.find(":")
    rb = p.add_run(caption[: ci + 1])
    rb.bold = True
    rb.font.name = "Times New Roman"
    rb.font.size = Pt(size_pt)
    ri = p.add_run(caption[ci + 1 :])
    ri.italic = True
    ri.font.name = "Times New Roman"
    ri.font.size = Pt(size_pt)


def set_cell_margins(cell, top=45, bottom=45, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def style_table_grid(tbl, headers, rows_data, font_pt=8.5, col_widths_in=None):
    # Ensure clean borders, cantSplit on all rows, tblHeader on row 0
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    borders_xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="1F5F8B"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="1F5F8B"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(parse_xml(borders_xml))

    # Resize rows to exactly 1 + len(rows_data)
    while len(tbl.rows) > 1 + len(rows_data):
        tbl._tbl.remove(tbl.rows[-1]._tr)
    while len(tbl.rows) < 1 + len(rows_data):
        tbl.add_row()

    # Rebuild tblGrid explicitly in dxa so Word PDF export obeys exact column widths
    if col_widths_in:
        for old_g in tbl._tbl.findall(qn("w:tblGrid")):
            tbl._tbl.remove(old_g)
        new_grid = OxmlElement("w:tblGrid")
        for w_in in col_widths_in:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_in * 1440))))
            new_grid.append(gc)
        tbl._tbl.insert(1, new_grid)

    # Header row
    r0 = tbl.rows[0]
    trPr0 = r0._tr.get_or_add_trPr()
    for tag in ("w:tblHeader", "w:cantSplit"):
        if trPr0.find(qn(tag)) is None:
            trPr0.append(OxmlElement(tag))
    for j, h in enumerate(headers):
        c = r0.cells[j]
        if col_widths_in:
            c.width = Inches(col_widths_in[j])
        set_cell_margins(c)
        tcPr = c._tc.get_or_add_tcPr()
        for old in tcPr.findall(qn("w:shd")):
            tcPr.remove(old)
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="1F5F8B"/>'))
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = set_para_text(p, str(h), bold=True, size_pt=font_pt)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for i, row_vals in enumerate(rows_data):
        row = tbl.rows[i + 1]
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        is_last = (i == len(rows_data) - 1)
        for j, val in enumerate(row_vals):
            c = row.cells[j]
            if col_widths_in:
                c.width = Inches(col_widths_in[j])
            set_cell_margins(c)
            tcPr = c._tc.get_or_add_tcPr()
            for old in tcPr.findall(qn("w:shd")):
                tcPr.remove(old)
            tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg}"/>'))
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            if not is_last and len(rows_data) <= 8:
                p.paragraph_format.keep_with_next = True
            set_para_text(p, str(val), bold=(j == 0 and i == len(rows_data) - 1 and "Odisha" in str(val)), size_pt=font_pt)


def fix_missing_period_spaces_in_para(p) -> int:
    """Fix missing spaces after sentence-ending periods directly across runs without losing formatting."""
    # Check full paragraph text against pattern
    fixes = 0
    for r in p.runs:
        txt = r.text
        if not txt or "http" in txt or "doi.org" in txt or ".org/" in txt or ".gov." in txt or ".res.in" in txt or ".ac.in" in txt:
            continue
        def repl(m):
            nonlocal fixes
            left, right = m.group(1), m.group(2)
            full_ctx = txt[max(0, m.start() - 6):min(len(txt), m.end() + 4)]
            # Skip known abbreviations / initials / biological / codes
            if any(ab in full_ctx for ab in ["Ph.D", "p.v", "f.sp", "e.g", "i.e", "vs.", "a.i", "et al", "Dr.", "Mr.", "Ms.", "St.", "Prof.", "Fig.", "No.", "Eq.", "19.", "17.", "74.", "84."]):
                return m.group(0)
            # Single capital initial like S.Shinde or M.T.
            if re.match(r"^[A-Z]\.$", txt[max(0, m.start()):m.start() + 2]):
                return m.group(0)
            fixes += 1
            return f"{left}. {right}"
        new_txt = re.sub(r"([a-z0-9\)])\.([A-Z])", repl, txt)
        if new_txt != txt:
            r.text = new_txt

    # Also handle run-boundary periods (run i ends with a letter/digit/')' + '.', run i+1 starts with Capital letter)
    runs = list(p.runs)
    for k in range(len(runs) - 1):
        t1, t2 = runs[k].text, runs[k + 1].text
        if not t1 or not t2:
            continue
        if ("http" in t1 or "doi" in t1 or "http" in t2 or "doi" in t2):
            continue
        if re.search(r"[a-z0-9\)]\.$", t1) and re.match(r"^[A-Z](?:$|[A-Za-z\s])", t2):
            tail = t1[-6:]
            if any(ab in tail for ab in ["Ph.D.", "p.v.", "f.sp.", "e.g.", "i.e.", "vs.", "a.i.", "et al.", "Fig.", "No.", "Eq."]):
                continue
            runs[k + 1].text = " " + t2
            fixes += 1
    return fixes


def strip_all_highlights(doc):
    removed = 0
    for p in doc.paragraphs:
        for r in p.runs:
            if r._r.rPr is not None:
                for h in r._r.rPr.findall(qn("w:highlight")):
                    r._r.rPr.remove(h)
                    removed += 1
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if r._r.rPr is not None:
                            for h in r._r.rPr.findall(qn("w:highlight")):
                                r._r.rPr.remove(h)
                                removed += 1
    return removed


def find_missing_period_spaces(doc):
    hits = []
    def scan(txt, tag):
        for m in re.finditer(r"([a-z0-9\)])\.([A-Z])", txt):
            span = txt[max(0, m.start() - 25):min(len(txt), m.end() + 25)]
            # Allow URLs, DOIs, academic initials/abbreviations, filenames
            if re.search(r"https?://|doi\.org|ppqs\.gov|epubs\.icar|agri\.odisha|icar-|india-maps", span):
                continue
            if re.search(r"(Ph\.D|p\.v\.|f\.sp\.|e\.g\.|i\.e\.|a\.i\.|S\.litura|S\.glycines|S\.A\.)", span):
                continue
            hits.append((tag, span))
    for i, p in enumerate(doc.paragraphs):
        scan(p.text, f"P{i:03d}")
    for ti, t in enumerate(doc.tables):
        for ri, row in enumerate(t.rows):
            for ci, c in enumerate(row.cells):
                scan(c.text, f"T{ti:02d}r{ri}c{ci}")
    return hits


def main():
    doc = docx.Document(str(SRC_DOCX))

    # 1. Section 6.1 & Table 11 (P084, P085, T13, P086)
    set_para_text(
        doc.paragraphs[84],
        "Table 11 links each studied class to statutory management options registered by the Central Insecticides Board and Registration Committee (CIBRC) and advisories from ICAR-Indian Institute of Soybean Research (ICAR-IISR, 2023), alongside published field efficacy trials (Cruz et al., 2010; Jahagirdar, 2018; Yadav, 2023; Brown et al., 2024). Note that CIBRC does not carry a separate species-level Septoria glycines label on soybean; statutory Indian registrations instead cover broad-spectrum soybean leaf-spot formulations, while international R3 QoI efficacy and resistance monitoring follow peer-reviewed US trials. These measures were not tested experimentally in this study, and a classifier prediction alone should never trigger an application: field diagnosis must first be confirmed, and every product, crop, formulation rate, and pre-harvest interval (PHI) must match the current CIBRC-approved label (CIBRC, 2025).",
        size_pt=11,
    )
    set_caption_text(doc.paragraphs[85], "Table 11: Indicative CIBRC-registered and ICAR-IISR crop-protection options for the studied classes (not evaluated in this study).")

    t11_headers = ["Class", "Statutory / Published Management Option (Formulation, Rate & PHI)", "Source"]
    t11_rows = [
        [
            "Healthy",
            "No pesticide required; continue weekly scouting and sow certified, disease-free seed.",
            "ICAR-IISR (2023)",
        ],
        [
            "Mosaic virus (SMV / YMV vector control)",
            "No curative chemical virucide exists. Rogue symptomatic plants within 2–3 weeks of emergence and install yellow sticky traps (12\" × 10\"). Preventive seed treatment against sucking vectors: Thiamethoxam 30% FS @ 6.0–10.0 mL/kg seed (CIBRC soybean label for whitefly, jassids, stem fly, and girdle beetle) or Imidacloprid 48% FS @ 1.25 mL/kg seed (ICAR-IISR). Foliar vector control (whitefly Bemisia tabaci / aphids): Thiamethoxam 25% WG @ 100 g/ha at 20–25 DAS (ICAR-IISR), Imidacloprid 17.8% SL @ 500–650 mL/ha (ICAR-IISR), Thiamethoxam 12.6% + Lambda-cyhalothrin 9.5% ZC @ 125 mL/ha in 500 L water (PHI 48 d; CIBRC), or Beta-cyfluthrin 8.49% + Imidacloprid 19.81% OD @ 350 mL/ha (ICAR-IISR).",
            "CIBRC (2025); ICAR-IISR (2023)",
        ],
        [
            "Rust (Phakopsora pachyrhizi)",
            "Hexaconazole 5% EC @ 0.1% (1.0 mL/L; ~800 mL/ha in 500–800 L water; PHI 30 d; CIBRC & ICAR-IISR), Azoxystrobin + Difenoconazole (148 g a.i./ha = 500 mL/ha, 1 mL/L in 500 L water; PHI 23 d; CIBRC soybean leaf spot & rust), or Trifloxystrobin 25% + Tebuconazole 50% (75 WG) @ 0.7 g/L water (two sprays at disease onset).",
            "CIBRC (2025); ICAR-IISR (2023); Jahagirdar (2018)",
        ],
        [
            "Frog-eye leaf spot (Cercospora sojina)",
            "Mefentrifluconazole 200 g/L + Pyraclostrobin 200 g/L SC @ 400–500 mL/ha in 500 L water (PHI 24 d; CIBRC soybean frog-eye & target leaf spot), Fluxapyroxad 167 g/L + Pyraclostrobin 333 g/L SC @ 300 mL/ha in 500 L water (PHI 45 d; CIBRC soybean frog-eye), or field-evaluated DMI/QoI sprays including Picoxystrobin 7.05% + Propiconazole 11.71% SC and Propiconazole 25% EC.",
            "CIBRC (2025); Yadav (2023)",
        ],
        [
            "Septoria brown spot (Septoria glycines)",
            "No separate CIBRC species-level S. glycines label exists on soybean; statutory Indian registrations cover broad-spectrum soybean leaf-spot labels: Tebuconazole 10% + Sulphur 65% WG @ 1,250 g/ha in 500 L water (PHI 26 d; CIBRC leaf spot & pod blight), Azoxystrobin + Difenoconazole @ 500 mL/ha (PHI 23 d), and Tebuconazole 38.39% SC or Hexaconazole 5% + Validamycin 2.5% SC (CIBRC leaf spots). International R3 foliar QoI efficacy (azoxystrobin, pyraclostrobin) and QoI-resistance monitoring apply to yield-limiting lower-canopy epidemics.",
            "CIBRC (2025); Cruz et al. (2010); Brown et al. (2024)",
        ],
        [
            "Pest attack (defoliators: Chrysodeixis acuta, Spodoptera litura, Spilarctia obliqua, Obereopsis brevis)",
            "Chlorantraniliprole 18.5% SC @ 100–150 mL/ha (CIBRC & ICAR-IISR), Chlorantraniliprole 15% + Emamectin benzoate 7.5% SC @ 200 mL/ha in 500 L water (PHI 38 d; CIBRC soybean S. litura & semilooper), Indoxacarb 15.8% EC @ 300 mL/ha (48 h re-entry; CIBRC), Flubendiamide 39.35% SC @ 150 mL/ha (or 20% WG @ 250–300 g/ha), Spinetoram 11.7% SC @ 450 mL/ha (CIBRC), or Quinalphos 25% EC @ 1,500 mL/ha / Profenofos 50% EC @ 1,250 mL/ha; apply bio-rational NSKE 5% or SlNPV early below economic threshold.",
            "CIBRC (2025); ICAR-IISR (2023)",
        ],
    ]
    style_table_grid(doc.tables[13], t11_headers, t11_rows, font_pt=8.4, col_widths_in=[1.35, 4.15, 1.40])

    # 2. Section 6.2 & Table 12 (P089, P090, T14)
    set_para_text(
        doc.paragraphs[89],
        "Table 12 lists the soil groups on which rainfed kharif soybean is cultivated in Odisha and the districts where each group occurs (Orissa Review, 2005). For scale, all-India soybean area reached 12.27 million ha and production 12.99 million tonnes in 2021–22 (fourth advance estimates), with Odisha grouped under \"Others\" in national state tables (Directorate of Economics and Statistics, 2023). Official Odisha Agriculture Statistics volumes (Government of Odisha, 2020; Pal et al., 2025) tabulate individual district breakdowns only for major oilseeds (groundnut, sesamum, castor, niger, sunflower, safflower, linseed, and mustard) and Total Oilseeds; soybean rounds to 0.00 million tonnes in DES state tables and is omitted from per-district allocations (as also documented in spatial cash-crop analyses of Odisha). Table 12 therefore reports official district-level cultivated land by topography and Kharif irrigation ('000 ha; Government of Odisha, 2020) alongside mean Total Oilseeds yield (kg/ha, 2006–2019; Pal et al., 2025) for every soil-group district.",
        size_pt=11,
    )
    set_caption_text(doc.paragraphs[90], "Table 12: Soil groups, cultivated land topography, Kharif irrigation, and Total Oilseeds yields across Odisha districts relevant to rainfed kharif soybean (Orissa Review, 2005; Government of Odisha, 2020; Pal et al., 2025; Directorate of Economics and Statistics, 2023).")

    t12_headers = [
        "Soil group (state area)",
        "Districts (Orissa Review, 2005)",
        "Soil reaction and fertility",
        "Official district cultivated land ('000 ha: Total / Highland / Kharif Irr.) & Oilseeds yield (kg/ha)",
    ]
    t12_rows = [
        [
            "Red soils (7.14 m ha)",
            "Koraput, Rayagada, Nabarangpur, Malkangiri, Keonjhar, Ganjam, Kalahandi, Nuapada, Balangir, Dhenkanal, Mayurbhanj",
            "Strongly to moderately acidic; low to medium organic matter; low N, P, B, Mo, Ca and Mg; low CEC; P fixation. Heavier in Koraput, Rayagada, Nabarangpur and Malkangiri.",
            "Koraput (304 / 187 / 98), Rayagada (193 / 129 / 54), Nabarangpur (186 / 118 / 122), Malkangiri (142 / 87 / 104), Kalahandi (378 / 228 / 178), Nuapada (189 / 133 / 85), Balangir (301 NAS; 1,095.9 kg/ha oilseeds), Ganjam (406 / 190 / 281; 945.5 kg/ha), Mayurbhanj (437 / 186 / 313), Dhenkanal (186 / 92 / 81; 832.2 kg/ha), Keonjhar (298 / 159 / 176). Soybean not separately tabulated by district.",
        ],
        [
            "Mixed red and yellow soils (5.5 m ha)",
            "Sambalpur, Bargarh, Deogarh, Sundargarh",
            "Uplands moderately acidic, lowlands slightly acidic; uplands low in N and P and deficient in B.",
            "Sambalpur (194 / 97 / 116), Bargarh (294 NAS; 1,166.5 kg/ha oilseeds), Deogarh (67 / 35 / 49; 541.4 kg/ha), Sundargarh (313 / 163 / 192).",
        ],
        [
            "Black soils (0.96 m ha)",
            "Sporadic: Puri, Ganjam, Malkangiri, Kalahandi, Nuapada, Balangir, Subarnapur, Boudh, Sambalpur, Bargarh, Angul",
            "Neutral to alkaline; clay above 30%, cracking, slow permeability; low P, K, Zn and B.",
            "Puri (189 / 22 / 90; 1,679.6 kg/ha), Ganjam (406 / 190 / 281; 945.5 kg/ha), Malkangiri (142 / 87 / 104), Kalahandi (378 / 228 / 178), Nuapada (189 / 133 / 85), Balangir (301 NAS; 1,095.9 kg/ha), Subarnapur (128 / 48 / 113), Boudh (89 NAS; 574.4 kg/ha), Sambalpur (194 / 97 / 116), Bargarh (294 NAS; 1,166.5 kg/ha), Angul (173 NAS; 629.7 kg/ha).",
        ],
        [
            "Laterite soils (0.70 m ha)",
            "Puri, Khordha, Nayagarh, Cuttack, Dhenkanal, Keonjhar, Mayurbhanj, Sambalpur",
            "pH 4.5 to 5.8; loamy sand to sandy loam surface over a hard clay pan; low N and P; N leaches and P is fixed.",
            "Puri (189 / 22 / 90; 1,679.6 kg/ha), Khordha (129 / 40 / 88; 1,180.2 kg/ha), Nayagarh (134 / 45 / 86; 499.9 kg/ha), Cuttack (188 / 47 / 117; 1,391.9 kg/ha), Dhenkanal (186 / 92 / 81; 832.2 kg/ha), Keonjhar (298 / 159 / 176), Mayurbhanj (437 / 186 / 313), Sambalpur (194 / 97 / 116).",
        ],
        [
            "Brown forest soils (0.17 m ha)",
            "Kandhamal, Rayagada, parts of Ganjam and Nayagarh",
            "Acidic, light texture; medium to high organic matter and N; medium P and K.",
            "Kandhamal (128 / 96 / 40), Rayagada (193 / 129 / 54), Gajapati (76 / 50 / 31; 787.2 kg/ha), Ganjam (406 / 190 / 281; 945.5 kg/ha), Nayagarh (134 / 45 / 86; 499.9 kg/ha).",
        ],
        [
            "Deltaic alluvial and coastal saline soils (0.67 and 0.254 m ha)",
            "Balasore, Bhadrak, Jajpur, Kendrapada, Jagatsinghpur, Puri, coastal Ganjam and Chilika belt",
            "Alluvial: acidic to neutral, coarse soils low in N, P, K and S. Coastal saline: pH 6.0 to 8.0 with high salinity in summer.",
            "Balasore (190 NAS; 1,346.4 kg/ha), Bhadrak (166 NAS; 1,123.5 kg/ha), Jajpur (145 / 52 / 133; 1,700.9 kg/ha), Kendrapada (152 / 31 / 126; 1,619.7 kg/ha), Jagatsinghpur (104 / 21 / 81; 1,632.6 kg/ha), Puri (189 / 22 / 90; 1,679.6 kg/ha), coastal Ganjam (406 / 190 / 281; 945.5 kg/ha).",
        ],
        [
            "Odisha (state total)",
            "All 30 districts",
            "Not applicable",
            "6,180 '000 ha total cultivated (2,914 highland, 1,755 medium, 1,511 lowland; 3,648 Kharif irrigated); Total Oilseeds 548.98 '000 ha / 601.84 '000 t (2023–24 context), with soybean unallocated at district level (0.00 Mt rounded in state tables).",
        ],
    ]
    style_table_grid(doc.tables[14], t12_headers, t12_rows, font_pt=7.8, col_widths_in=[1.10, 1.45, 1.75, 2.60])

    # 3. Replace Figure 12 image in P091 & update caption P092
    p91 = doc.paragraphs[91]
    p91_pr = p91._p.pPr
    for child in list(p91._p):
        if child is not p91_pr:
            p91._p.remove(child)
    p91.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p91.paragraph_format.keep_with_next = True
    p91.add_run().add_picture(str(FIG12_PNG), width=Inches(6.6))
    set_caption_text(
        doc.paragraphs[92],
        "Figure 12: (a) District-wise map of Odisha showing soil groups relevant to rainfed kharif soybean (Table 12) with Ganjam highlighted in blue (boundaries: india-maps-data 2011 district set; soil groups: Orissa Review, 2005); (b) zoomed-in map of Ganjam district plotting the verified reference and KVK experimental validation sites listed in Table 15 (Basemap: Esri World Topo).",
        size_pt=9.5,
    )

    # Update Table 13 (T15) source label 'Indian Farming (n.d.)' -> 'Krishna et al. (2026)'
    t15 = doc.tables[15]
    for row in t15.rows[1:]:
        cell_txt = row.cells[2].text.replace("Indian Farming (n.d.)", "Krishna et al. (2026)")
        set_para_text(row.cells[2].paragraphs[0], cell_txt, size_pt=9.0)

    # 4. Section 6.5 (P103, P104) & New Table 15 inserted right after P104
    set_para_text(
        doc.paragraphs[103],
        "Ganjam District (19°04' N–20°17' N, 84°07' E–85°12' E), situated primarily within the East and South-Eastern Coastal Plain agro-climatic zone (OR-4), spans 821,000 ha of geographic area comprising 315,000 ha forest, 406,000 ha cultivated land (~255,000 ha paddy), 19,000 ha current fallow, 6,000 ha other fallow, and 11,000 ha cultivable wasteland (Government of Odisha, 2020; KVK Ganjam-II, 2023). Its 22 community development blocks are split between KVK Ganjam-I, Bhanjanagar (11 northern and hilly blocks) and KVK Ganjam-II, Berhampur (11 southern and coastal blocks), experiencing normal southwest monsoon rainfall of 763.6 mm (with June–September experimental seasonal totals reaching 1,276.2 mm in Kukudakhandi) across red, sporadic black, brown forest, deltaic alluvial, and coastal saline soils (Orissa Review, 2005; Priyadarshini et al., 2025). Germplasm records confirm Ganjam soybean accessions collected as early as 1959 (ICAR-NBPGR, n.d.). Because no images from Ganjam were included in MH-SoyaHealthVision, out-of-state performance under local field conditions remains unmeasured.",
        size_pt=11,
    )
    set_para_text(
        doc.paragraphs[104],
        "Planned External Validation Protocol Across Verified Ganjam Reference Sites (Table 15): To avoid post-hoc uncollected site placeholders while establishing a reproducible regional benchmark, prospective validation across the five verified Ganjam reference coordinates in Figure 12b will follow a standardized protocol: Kharif rainfed and supplemental-irrigated plots (mid-June to July sowing with ICAR-IISR Eastern-Zone cultivars such as RSC 10-46 or MACS 1460), paired same-camera smartphone imaging of both Healthy and Symptomatic foliage on every sampling date to prevent device confounding, plot-level soil texture and pH logging, and documented grower or research-station consent obtained prior to capture.",
        size_pt=11,
    )

    # Create caption + Table 15 cleanly via doc methods, then move XML elements right after doc.paragraphs[104]._p
    p_t15_cap = doc.add_paragraph()
    p_t15_cap.paragraph_format.space_before = Pt(8)
    p_t15_cap.paragraph_format.space_after = Pt(3)
    p_t15_cap.paragraph_format.keep_with_next = True
    set_caption_text(p_t15_cap, "Table 15: Five verified Ganjam District agricultural reference and KVK experimental sites for future regional validation (plotted in Figure 12b).", size_pt=9.5)

    t15_new = doc.add_table(rows=6, cols=5)
    t15_new.style = "Table Grid"
    t15_headers = ["Reference Site (Block)", "Verified Coordinates (Lat, Lon)", "Elev. / Zone", "Soil & Rainfall Profile", "Source / Role"]
    t15_rows = [
        [
            "Kusumi–Bagalati Cluster (Kukudakhandi)",
            "19.2716° N, 84.7370° E (19°16'17.6\" N, 84°44'13.3\" E)",
            "26 m / OR-4",
            "Sandy loam, pH 5.6; June–Sept rainfall up to 1,276.2 mm",
            "Priyadarshini et al. (2025); KVK Ganjam-II FLD site",
        ],
        [
            "Ratanpur (Kukudakhandi)",
            "19.3539° N, 84.7708° E (19°21'14\" N, 84°46'15\" E)",
            "Upland / OR-4",
            "Upland pulse and oilseed station soils; CGWB well W192114084461501",
            "OUAT Central Pulse Research Station & KVK Ganjam-II",
        ],
        [
            "Palur Hills & Coastal Corridor (Rangeilunda / Chhatrapur)",
            "19.3150° N, 84.7941° E (near Gopalpur 19.2586° N, 84.9052° E; Chhatrapur HQ 19.3550° N, 84.9860° E)",
            "Coastal / OR-4",
            "Coastal alluvial and sandy loam corridor; normal SW monsoon 763.6 mm",
            "Berhampur coastal validation corridor; District HQ",
        ],
        [
            "Aska (Aska)",
            "19.6078° N, 84.6713° E",
            "Plains / OR-4",
            "Rushikulya plains irrigated and rainfed alluvial–mixed black transition",
            "KVK Ganjam-II plains benchmark block",
        ],
        [
            "Bellaguntha–Bhanjanagar Belt (Bellaguntha / Bhanjanagar)",
            "19.8658° N, 84.6497° E (Bellaguntha); 19.9247° N, 84.5817° E (Bhanjanagar)",
            "69 m / Northern Belt",
            "Black clay-loam & mixed red–yellow soils; 1,100–1,300 mm annual rainfall",
            "CGWB / KVK Ganjam-I northern hills & upland belt",
        ],
    ]
    style_table_grid(t15_new, t15_headers, t15_rows, font_pt=8.0, col_widths_in=[1.30, 1.85, 0.85, 1.55, 1.35])
    p_spacer = doc.add_paragraph()
    p_spacer.paragraph_format.space_after = Pt(4)

    # Move p_t15_cap, t15_new, p_spacer right after P104 (_p) before P105 (7. Our Contribution)
    anchor_p104 = doc.paragraphs[104]._p
    anchor_p104.addnext(p_spacer._p)
    anchor_p104.addnext(t15_new._tbl)
    anchor_p104.addnext(p_t15_cap._p)

    # 5. Fix References section cleanly: replace broken/yellow refs, remove blogs/scribd, add missing verified refs, sort alphabetically
    ref_heading_idx = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "References")
    existing_refs = []
    for p in doc.paragraphs[ref_heading_idx + 1 :]:
        txt = p.text.strip()
        if not txt:
            continue
        # Remove unverified Global Agriculture blogs and Scribd link; replace P149, P153, P170, P185, P189
        if txt.startswith("Global Agriculture."):
            continue
        if txt.startswith("KVK Ganjam profile.") or "scribd.com" in txt.lower():
            continue
        if txt.startswith("Indian Farming."):
            continue
        if txt.startswith("Plant Health Progress study."):
            continue
        if txt.startswith("Vegetos."):
            continue
        if txt.startswith("Yadav, D. L."):
            continue
        existing_refs.append(txt)

    new_or_fixed_refs = [
        "Brown, M. T., Shim, S., Da Silva, C. R., Waibel, K. G., & Telenko, D. E. P. (2024). Assessing foliar fungicides for soybean disease management and yield in Indiana. Plant Health Progress, 25(1), 43–48. https://doi.org/10.1094/PHP-05-23-0046-RS",
        "Central Insecticides Board and Registration Committee (CIBRC). (2025). Major uses of pesticides: Registered insecticides and fungicides on soybean. Directorate of Plant Protection, Quarantine & Storage, Government of India. https://ppqs.gov.in/divisions/cib-rc/major-uses-of-pesticides",
        "Cruz, C. D., Mills, D., Paul, P. A., & Dorrance, A. E. (2010). Impact of brown spot caused by Septoria glycines on soybean in Ohio. Plant Disease, 94(7), 820–826. https://doi.org/10.1094/PDIS-94-7-0820",
        "Government of Odisha. (2020). Five decades of Odisha agriculture statistics (2020). Directorate of Agriculture and Food Production, Government of Odisha.",
        "Jahagirdar, S. (2018). Trifloxystrobin + tebuconazole 75WG: A new option in management of rust and pod blight diseases of soybean. Vegetos, 31(2), 1–4. https://doi.org/10.5958/2229-4473.2018.00048.4",
        "Krishna, B., Kumar, R., & Kumar, S. (2026). Soybean: A potential option for crop diversification. Indian Farming, 76(8), 07–10. https://epubs.icar.org.in/index.php/IndFarm/article/view/167879",
        "KVK Ganjam-II. (2023). District agricultural contingency plan and profile for Ganjam district (2022–23). Krishi Vigyan Kendra Ganjam-II, Odisha University of Agriculture and Technology.",
        "Pal, B., Sahoo, K., & Mohanty, S. (2025). District-level oilseed crop dynamics in Odisha derived from Odisha Agriculture Statistics 2018–19. Food and Agri Economics Review, 5(1), 15–23.",
        "Priyadarshini, P., Dash, S. N., & Mohapatra, B. K. (2025). Frontline demonstration evaluation at Kusumi–Bagalati cluster, Kukudakhandi block, Ganjam. e-planet, 23(1), 47–50.",
        "Yadav, D. L. (2023). Evaluation of new generation molecules against frogeye leaf spot and pod blight disease in soybean under field condition. Pesticide Science and Pest Control, 2(1). https://doi.org/10.58489/2833-0943/017",
    ]
    all_refs = sorted(set(existing_refs + new_or_fixed_refs), key=lambda s: s.lower())

    # Remove all old ref paragraphs after ref_heading_idx, then append clean sorted APA paragraphs
    ref_paras = list(doc.paragraphs[ref_heading_idx + 1 :])
    for rp in ref_paras:
        rp._p.getparent().remove(rp._p)
    for ref_txt in all_refs:
        np_ref = doc.add_paragraph()
        np_ref.paragraph_format.space_before = Pt(0)
        np_ref.paragraph_format.space_after = Pt(2)
        np_ref.paragraph_format.left_indent = Inches(0.25)
        np_ref.paragraph_format.first_line_indent = Inches(-0.25)
        set_para_text(np_ref, ref_txt, size_pt=9.5)

    # 6. Strip all yellow highlights across entire DOCX & fix all missing spaces after periods
    hl_removed = strip_all_highlights(doc)
    period_fixes = 0
    for p in doc.paragraphs:
        period_fixes += fix_missing_period_spaces_in_para(p)
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    period_fixes += fix_missing_period_spaces_in_para(p)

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

    # Sync updated DOCX, PDF, and Fig 12 into Desktop FINAL_SUBMISSION & MH_SoyaHealthVision_SUBMISSION
    for dst_dir in (DESK_FIN, SUB / "01_manuscript"):
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(docx_out, dst_dir / "Soybean_Leaf_Disease_FINAL.docx")
        shutil.copy2(pdf_out, dst_dir / "main_final.pdf")
        (dst_dir / "figures").mkdir(parents=True, exist_ok=True)
        shutil.copy2(FIG12_PNG, dst_dir / "figures" / "fig12_odisha_ganjam_map.png")
        shutil.copy2(FIG12_PDF, dst_dir / "figures" / "fig12_odisha_ganjam_map.pdf")

    # Copy map generation script cleanly to 03_code/experiments & verify py_compile
    if (SUB / "03_code" / "experiments").exists():
        shutil.copy2(
            ROOT / "revision_v2" / "scripts" / "generate_fig12_odisha_ganjam.py",
            SUB / "03_code" / "experiments" / "18_fig12_odisha_ganjam_map.py",
        )

    # Remove any accidental __pycache__ before zipping
    for pc in SUB.rglob("__pycache__"):
        if pc.is_dir():
            shutil.rmtree(pc)

    # Rebuild Desktop ZIP
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(SUB.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=str(Path("MH_SoyaHealthVision_SUBMISSION") / f.relative_to(SUB)))
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zip_ok = (zf.testzip() is None)

    # Run independent zero-defect audit directly on saved DOCX
    d_chk = docx.Document(str(docx_out))
    hl_left = 0
    for p in d_chk.paragraphs:
        for r in p.runs:
            if r._r.rPr is not None and r._r.rPr.find(qn("w:highlight")) is not None:
                hl_left += 1
    for t in d_chk.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if r._r.rPr is not None and r._r.rPr.find(qn("w:highlight")) is not None:
                            hl_left += 1

    all_text = "\n".join(
        [p.text for p in d_chk.paragraphs]
        + [c.text for t in d_chk.tables for row in t.rows for c in row.cells]
    )
    placeholder_tokens = [
        "[district figures",
        "[village name]",
        "[article title",
        "Global Agriculture",
        "scribd.com",
        "[[",
        "]]",
    ]
    ph_counts = {tok: all_text.lower().count(tok.lower()) for tok in placeholder_tokens}
    ph_total = sum(ph_counts.values())

    miss_periods = find_missing_period_spaces(d_chk)
    tbl_caps = [p.text.split(":")[0].strip() for p in d_chk.paragraphs if re.match(r"^Table\s+\d+:", p.text.strip())]
    fig_caps = [p.text.split(":")[0].strip() for p in d_chk.paragraphs if re.match(r"^Figure\s+\d+:", p.text.strip())]

    # Multi-number / adjacent brackets check in body
    ref_h = next(i for i, p in enumerate(d_chk.paragraphs) if p.text.strip() == "References")
    body_txt = "\n".join([p.text for p in d_chk.paragraphs[:ref_h]] + [c.text for t in d_chk.tables for r in t.rows for c in r.cells])
    multi_b = re.findall(r"\[\d+\s*[,;\-–]\s*\d+", body_txt)
    adj_b = re.findall(r"\]\s*[,;&/\-]?\s*\[", body_txt)

    print(f"Yellow_Highlights_Removed: {hl_removed}")
    print(f"Period_Spaces_Fixed: {period_fixes}")
    print(f"Yellow_Highlights_Count: {hl_left}")
    print(f"Placeholder_Tokens_Count: {ph_total} | detail={ph_counts}")
    print(f"Missing_Period_Space_Count: {len(miss_periods)} | hits={miss_periods[:10]}")
    print(f"Multi_Number_Brackets: {len(multi_b)} | Adjacent_Brackets: {len(adj_b)}")
    print(f"Tables_Count: {len(tbl_caps)} | seq_ok={tbl_caps == [f'Table {i}' for i in range(1, 16)]} ({tbl_caps[0]}..{tbl_caps[-1]})")
    print(f"Figures_Count: {len(fig_caps)} | seq_ok={fig_caps == [f'Figure {i}' for i in range(1, 13)]} ({fig_caps[0]}..{fig_caps[-1]})")
    print(f"Updated_PDF_Pages: {pdf_pages} | Size_MB: {pdf_out.stat().st_size / (1024 * 1024):.2f}")
    print(f"Updated_ZIP_Size_MB: {ZIP_PATH.stat().st_size / (1024 * 1024):.2f} | Zip_Integrity_OK: {zip_ok}")


if __name__ == "__main__":
    main()
