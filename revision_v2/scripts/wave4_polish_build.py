import os, sys, json, re, shutil, zipfile
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = Path(r"D:\MHsoy2")
RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FINAL = ROOT / "final_submission"
FIG_DIR = FINAL / "figures"
REPRO = FINAL / "reproducibility_pack"
DESKTOP = Path(r"C:\Users\NITRO\Desktop\FINAL_SUBMISSION")

# Load verified data directly from disk
grp_st = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))["per_model_5fold"]
sess_st_all = json.loads((RES / "cv_session_stats.json").read_text(encoding="utf-8"))
sess_st = sess_st_all["per_model_5fold"]
oof_cl = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))["oof_confident_learning"]
cv_rhnsr_st = json.loads((RES / "cv_residual_hnsr_stats.json").read_text(encoding="utf-8"))
cnv2_1e4 = json.loads((RES / "convnextv2_lr1e4_full_metrics.json").read_text(encoding="utf-8"))
ver_refs = json.loads((FINAL / "verified_references.json").read_text(encoding="utf-8"))
partd = pd.read_csv(RES / "wave2_partD_baselines.csv")

# Ordered bibliography keys [1]..[61] with clean Unicode typography
REF_LIST = [
    ("shinde2025dataset", "S. Shinde, V. Attar, An Indian UAV and leaf image dataset for integrated crop health assessment of soybean crop, Data in Brief 60 (2025), 111517. doi:10.1016/j.dib.2025.111517."),
    ("mohanty2016using", "S. P. Mohanty, D. P. Hughes, M. Salathé, Using deep learning for image-based plant disease detection, Frontiers in Plant Science 7 (2016), 1419. doi:10.3389/fpls.2016.01419."),
    ("barbedo2018impact", "J. G. A. Barbedo, Impact of dataset size and variety on the effectiveness of deep learning and transfer learning for plant disease classification, Computers and Electronics in Agriculture 153 (2018), 46–53. doi:10.1016/j.compag.2018.08.013."),
    ("ferentinos2018deep", "K. P. Ferentinos, Deep learning models for plant disease detection and diagnosis, Computers and Electronics in Agriculture 145 (2018), 311–318. doi:10.1016/j.compag.2018.01.009."),
    ("too2019comparative", "Too, Edna Chebet; Yujian, Li; Njuki, Sam; Yingchun, Liu, A comparative study of fine-tuning deep learning models for plant disease identification, Computers and Electronics in Agriculture 161 (2019), 272–279. doi:10.1016/j.compag.2018.03.032."),
    ("kaufman2012leakage", "S. Kaufman, S. Rosset, C. Perlich, O. Stitelman, Leakage in data mining: formulation, detection, and avoidance, ACM TKDD 6 (4) (2012), 1–21. doi:10.1145/2382577.2382579."),
    ("roberts2017cross", "D. R. Roberts et al., Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure, Ecography 40 (8) (2017), 913–929. doi:10.1111/ecog.02881."),
    ("mohanty2026multiscale", "Mohanty, Shreeya Smita; Maheshwari, Vaibhav; Aithal, Prakash K.; Jathanna, Roshan David, A multi-scale supervised contrastive framework for cross-domain soybean disease classification using leaf and UAV imagery, Scientific Reports 16 (2026), 24027. doi:10.1038/s41598-026-56162-9."),
    ("hughes2015open", "D. P. Hughes, M. Salathé, An open access repository of images on plant health to enable the development of mobile disease diagnostics, arXiv:1511.08060 (2015)."),
    ("barbedo2019plant", "J. G. A. Barbedo, Plant disease identification from individual lesions and spots using deep learning, Biosystems Engineering 180 (2019), 96–107. doi:10.1016/j.biosystemseng.2019.02.002."),
    ("singh2020plantdoc", "D. Singh, N. Jain, P. Jain, P. Kayal, S. Kumawat, N. Batra, PlantDoc: a dataset for visual plant disease detection, in: Proc. 7th ACM IKDD CoDS and 25th COMAD (2020), 249–253. doi:10.1145/3371158.3371196."),
    ("sandler2018mobilenetv2", "M. Sandler, A. Howard, M. Zhu, A. Zhmoginov, L.-C. Chen, MobileNetV2: inverted residuals and linear bottlenecks, in: Proc. CVPR (2018), 4510–4520. doi:10.1109/CVPR.2018.00474."),
    ("howard2019searching", "A. Howard et al., Searching for MobileNetV3, in: Proc. ICCV (2019), 1314–1324. doi:10.1109/ICCV.2019.00140."),
    ("tan2019efficientnet", "M. Tan, Q. V. Le, EfficientNet: rethinking model scaling for convolutional neural networks, in: Proc. ICML (2019), 6105–6114."),
    ("mehta2022mobilevit", "S. Mehta, M. Rastegari, MobileViT: light-weight, general-purpose, and mobile-friendly vision transformer, in: Proc. ICLR (2022)."),
    ("atila2021plant", "Ü. Atila, M. Uçar, K. Akyol, E. Uçar, Plant leaf disease classification using EfficientNet deep learning model, Ecological Informatics 61 (2021), 101182. doi:10.1016/j.ecoinf.2020.101182."),
    ("karthik2020attention", "Karthik, R.; Hariharan, M.; Anand, Sundar; Mathikshara, Priyanka; Johnson, Annie; Menaka, R., Attention embedded residual CNN for disease detection in tomato leaves, Applied Soft Computing 86 (2020), 105933. doi:10.1016/j.asoc.2019.105933."),
    ("liu2021swin", "Z. Liu et al., Swin transformer: hierarchical vision transformer using shifted windows, in: Proc. ICCV (2021), 10012–10022. doi:10.1109/ICCV48922.2021.00986."),
    ("liu2022convnet", "Z. Liu, H. Mao, C.-Y. Wu, C. Feichtenhofer, T. Darrell, S. Xie, A ConvNet for the 2020s, in: Proc. CVPR (2022), 11976–11986. doi:10.1109/CVPR52688.2022.01167."),
    ("woo2023convnextv2", "S. Woo, S. Debnath, R. Hu, X. Chen, Z. Liu, I. S. Kweon, S. Xie, ConvNeXt V2: co-designing and scaling ConvNets with masked autoencoders, in: Proc. CVPR (2023), 16133–16144. doi:10.1109/CVPR52729.2023.01548."),
    ("mehta2023separable", "S. Mehta, M. Rastegari, Separable self-attention for mobile vision transformers, TMLR (2023)."),
    ("raghu2021vision", "M. Raghu, T. Unterthiner, S. Kornblith, C. Zhang, A. Dosovitskiy, Do vision transformers see like convolutional neural networks?, in: NeurIPS (2021)."),
    ("shinde2026spgt", "S. Shinde, V. Z. Attar, A data-centric SPGT-ConvTransformer framework for UAV-based soybean disease classification, IEEE Access 14 (2026), 87881–87898. doi:10.1109/ACCESS.2026.3701278."),
    ("nath2026smart", "S. Nath, S. K. Biswas, S. Majumdar, K. Kumar, T. Acharjee, Smart farming using deep learning: detection of soybean leaf disease from UAV-captured images, in: ESIC (2026), 109–114. doi:10.1109/ESIC68176.2026.11495636."),
    ("deng2009imagenet", "J. Deng et al., ImageNet: a large-scale hierarchical image database, in: Proc. CVPR (2009), 248–255. doi:10.1109/CVPR.2009.5206848."),
    ("efron1993bootstrap", "B. Efron, R. J. Tibshirani, An Introduction to the Bootstrap, Chapman & Hall/CRC (1993). doi:10.1201/9780429246593."),
    ("mcnemar1947note", "Q. McNemar, Note on the sampling error of the difference between correlated proportions or percentages, Psychometrika 12 (2) (1947), 153–157. doi:10.1007/BF02295996."),
    ("dietterich1998approximate", "T. G. Dietterich, Approximate statistical tests for comparing supervised classification learning algorithms, Neural Computation 10 (7) (1998), 1895–1923. doi:10.1162/089976698300017197."),
    ("bouthillier2021accounting", "X. Bouthillier et al., Accounting for variance in machine learning benchmarks, in: MLSys (2021)."),
    ("geirhos2020shortcut", "R. Geirhos et al., Shortcut learning in deep neural networks, Nature Machine Intelligence 2 (2020), 665–673. doi:10.1038/s42256-020-00257-z."),
    ("noyan2022uncovering", "M. A. Noyan, Uncovering bias in the PlantVillage dataset, arXiv:2206.04374 (2022)."),
    ("guo2017calibration", "C. Guo, G. Pleiss, Y. Sun, K. Q. Weinberger, On calibration of modern neural networks, in: Proc. ICML (2017), 1321–1330."),
    ("selvaraju2017gradcam", "R. R. Selvaraju et al., Grad-CAM: visual explanations from deep networks via gradient-based localization, in: Proc. ICCV (2017), 618–626. doi:10.1109/ICCV.2017.74."),
    ("northcutt2021confident", "C. G. Northcutt, L. Jiang, I. L. Chuang, Confident learning: estimating uncertainty in dataset labels, JAIR 70 (2021), 1373–1411. doi:10.1613/jair.1.12125."),
    ("lin2017focal", "T.-Y. Lin, P. Goyal, R. Girshick, K. He, P. Dollár, Focal loss for dense object detection, in: Proc. ICCV (2017), 2980–2988. doi:10.1109/ICCV.2017.324."),
    ("cui2019classbalanced", "Y. Cui, M. Jia, T.-Y. Lin, Y. Song, S. Belongie, Class-balanced loss based on effective number of samples, in: Proc. CVPR (2019), 9268–9277. doi:10.1109/CVPR.2019.00949."),
    ("demsar2006statistical", "Demšar, Janez, Statistical comparisons of classifiers over multiple data sets, Journal of Machine Learning Research 7 (2006), 1–30."),
    ("nadeau2003inference", "C. Nadeau, Y. Bengio, Inference for the generalization error, Machine Learning 52 (2003), 239–281. doi:10.1023/A:1024068626366."),
    ("bouckaert2004evaluating", "R. R. Bouckaert, E. Frank, Evaluating the replicability of significance tests for comparing learning algorithms, in: PAKDD (2004), 3–12. doi:10.1007/978-3-540-24775-3_3."),
    ("he2016deep", "K. He, X. Zhang, S. Ren, J. Sun, Deep residual learning for image recognition, in: Proc. CVPR (2016), 770–778. doi:10.1109/CVPR.2016.90."),
    ("dosovitskiy2021image", "A. Dosovitskiy et al., An image is worth 16×16 words: transformers for image recognition at scale, in: Proc. ICLR (2021)."),
    ("touvron2021training", "Touvron, Hugo; Cord, Matthieu; Douze, Matthijs; Massa, Francisco; Sablayrolles, Alexandre; Jégou, Hervé, Training data-efficient image transformers & distillation through attention, Proc. ICML (2021), 10347–10357. doi:10.48550/arXiv.2012.12877."),
    ("tu2022maxvit", "Z. Tu et al., MaxViT: multi-axis vision transformer, in: Proc. ECCV (2022), 459–479. doi:10.1007/978-3-031-20053-3_27."),
    ("matthews1975comparison", "B. W. Matthews, Comparison of the predicted and observed secondary structure of T4 phage lysozyme, Biochim. Biophys. Acta 405 (1975), 442–451. doi:10.1016/0005-2795(75)90109-9."),
    ("cohen1960coefficient", "J. Cohen, A coefficient of agreement for nominal scales, Educ. Psychol. Meas. 20 (1960), 37–46. doi:10.1177/001316446002000104."),
    ("holm1979simple", "Holm, Sture, A simple sequentially rejective multiple test procedure, Scandinavian Journal of Statistics 6 (1979), 65–70."),
    ("nemenyi1963distribution", "Nemenyi, Peter Bjorn, Distribution-free multiple comparisons, Ph.D. thesis, Princeton University, 1963."),
    ("wightman2019timm", "R. Wightman, PyTorch Image Models (timm), Zenodo (2019). doi:10.5281/zenodo.4414861."),
    ("hendrycks2019benchmarking", "D. Hendrycks, T. Dietterich, Benchmarking neural network robustness to common corruptions and perturbations, in: Proc. ICLR (2019)."),
    ("friedman1937use", "M. Friedman, The use of ranks to avoid the assumption of normality implicit in the analysis of variance, JASA 32 (1937), 675–701. doi:10.1080/01621459.1937.10503522."),
    ("karlekar2020soynet", "A. Karlekar, A. Seal, SoyNet: Soybean leaf diseases classification, Computers and Electronics in Agriculture 172 (2020), 105342. doi:10.1016/j.compag.2020.105342."),
    ("elfatimi2022beans", "E. Elfatimi, R. Eryigit, L. Elfatimi, Beans Leaf Diseases Classification Using MobileNet Models, IEEE Access 10 (2022), 9471–9482. doi:10.1109/ACCESS.2022.3142817."),
    ("bevers2022asdid", "N. Bevers, E. J. Sikora, N. B. Hardy, Pictures of diseased soybean leaves by interactive distance metrics, Computers and Electronics in Agriculture 203 (2022), 107449. doi:10.1016/j.compag.2022.107449."),
    ("wu2023improved", "Q. Wu et al., Identification of soybean leaf diseases via improved ConvNeXt, Scientific Reports 13 (2023), 19141. doi:10.1038/s41598-023-46492-3."),
    ("zhang2023longtail", "Y. Zhang et al., Deep Long-Tailed Learning: A Survey, IEEE TPAMI 45 (2023), 10795–10816. doi:10.1109/TPAMI.2023.3268118."),
    ("vallabhajosyula2024hierarchical", "S. Vallabhajosyula et al., Hierarchical residual vision transformer for plant leaf disease classification, Heliyon 10 (2024), e29912. doi:10.1016/j.heliyon.2024.e29912."),
    ("zhu2024uav", "H. Zhu et al., Research advances on UAV-based crop disease monitoring, Frontiers in Plant Science 15 (2024), 1435016. doi:10.3389/fpls.2024.1435016."),
    ("duhan2025lightweight", "S. Duhan et al., Lightweight MobileNetV2 framework for plant disease classification, Current Plant Biology (2025), 100459. doi:10.1016/j.cpb.2025.100459."),
    ("mendeley_hkbgh5s3b7", "Shinde, Sayali; Attar, Vahida, MH-SoyaHealthVision: An Indian UAV and Leaf Image Dataset for Integrated Crop Health Assessment, Mendeley Data v1 (2024). doi:10.17632/hkbgh5s3b7.1."),
    ("mendeley_6fhphxg297", "Multi-Class Soybean Leaf Disease Dataset: Healthy and Diseased Leaf Images for Machine Learning, Mendeley Data v2 (2026). doi:10.17632/6fhphxg297.2."),
    ("mendeley_bycbh73438", "Images of Soybean Leaves, Mendeley Data v1 (2021). doi:10.17632/bycbh73438.1."),
]

def fmt_ref(idx, key, fb):
    # Explicit exact overrides for the 7 fixed records
    EXACT_OVERRIDES = {
        "too2019comparative": "Too, Edna Chebet; Yujian, Li; Njuki, Sam; Yingchun, Liu, A comparative study of fine-tuning deep learning models for plant disease identification, Computers and Electronics in Agriculture 161 (2019), 272–279. doi:10.1016/j.compag.2018.03.032.",
        "mohanty2026multiscale": "Mohanty, Shreeya Smita; Maheshwari, Vaibhav; Aithal, Prakash K.; Jathanna, Roshan David, A multi-scale supervised contrastive framework for cross-domain soybean disease classification using leaf and UAV imagery, Scientific Reports 16 (2026), 24027. doi:10.1038/s41598-026-56162-9.",
        "karthik2020attention": "Karthik, R.; Hariharan, M.; Anand, Sundar; Mathikshara, Priyanka; Johnson, Annie; Menaka, R., Attention embedded residual CNN for disease detection in tomato leaves, Applied Soft Computing 86 (2020), 105933. doi:10.1016/j.asoc.2019.105933.",
        "demsar2006statistical": "Demšar, Janez, Statistical comparisons of classifiers over multiple data sets, Journal of Machine Learning Research 7 (2006), 1–30.",
        "touvron2021training": "Touvron, Hugo; Cord, Matthieu; Douze, Matthijs; Massa, Francisco; Sablayrolles, Alexandre; Jégou, Hervé, Training data-efficient image transformers & distillation through attention, Proc. ICML (2021), 10347–10357. doi:10.48550/arXiv.2012.12877.",
        "nemenyi1963distribution": "Nemenyi, Peter Bjorn, Distribution-free multiple comparisons, Ph.D. thesis, Princeton University, 1963.",
        "mendeley_hkbgh5s3b7": "Shinde, Sayali; Attar, Vahida, MH-SoyaHealthVision: An Indian UAV and Leaf Image Dataset for Integrated Crop Health Assessment, Mendeley Data v1 (2024). doi:10.17632/hkbgh5s3b7.1.",
    }
    if key in EXACT_OVERRIDES:
        return f"[{idx}] {EXACT_OVERRIDES[key]}"
    v = ver_refs.get(key)
    if not v or "VERIFIED" not in v.get("status", ""):
        return f"[{idx}] {fb}"
    auths = v.get("authors", [])
    astr = "; ".join(auths[:6]) + ("; et al." if len(auths) > 6 else "") if auths else ""
    title = str(v.get("title", "")).replace("&amp;", "&")
    jrn = str(v.get("journal", v.get("venue", v.get("note_venue", "")))).replace("&amp;", "&")
    vol = v.get("volume", "")
    pg = str(v.get("pages", "")).replace("-", "–")
    yr = v.get("year", "")
    doi = v.get("doi", "")
    parts = [p for p in [astr, title, f"{jrn} {vol}".strip() if jrn else "", f"({yr})" if yr else "", pg] if p]
    s = f"[{idx}] " + ", ".join(parts) + "."
    if doi:
        s += f" doi:{doi}."
    return s

# Update references.bib cleanly
bib_out = ["% Verified References for MH-SoyaHealthVision Final Submission\n"]
def clean_tex(s):
    return str(s).replace("&amp;", "&").replace("&", "\\&").replace("%", "\\%")
for key, fb in REF_LIST:
    v = ver_refs.get(key, {})
    auths = " and ".join(v.get("authors", []) or [])
    title = clean_tex(v.get("title", fb.split(",")[1] if "," in fb else fb))
    jrn = clean_tex(v.get("journal", v.get("venue", "")))
    vol = v.get("volume", "")
    pg = str(v.get("pages", "")).replace("-", "--")
    yr = v.get("year", "")
    doi = v.get("doi", "")
    if not auths: auths = fb.split(",")[0]
    etype = "misc" if "mendeley" in key else ("inproceedings" if "proc" in jrn.lower() or "conf" in jrn.lower() else "article")
    bib_out.append(f"@{etype}{{{key},")
    bib_out.append(f"  author = {{{auths}}},")
    bib_out.append(f"  title = {{{{{title}}}}},")
    if etype == "inproceedings" and jrn: bib_out.append(f"  booktitle = {{{jrn}}},")
    elif etype == "article" and jrn: bib_out.append(f"  journal = {{{jrn}}},")
    elif etype == "misc": bib_out.append(f"  howpublished = {{Mendeley Data}},")
    if vol: bib_out.append(f"  volume = {{{vol}}},")
    if pg: bib_out.append(f"  pages = {{{pg}}},")
    if yr: bib_out.append(f"  year = {{{yr}}},")
    if doi: bib_out.append(f"  doi = {{{doi}}},")
    bib_out.append("}\n")
(FINAL / "references.bib").write_text("\n".join(bib_out), encoding="utf-8")

# ==============================================================================
# BUILD PRINT-GRADE DOCX (Soybean_Leaf_Disease_FINAL.docx)
# ==============================================================================
doc = docx.Document()
for s in doc.sections:
    s.top_margin = Inches(0.8); s.bottom_margin = Inches(0.8)
    s.left_margin = Inches(0.8); s.right_margin = Inches(0.8)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(11)
normal.paragraph_format.line_spacing = 1.15
normal.paragraph_format.space_after = Pt(5)

def add_h1(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12); p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(txt); r.bold = True; r.font.size = Pt(13); r.font.name = "Times New Roman"
    return p

def add_h2(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9); p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(txt); r.bold = True; r.font.size = Pt(11.5); r.font.name = "Times New Roman"
    return p

def add_p(txt, bold=False, italic=False, align=None, size=11, keep_next=False):
    p = doc.add_paragraph()
    if align is not None: p.alignment = align
    p.paragraph_format.keep_with_next = keep_next
    r = p.add_run(txt)
    r.bold = bold; r.italic = italic; r.font.name = "Times New Roman"; r.font.size = Pt(size)
    return p

def add_eq(eq_text, eq_num):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
    r1 = p.add_run(f"{eq_text}      ({eq_num})")
    r1.italic = True; r1.font.name = "Cambria Math"; r1.font.size = Pt(10.5)
    return p

table_captions_seen = []
fig_captions_seen = []

def set_cell_margins(cell, top=50, bottom=50, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_table(caption, headers, rows, font_pt=8.5, col_widths_in=None, keep_together=True):
    table_captions_seen.append(caption)
    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(8); p_cap.paragraph_format.space_after = Pt(3)
    p_cap.paragraph_format.keep_with_next = True
    colon_idx = caption.find(":")
    if colon_idx != -1:
        r_b = p_cap.add_run(caption[:colon_idx + 1])
        r_b.bold = True; r_b.font.name = "Times New Roman"; r_b.font.size = Pt(9.5)
        r_i = p_cap.add_run(caption[colon_idx + 1:])
        r_i.italic = True; r_i.font.name = "Times New Roman"; r_i.font.size = Pt(9.5)
    else:
        r_b = p_cap.add_run(caption); r_b.bold = True; r_b.font.size = Pt(9.5)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Header row: <w:tblHeader/> + <w:cantSplit/> + keep_with_next
    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr_trPr.append(OxmlElement("w:cantSplit"))

    hdr_cells = tbl.rows[0].cells
    for j, h in enumerate(headers):
        if col_widths_in:
            hdr_cells[j].width = Inches(col_widths_in[j])
        set_cell_margins(hdr_cells[j])
        p = hdr_cells[j].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(str(h))
        r.bold = True; r.font.name = "Times New Roman"; r.font.size = Pt(font_pt); r.font.color.rgb = RGBColor(255, 255, 255)
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="1F5F8B"/>')
        hdr_cells[j]._tc.get_or_add_tcPr().append(shading)

    for i, row in enumerate(rows):
        trPr = tbl.rows[i + 1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        cells = tbl.rows[i + 1].cells
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        is_last = (i == len(rows) - 1)
        for j, val in enumerate(row):
            if col_widths_in:
                cells[j].width = Inches(col_widths_in[j])
            set_cell_margins(cells[j])
            p = cells[j].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if keep_together and not is_last:
                p.paragraph_format.keep_with_next = True
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"; r.font.size = Pt(font_pt)
            shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg}"/>')
            cells[j]._tc.get_or_add_tcPr().append(shading)

    doc.add_paragraph().paragraph_format.space_after = Pt(3)

def add_fig(png_name, caption, width_in=6.4):
    fig_captions_seen.append(caption)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(FIG_DIR / png_name), width=Inches(width_in))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(6)
    colon_idx = caption.find(":")
    if colon_idx != -1:
        rb = p_cap.add_run(caption[:colon_idx + 1]); rb.bold = True; rb.italic = True; rb.font.name = "Times New Roman"; rb.font.size = Pt(9.5)
        ri = p_cap.add_run(caption[colon_idx + 1:]); ri.italic = True; ri.font.name = "Times New Roman"; ri.font.size = Pt(9.5)
    else:
        ri = p_cap.add_run(caption); ri.italic = True; ri.font.name = "Times New Roman"; ri.font.size = Pt(9.5)

# Title & Anonymous Header
p_title = doc.add_paragraph()
p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
rt = p_title.add_run("Acquisition-Bias Auditing, Session-Blocked Evaluation, and Hard-Class Analysis for Six-Class Soybean Leaf Disease Recognition")
rt.bold = True; rt.font.size = Pt(15); rt.font.name = "Times New Roman"
add_p("Anonymous Author(s) — Double-Blind Peer Review Manuscript (Submitted to Computers and Electronics in Agriculture)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=10)

# Abstract (Requirement 1 fixed!)
add_h1("Abstract")
add_p(
    "Reported accuracies for field soybean disease classification depend heavily on which diagnostic classes are retained and whether evaluation splits prevent acquisition-session leakage. "
    "We audit the MH-SoyaHealthVision collection (2,782 raw leaf photographs; 2,842 raw UAV frames) and identify three critical confounders overlooked in prior work. "
    "First, SHA-256 hashing removes 13 exact duplicate leaf files and 7 UAV files; all 13/13 leaf duplicates and 4/7 UAV duplicates span conflicting class labels across identical pixels. "
    "Second, a 100.0% EXIF hardware census of all 2,769 curated leaf images reveals complete acquisition separation: 204/204 healthy leaves were captured in 2023 on a Samsung SM-A135F (4:3 aspect ratio, 3.07 MB median), whereas 2,565/2,565 diseased leaves were captured in 2024 on a Samsung Galaxy F34 5G (1:1 aspect ratio, 1.91–1.98 MB median). "
    "Consequently, a metadata-only HistGradientBoosting classifier achieves 88.17% Healthy F1 from image dimensions and file size alone (96.47% with capture date; collapsing to 3.77% after 1:1 uniform re-encoding), and background-only CNNs trained with all central leaf tissue masked to gray still reach 97.62%–98.80% Healthy F1. "
    "Third, grouping by image content leaves 95.67% capture-date overlap between Fold-0 test and train splits. Across a full 5-fold × 3-seed cross-validation (90 runs; 45 group-split vs. 45 strict 0.00% session-blocked runs), ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 drop by 2.07 pp (74.99% to 72.92% Macro-F1), 1.60 pp (74.62% to 73.01%), and 1.27 pp (73.33% to 72.07%), with 5-diseased-only Macro-F1 at 66.54%–67.75% under session blocking and non-significant differences across backbones (Friedman p = 0.4493; Nadeau–Bengio Holm p ≥ 0.92). "
    "Zero-shot external evaluation across N = 1,027 non-Samsung soybean leaves (PlantDoc n = 56; Mendeley 10.17632/6fhphxg297.2 n = 188; Mendeley 10.17632/bycbh73438.1 n = 783) confirms external Healthy Recall drops to 19.79%–32.29% on Motorola/Canon imagery. "
    "On the hardest necrotic-spot triad (Rust, Septoria, Frog-eye), calibrated 448 × 448 Residual-HNSR fusion lifts 5-fold ConvNeXt-Tiny Macro-F1 from 75.41% to 76.21% (+5.03 pp Frog-eye F1) and reduces ECE from 0.0597 to 0.0527, while out-of-fold Confident Learning flags 231/2,769 (8.34%) disputed annotations concentrated in necrotic classes. "
    "Finally, native 320 × 320 hardware profiling on an RTX 4050 exposes batch-1 launch overhead (MobileViT-v2 19.7% GPU-busy vs. ConvNeXt-Tiny 57.0%) and a 20.76% INT8 agreement failure for dynamic-quantized MobileViT-v2 ONNX, whereas FP32 ONNX retains 99.82% agreement at 34.4 ms CPU latency."
)
add_p("Keywords: Soybean; leaf disease classification; acquisition bias; session-blocked cross-validation; shortcut learning; calibration; external validation; edge deployment.", italic=True, size=10)

# Section 1
add_h1("1. Introduction")
add_p(
    "Soybean underpins oilseed production across Maharashtra (~3.8 million hectares), where foliar fungal, viral, and insect stresses cause substantial seasonal yield losses [1]. "
    "Visual field scouting is subjective and slow, motivating smartphone and unmanned aerial vehicle (UAV) computer vision pipelines [2, 3]. However, field photographs introduce soil clutter, specular glare, variable lighting, and capture-protocol artifacts rarely present in controlled laboratory datasets such as PlantVillage [3, 4, 9, 31]. "
    "Weak split strategies—particularly image-level random splitting over burst or multi-view acquisitions—allow near-identical backgrounds or capture sessions to straddle train and test splits, inflating accuracy beyond real deployment capability [5, 6, 7]."
)
add_p(
    "A critical gap remains in benchmarks built on the MH-SoyaHealthVision dataset [1]. While MH-SoyaHealthVision releases six ground leaf classes and four UAV classes, prior published studies on the foliar subset excluded the two hardest necrotic spot diseases—Septoria brown spot and Frog-eye leaf spot—reporting >87% accuracy on four easier classes [8]. "
    "Moreover, none of the prior studies audited cross-class exact duplicates, camera EXIF metadata, capture-session overlap, calibration, shortcut perturbations, or zero-shot external generalization across independent cameras [8, 23, 24]."
)
add_p("We formulate four research questions (RQs):")
add_p("• RQ1 (Class-Space & Error Decomposition): How much of the performance gap between four-class and six-class leaf models stems from arithmetic class-averaging dilution versus true inter-class spill-over into Septoria and Frog-eye, and what happens when Healthy is excluded (5-diseased-only)?")
add_p("• RQ2 (Acquisition Bias & Session Leakage): Do camera hardware, image geometry, or capture-date session shortcuts explain the near-perfect Healthy class scores, and how strongly do 5-fold × 3-seed metrics change under strict 0.00% capture-date session blocking, shortcut removal, and zero-shot external evaluation?")
add_p("• RQ3 (Architectural & Hard-Class Refinement): Across nine CNN, Transformer, and hybrid backbones, does model choice or learning-rate tuning govern six-class generalization, and can 448 × 448 Hierarchical Necrotic-Spot Refinement (HNSR / Calibrated Residual-HNSR) or acquisition-invariant augmentation overcome the necrotic-spot bottleneck?")
add_p("• RQ4 (Reliability, Explainability & Edge Deployment): How reliable are model probabilities (ECE, NLL, temperature scaling), visual attributions (Grad-CAM deletion AUC), dataset labels (N = 2,769 OOF Confident Learning), and real hardware efficiency (true PyTorch FLOPs vs. thop GMACs, GPU-busy fraction, and CPU ONNX FP32 vs. INT8)?")
add_p(
    "Our six core contributions are: (1) a complete forensic audit of all 5,624 raw images revealing 13/13 cross-class exact SHA-256 leaf conflicts and a 100.0% Samsung SM-A135F vs. Galaxy F34 5G EXIF separation; "
    "(2) direct causal shortcut proofs via metadata GBDTs, 9 stress perturbations, 1:1 re-encoding, leaf-only vs. background-only CNN probes, and zero-shot external testing on N = 1,027 non-Samsung soybean leaves; "
    "(3) a full 90-run (5-fold × 3-seed × 3 backbones × 2 protocols) statistical benchmark with Friedman/Nemenyi, Nadeau–Bengio Holm tests, and N = 2,769 OOF McNemar tests; "
    "(4) a 9-architecture leaderboard revealing shared-LR sensitivity on ConvNeXt-V2 (FCMAE-GRN); "
    "(5) 5-fold validation of Hard-HNSR and Calibrated Residual-HNSR (448 × 448) plus N = 2,769 OOF Confident Learning; and "
    "(6) rigorous hardware profiling separating multiply–accumulate counts from true FLOPs, GPU kernel launch overhead, and ONNX INT8 accuracy collapse."
)

# Section 2
add_h1("2. Related Work")
add_p(
    "Early plant pathology systems shifted from hand-crafted color and texture descriptors to CNNs trained on PlantVillage [2, 9, 10], while PlantDoc exposed the domain drop caused by natural field clutter [11]. "
    "Soybean-specific recognition progressed through SoyNet [51], mobile bean/legume CNNs [52], and the interactive ASDID soybean benchmark [53], alongside improved ConvNeXt variants [54], deep long-tailed learning strategies [55], hierarchical residual Vision Transformers [56], UAV crop-disease surveys [57], and lightweight MobileNetV2 edge deployments [58]. "
    "Modern vision backbones span pure ConvNets (ResNet-50 [40], EfficientNet [14], ConvNeXt [19], ConvNeXt V2 with Global Response Normalization [20]), hierarchical and global transformers (ViT [41], DeiT [42], Swin [18], MaxViT [43]), and lightweight edge hybrids (MobileNetV2/V3 [12, 13], MobileViT [15], MobileViT-v2 with linear separable attention [21])."
)
add_p(
    "On MH-SoyaHealthVision [1], Mohanty et al. [8] (PMC13439456) reported 87.08% accuracy on four leaf classes using an image-level 70:15:15 stratified split without cryptographic duplicate filtering or session blocking, omitting Septoria brown spot and Frog-eye leaf spot. "
    "On the UAV subset, Shinde and Attar [23] achieved 99.30% with SPGT-ConvTransformer and Nath et al. [24] reported 99.15% with ResNet-50 on augmented data. "
    "Concurrent machine learning methodology emphasizes accounting for variance across folds and seeds [29, 37, 38, 39], probing shortcut learning and background bias [30, 31], calibrating predictive uncertainty [32], verifying Grad-CAM faithfulness [33], and flagging label noise via Confident Learning [34]. Table 1 situates this work relative to prior MH-SoyaHealthVision studies."
)

add_table(
    "Table 1: Comparison of prior MH-SoyaHealthVision studies with this work.",
    ["Study", "Modality", "Classes", "Backbones / Method", "Split & Leakage Control", "Duplicate & Bias Audit"],
    [
        ["Shinde & Attar [1] (2025)", "Leaf + UAV", "6 / 4", "Dataset descriptor (DiB)", "None (raw release)", "Unfiltered (2,782 leaf / 2,842 UAV)"],
        ["Mohanty et al. [8] (2026)", "Leaf + UAV", "4 / 4", "MaxViT + ConvNeXt (87.08% leaf)", "Image-level 70:15:15", "Not reported; drops Septoria & Frog-eye"],
        ["Shinde & Attar [23] (2026)", "UAV", "4", "SPGT-ConvTransformer (99.30%)", "Image-level 70:15:15", "Not reported"],
        ["Nath et al. [24] (2026)", "UAV", "4", "ResNet-50 (99.15% aug.)", "Not stated", "Not reported"],
        ["This Work", "Leaf + UAV", "6, 5, 4 / 4", "9 Backbones + 448 px Res-HNSR", "5-Fold × 3-Seed Group & 0% Session-Blocked", "SHA-256 (13/13 leaf conflicts), dHash, 100% EXIF, BG-probe, 3 External DS"],
    ],
    font_pt=8.2,
    col_widths_in=[1.1, 0.75, 0.65, 1.4, 1.35, 1.65]
)

# Section 3
add_h1("3. Data, EXIF Hardware Forensics & Split Protocols")
add_p(
    "We downloaded Mendeley Data Version 1 of MH-SoyaHealthVision (DOI: 10.17632/hkbgh5s3b7.1) [1, 59]. "
    "Inspection of all raw files yields 2,782 ground leaf photographs and 2,842 UAV frames (5,624 total). "
    "Frog-eye leaf spot contains 169 raw images rather than the 222 reported in the descriptor table [1], accounting for the 53-image foliar discrepancy, while UAV contains 2,842 frames (independently corroborated by the HuggingFace AgML mirror, confirming the Mendeley V1 archive count is upstream rather than a download truncation)."
)
add_p(
    "Cross-Class Duplicate & Near-Duplicate Label-Conflict Audit: Cryptographic SHA-256 hashing across all 5,624 raw images detects 13 exact duplicate pairs in leaf (0 same-class; 13/13 spanning conflicting class labels, specifically 5 mosaic virus vs. pest attack, 7 mosaic virus vs. rust, and 1 frog-eye leaf spot vs. mosaic virus) and 7 exact duplicate pairs in UAV (3 same-class; 4/7 spanning conflicting labels: mosaic virus vs. pest attack). "
    "Removing one copy per exact hash leaves 2,769 curated leaf images and 2,835 curated UAV frames. A 64-bit dHash audit finds 13 exact-matching clusters in leaf at both Hamming ≤ 4 and ≤ 8 (all 13 corresponding to the SHA-256 conflicts), whereas UAV exhibits 77 clusters at Hamming ≤ 4 (73 same-class, 4 conflicting) and 107 clusters at ≤ 8 (102 same-class, 5 conflicting, including 1 pest attack vs. rust pair)."
)
add_fig("fig01_class_examples.png", "Figure 1: Representative 320 × 320 centre-cropped samples across all six foliar classes in MH-SoyaHealthVision.")
add_fig("fig02_dataset_exif_splits.png", "Figure 2: (a) Curated leaf counts vs. Data in Brief descriptor; (b) 100.0% EXIF hardware separation across all 2,769 leaf images; (c) Train–test session/cluster overlap across split protocols.")

add_p(
    "100.0% EXIF Hardware & Firmware Census (Table 2): Parsing EXIF headers across all 2,769 curated leaf images reveals a strict acquisition split: 204/204 healthy images (100.0%) were captured in 2023 on a Samsung SM-A135F (170 at 4080 × 3060 4:3, 34 at rotated/other resolutions; median 3.07 MB; firmware A135FXXS3BWA2 for 194 images and Windows Photo Editor for 10), whereas 2,565/2,565 diseased images (100.0%) were captured in 2024 on a Samsung Galaxy F34 5G (2,476 at 3056 × 3056 1:1, 45 at 4080 × 3060, 11 at 6112 × 6112, 33 other; median 1.91–1.98 MB; firmware E346BXXS5CXH1 or E346BXXU4CXE1). File size alone separates Healthy from Diseased with 0.9434 ROC-AUC. UAV frames contain zero EXIF metadata."
)
add_table(
    "Table 2: Complete 2,769-image resolution, file-size, capture-year, and EXIF hardware/firmware census.",
    ["Class", "N", "3056×3056", "4080×3060", "6112×6112", "Other", "Med MB", "Year", "100% EXIF Camera Model (Count)"],
    [
        ["Healthy", "204", "0", "170", "0", "34", "3.07", "2023", "SM-A135F (194 BWA2; 10 WinEditor)"],
        ["Mosaic virus", "706", "675", "19", "0", "12", "1.98", "2024", "Galaxy F34 5G (605 CXH1; 101 CXE1)"],
        ["Rust", "845", "828", "5", "3", "9", "1.97", "2024", "Galaxy F34 5G (805 CXH1; 40 CXE1)"],
        ["Pest attack", "577", "548", "13", "5", "11", "1.94", "2024", "Galaxy F34 5G (501 CXH1; 76 CXE1)"],
        ["Septoria", "268", "259", "8", "0", "1", "1.91", "2024", "Galaxy F34 5G (234 CXH1; 34 CXE1)"],
        ["Frog-eye", "169", "166", "0", "3", "0", "1.93", "2024", "Galaxy F34 5G (169 CXH1)"],
    ],
    font_pt=7.5,
    col_widths_in=[0.85, 0.38, 0.72, 0.72, 0.72, 0.45, 0.52, 0.44, 2.1]
)

add_p(
    "Metadata Shortcut & Capture-Session Leakage (Table 3): Leaf filenames encode 43 distinct capture dates with 53.56% weighted class purity per date. Under standard group-stratified splitting and plain stratified random splitting, 95.67% (530/554) and 94.95% of Fold-0 test images share an identical capture date with training folds (2–4). "
    "A HistGradientBoosting classifier trained solely on image width, height, aspect ratio, file bytes, and bytes-per-pixel achieves 88.17% Healthy F1 (31.05% Acc, 30.45% Macro-F1 vs. 30.51% majority chance), climbing to 96.47% Healthy F1 (46.39% Acc, 42.04% Macro-F1) when adding capture timestamp, while collapsing to 19.93% Macro-F1 (27.88% Acc vs. 32.94% majority chance) on the five diseased classes. "
    "When all images are uniformly center-cropped 1:1 and JPEG re-encoded at 320 × 320 (quality = 85, EXIF stripped), the metadata classifier collapses to 3.77% Healthy F1 (26.71% Acc, 18.56% Macro-F1). Using StratifiedGroupKFold on capture session, we enforce 0.00% capture-date overlap across all five folds."
)
add_table(
    "Table 3: Metadata-only HistGradientBoosting shortcut probe on Fold 0.",
    ["Metadata Feature Set (Fold 0)", "N_test", "Acc (%)", "Macro-F1 (%)", "Healthy F1 (%)", "Majority Chance (%)"],
    [
        ["(a) Raw file properties (w, h, ar, bytes, bpp)", "554", "31.05", "30.45", "88.17", "30.51"],
        ["(b) Raw file properties + capture timestamp", "554", "46.39", "42.04", "96.47", "30.51"],
        ["(c) Raw file properties on 5 diseased classes", "513", "27.88", "19.93", "N/A", "32.94"],
        ["(d) Uniform 1:1 320 × 320 JPEG q = 85 re-encoded", "554", "26.71", "18.56", "3.77", "30.51"],
    ],
    font_pt=8.5,
    col_widths_in=[2.7, 0.65, 0.75, 0.9, 0.9, 1.0]
)

# Section 4 (with clean display equations Eq. 1-4 and zero raw backticks/code formulas!)
add_h1("4. Methodology")
add_p(
    "Standardized Training & 5-Fold × 3-Seed Rotation Protocol: All models are trained in PyTorch 2.14.1+cu130 with timm 1.0.30 on an NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM) using AMP FP16, deterministic cuDNN, batch size 16, AdamW (weight decay 0.05), gradient clipping 1.0, label smoothing ϵ = 0.1, and WeightedRandomSampler. "
    "Training runs 15 epochs: 2 frozen-head warm-up epochs (head lr = 3 × 10⁻³) followed by 13 unfrozen cosine-annealed epochs (backbone lr = 3 × 10⁻⁴, head lr = 3 × 10⁻³). "
    "For every fold f ∈ {0, 1, 2, 3, 4}, test = f, validation = (f + 1) mod 5 (used strictly for best-checkpoint selection and temperature scaling), and train = remaining 3 folds. We evaluate both the group-stratified split (Wave 3A, 45 runs) and the 0.00%-overlap session-blocked split (Wave 3B, 45 runs) across seeds 42, 43, and 44."
)
add_p(
    "Expanded Baselines & LR Sensitivity: Alongside our three core architectures (ConvNeXt-Tiny, Swin-Tiny, MobileViT-v2), we benchmark six additional ImageNet-1k timm backbones on Fold 0: ResNet-50 (320 × 320), EfficientNet-B0 (320 × 320), ViT-Small (224 × 224), DeiT-Small (224 × 224), MaxViT-Tiny (224 × 224), and ConvNeXt-V2-Tiny (320 × 320, evaluated at both shared lr = 3 × 10⁻⁴ and tuned lr = 1 × 10⁻⁴ to test FCMAE-GRN stability)."
)
add_p(
    "HNSR & Calibrated Residual-HNSR (448 × 448): To target the necrotic-spot triad S = {frog_eye_leaf_spot, rust, septoria_brown_spot}, we train three-class 448 × 448 specialists directly from raw images (short-side resize to 512 px followed by 448 × 448 crop, micro-batch 8 with 2 gradient accumulation steps) across all five folds using Class-Balanced Focal Loss [35, 36] with β = 0.999 and γ = 2.0 on a standard shuffled loader:"
)
add_eq("L_CBF(z, y) = −((1 − β) / (1 − β^(n_y))) · (1 − p_t)^γ · log(p_t)", "1")
add_p(
    "In Hard-HNSR, specialist probabilities p_B replace generalist conditionals inside S, whereas non-necrotic classes retain generalist probabilities p_A:"
)
add_eq("p_Hard(c | x) = p_A(c | x)  for c ∉ S;   p_Hard(c | x) = (∑_{s ∈ S} p_A(s | x)) · p_B(c | x)  for c ∈ S", "2")
add_p(
    "In Calibrated Residual-HNSR, validation logits strictly select specialist temperature T_B ∈ {0.5, 0.75, 1.0, 1.25, 1.5, 2.0} and residual fusion weight α ∈ {0.0, 0.1, …, 1.0} by combining normalized log-probabilities inside S:"
)
add_eq("log p_S^(res)(x) = α · log(p_A(S | x) / ∑_{s ∈ S} p_A(s | x)) + (1 − α) · log softmax(z_B(x) / T_B)", "3")
add_eq("p_Res(c | x) = (∑_{s ∈ S} p_A(s | x)) · softmax(log p_S^(res)(x))_c  for c ∈ S;   p_A(c | x)  for c ∉ S", "4")
add_p(
    "We also ablate 320 × 320 Class-Balanced Focal Loss and acquisition-invariant augmentation (adding RandomGrayscale p = 0.20 and GaussianBlur p = 0.30). "
    "Causal Shortcut Probes, External Validation & Hardware Auditing: We run (i) 9 image perturbations after 320 × 320 crop, (ii) 1:1 re-encoding, automated foliage-mask leaf-only, and inverted background-only CNN training (replacing masked pixels with neutral gray 128), (iii) zero-shot inference on 3 non-Samsung external benchmarks (N = 1,027), (iv) 15-bin ECE/Brier/NLL calibration via Fold-validation temperature scaling, (v) 10-step Grad-CAM deletion AUC across 120 stratified test images, (vi) N = 2,769 OOF Confident Learning [34], (vii) PyTorch FlopCounterMode vs. thop GMACs, GPU-busy kernel profiling, and ONNX CPU FP32/INT8 benchmarking, and (viii) Friedman/Nemenyi [37, 47, 50], Nadeau–Bengio variance-corrected t-tests (1/J + 1/3, Holm-adjusted) [38, 39, 46], and Pooled OOF exact McNemar tests [27]."
)

# Section 5
add_h1("5. Results")

add_h2("5.1 Single-Split Reference & Controlled 6-to-4 Decomposition (RQ1)")
add_p(
    "On the canonical Fold-0 Seed-42 benchmark (n = 554), ConvNeXt-Tiny attains 77.62% accuracy and 75.85% Macro-F1 (95% CI: 71.74%–79.61%), ahead of MobileViT-v2 (75.81% Acc, 74.15% Macro-F1) and Swin-Tiny (71.84% Acc, 71.13% Macro-F1). "
    "On the 4-class leaf task (n = 467), ConvNeXt-Tiny scores 86.94% Acc / 88.86% Macro-F1, and a 3-model probability ensemble reaches 87.37% Acc / 89.20% Macro-F1 (matching Mohanty et al. [8] 87.08%, p = 0.46). On 4-class UAV (n = 567), MobileViT-v2 reaches 99.47% Acc (3 errors/567), Swin-Tiny 99.29%, and ConvNeXt-Tiny 98.77%. "
    "Controlled 6-to-4 decomposition on the 467 easy-class test images (Table 4) proves that dropping Septoria and Frog-eye inflates Macro-F1 through both arithmetic dilution and prediction spill-over: ConvNeXt-Tiny rises from 80.51% Acc / 86.22% F1 (hard 6-class outputs) to 85.87% Acc / 87.84% F1 when masking hard-class logits at inference, nearly matching the dedicated 4-class model (86.94% / 88.86%). Excluding Healthy altogether (5-diseased-only, n = 513) drops Fold-0 Macro-F1 to 71.02% (ConvNeXt), 68.98% (MobileViT-v2), and 65.60% (Swin). Figure 3 shows verified per-epoch training trajectories directly from the saved CSV logs."
)
add_table(
    "Table 4: Controlled 6-to-4 class-space decomposition and 5-diseased-only evaluation on Fold 0 (Seed 42).",
    ["Model (Fold 0, Seed 42)", "6-Cls Hard (467) Acc / F1", "6-Cls Masked (467) Acc / F1", "Dedicated 4-Cls (467) Acc / F1", "5-Diseased Only (513) Acc / F1"],
    [
        ["ConvNeXt-Tiny", "80.51% / 86.22%", "85.87% / 87.84%", "86.94% / 88.86%", "75.83% / 71.02%"],
        ["MobileViT-v2", "78.80% / 85.05%", "84.37% / 86.70%", "84.15% / 86.49%", "73.88% / 68.98%"],
        ["Swin-Tiny", "72.59% / 81.47%", "83.51% / 85.84%", "84.37% / 86.63%", "69.59% / 65.60%"],
    ],
    font_pt=8.5,
    col_widths_in=[1.4, 1.38, 1.38, 1.37, 1.37]
)
add_fig("fig05_training_curves_verified.png", "Figure 3: Verified per-epoch validation Macro-F1 trajectories read directly from saved CSV logs for (a) 6-class and (b) 4-class leaf runs.")

add_h2("5.2 Full 5-Fold × 3-Seed Group vs. Session-Blocked CV & Formal Statistics (RQ2)")
add_p(
    "Table 5 summarizes all 90 cross-validation runs (45 group-split runs + 45 session-blocked runs with 0.00% capture-date overlap on every fold; Figure 4 and Figure 5). "
    "Under group splitting, 5-fold seed-averaged Macro-F1 is 74.99 ± 0.99% for ConvNeXt-Tiny, 74.62 ± 1.54% for Swin-Tiny, and 73.33 ± 1.06% for MobileViT-v2 (Friedman χ² = 5.20, p = 0.0743; Nemenyi CD = 1.482; Nadeau–Bengio Holm p = 0.138 for ConvNeXt vs. MobileViT, p = 0.793 vs. Swin). "
    "Under strict 0.00%-overlap session blocking, every backbone declines consistently: ConvNeXt-Tiny drops −2.07 pp to 72.92 ± 2.68% (5-diseased −2.41 pp to 67.66%), Swin-Tiny drops −1.60 pp to 73.01 ± 2.45% (5-diseased 67.75%), and MobileViT-v2 drops −1.27 pp to 72.07 ± 2.07% (5-diseased 66.54%), eliminating any significant rank separation (Friedman χ² = 1.60, p = 0.4493; Nadeau–Bengio Holm p ≥ 0.9225). "
    "On Pooled OOF (N = 2,769), exact McNemar confirms Group > Session significantly for ConvNeXt Seed 42 (p = 0.00075, n10 = 220 vs. n01 = 154) and MobileViT Seed 43 (p = 0.0138). Meanwhile, plain random splitting on Fold 0 inflates leaf6 ConvNeXt-Tiny to 79.78% Acc / 78.67% Macro-F1 (and random UAV splitting leaves 5.64% burst-cluster overlap at 99.12% Acc)."
)
add_table(
    "Table 5: Full 5-Fold × 3-Seed Group vs. Session-Blocked cross-validation summary (90 runs, N = 2,769).",
    ["Backbone", "Protocol (5F × 3S)", "5-Fold Acc (%)", "5-Fold F1-6 (%)", "5-Fold F1-5D (%)", "H-F1 (%)", "OOF S42 F1 [95% CI]"],
    [
        ["ConvNeXt-Tiny", "Group (95.7% overlap)", f"{grp_st['convnext_tiny']['acc_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['acc_5fold_sd']:.2f}", f"{grp_st['convnext_tiny']['f1_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['f1_5fold_sd']:.2f}", f"{grp_st['convnext_tiny']['f1_5dis_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['f1_5dis_5fold_sd']:.2f}", "99.60", "75.47 [73.80, 77.19]"],
        ["ConvNeXt-Tiny", "Session (0.0% overlap)", f"{sess_st['convnext_tiny']['acc_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['acc_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['f1_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['f1_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['f1_5dis_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['healthy_f1_5fold_mean']:.2f}", "72.55 [70.74, 74.32]"],
        ["Swin-Tiny", "Group (95.7% overlap)", f"{grp_st['swin_t']['acc_5fold_mean']:.2f} ± {grp_st['swin_t']['acc_5fold_sd']:.2f}", f"{grp_st['swin_t']['f1_5fold_mean']:.2f} ± {grp_st['swin_t']['f1_5fold_sd']:.2f}", f"{grp_st['swin_t']['f1_5dis_5fold_mean']:.2f} ± {grp_st['swin_t']['f1_5dis_5fold_sd']:.2f}", "99.84", "74.60 [72.93, 76.29]"],
        ["Swin-Tiny", "Session (0.0% overlap)", f"{sess_st['swin_t']['acc_5fold_mean']:.2f} ± {sess_st['swin_t']['acc_5fold_sd']:.2f}", f"{sess_st['swin_t']['f1_5fold_mean']:.2f} ± {sess_st['swin_t']['f1_5fold_sd']:.2f}", f"{sess_st['swin_t']['f1_5dis_5fold_mean']:.2f} ± {sess_st['swin_t']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['swin_t']['healthy_f1_5fold_mean']:.2f}", "73.12 [71.45, 74.74]"],
        ["MobileViT-v2", "Group (95.7% overlap)", f"{grp_st['mobilevitv2_100']['acc_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['acc_5fold_sd']:.2f}", f"{grp_st['mobilevitv2_100']['f1_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['f1_5fold_sd']:.2f}", f"{grp_st['mobilevitv2_100']['f1_5dis_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['f1_5dis_5fold_sd']:.2f}", "99.67", "74.11 [72.36, 75.72]"],
        ["MobileViT-v2", "Session (0.0% overlap)", f"{sess_st['mobilevitv2_100']['acc_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['acc_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['f1_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['f1_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['f1_5dis_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['healthy_f1_5fold_mean']:.2f}", "73.04 [71.34, 74.75]"],
    ],
    font_pt=7.8,
    col_widths_in=[0.95, 1.25, 0.95, 0.95, 0.95, 0.55, 1.3]
)
add_fig("fig03_cv_group_vs_session.png", "Figure 4: Full 5-Fold × 3-Seed Group vs. Session-Blocked Macro-F1 across (a) all six leaf classes and (b) five diseased classes.")
add_fig("fig04_confusion_and_perclass.png", "Figure 5: (a) Pooled OOF (N = 2,769) per-class F1 scores; (b) ConvNeXt-Tiny normalized confusion matrix illustrating necrotic-spot overlap.")

add_h2("5.3 Expanded Nine-Architecture Leaderboard & ConvNeXt-V2 LR Sensitivity (RQ3)")
add_p(
    "Table 6 expands Fold-0 evaluation across nine architectures (Figure 6). Under the standardized lr = 3 × 10⁻⁴ schedule, ViT-Small (224 × 224: 75.67% F1), ResNet-50 (320 × 320: 74.62% F1), and MaxViT-Tiny (224 × 224: 73.97% F1) are statistically indistinguishable from ConvNeXt-Tiny (75.85%, McNemar p ≥ 0.067). "
    "Crucially, ConvNeXt-V2-Tiny (FCMAE pre-trained with Global Response Normalization) collapses to 61.14% Macro-F1 (p = 3.17 × 10⁻¹⁵) at shared lr = 3 × 10⁻⁴. A head-replacement audit verifies all 4,614 head parameters and 52,992 GRN parameters unfreeze properly; lowering the backbone LR to 1 × 10⁻⁴ (head 1 × 10⁻³) immediately restores ConvNeXt-V2 to 77.08% Acc, 74.56% Macro-F1 (+13.42 pp), 69.47% 5-Diseased F1, and McNemar p = 0.8199 vs. ConvNeXt-Tiny, proving shared-LR sensitivity rather than architectural weakness."
)
lb_rows = [
    ["ConvNeXt-T", "320", "27.82", "77.62", "75.85", "71.02", "100.00", "56.36", "59.74", "0.7148", "0.9459", "0.0614", "6.72", "Ref"],
    ["ViT-Small", "224", "21.67", "76.71", "75.67", "71.05", "98.80", "58.12", "62.79", "0.7070", "0.9382", "0.0664", "5.67", "0.6965"],
    ["ResNet-50", "320", "23.52", "74.01", "74.62", "69.54", "100.00", "62.32", "62.65", "0.6778", "0.9415", "0.0486", "8.59", "0.0670"],
    ["ConvNeXt-V2 (1e-4)", "320", "27.87", f"{cnv2_1e4['acc']:.2f}", f"{cnv2_1e4['macro_f1_6']:.2f}", f"{cnv2_1e4['macro_f1_5dis']:.2f}", f"{cnv2_1e4['healthy_f1']:.2f}", f"{cnv2_1e4['septoria_f1']:.2f}", f"{cnv2_1e4['frogeye_f1']:.2f}", f"{cnv2_1e4['mcc']:.4f}", f"{cnv2_1e4['ovr_auc']:.4f}", f"{cnv2_1e4['ece_cal']:.4f}", "8.57", f"{cnv2_1e4['mcnemar_p_vs_convnext']:.4f}"],
    ["MobileViT-v2", "320", "4.39", "75.81", "74.15", "68.98", "100.00", "51.38", "60.00", "0.6937", "0.9384", "0.0482", "12.21", "0.2954"],
    ["MaxViT-Tiny", "224", "30.41", "76.53", "73.97", "68.77", "100.00", "54.74", "55.00", "0.7001", "0.9298", "0.0483", "27.81", "0.5811"],
    ["DeiT-Small", "224", "21.67", "74.19", "72.76", "67.56", "98.80", "53.57", "57.53", "0.6710", "0.9390", "0.0902", "6.48", "0.0671"],
    ["Swin-Tiny", "320", "27.52", "71.84", "71.13", "65.60", "98.80", "52.17", "52.87", "0.6518", "0.9510", "0.0732", "18.51", "0.0010"],
    ["EfficientNet-B0", "320", "4.02", "73.10", "71.09", "65.31", "100.00", "50.41", "52.46", "0.6576", "0.9318", "0.0279", "11.32", "0.0199"],
    ["ConvNeXt-V2 (3e-4)", "320", "27.87", "59.75", "61.14", "53.37", "100.00", "39.77", "42.31", "0.5221", "0.9068", "0.0529", "8.57", "3.17e-15"],
]
add_table(
    "Table 6: Nine-architecture Fold-0 leaderboard including ConvNeXt-V2 learning-rate sensitivity.",
    ["Backbone", "Res.", "Params", "Acc", "F1-6", "F1-5D", "H-F1", "Sept", "Frog", "MCC", "AUC", "ECE", "FP16", "p-val"],
    lb_rows,
    font_pt=7.3,
    col_widths_in=[1.12, 0.34, 0.44, 0.42, 0.42, 0.44, 0.46, 0.42, 0.42, 0.48, 0.48, 0.46, 0.42, 0.58]
)
add_fig("fig06_controlled_6to4_and_baselines.png", "Figure 6: (a) Controlled 6-to-4 class-space decomposition on 467 easy-class images; (b) 9-architecture Fold-0 leaderboard.")

add_h2("5.4 Causal Shortcut Probes, Background-Only Training & Zero-Shot External Validation (RQ2)")
add_p(
    "Under 9 shortcut stress perturbations (Table 7, Figure 7a), Gaussian blur (r = 2.5) collapses baseline ConvNeXt-Tiny 5-diseased Macro-F1 from 71.02% to 33.75% (Swin 25.38%), yet Healthy F1 remains 98.77% (ConvNeXt/MobileViT) and 89.19% (Swin). Grayscale drops baseline ConvNeXt 5-diseased F1 to 51.32% while preserving 97.62% Healthy F1. Acquisition-invariant ConvNeXt-Tiny boosts Gaussian blur Macro-F1 by +22.14 pp (44.57% → 66.71%; 5-diseased +26.78 pp to 60.53%) and Grayscale Macro-F1 by +10.31 pp (59.03% → 69.34%)."
)
add_p(
    "Direct Shortcut-Removal & Background-Only Probes (Table 7, Figure 7b): Uniform 1:1 square re-encoding cuts metadata GBDT Healthy F1 to 3.77%, yet fresh CNNs still achieve 98.80%–100.00% Healthy F1 (72.85% ConvNeXt, 71.30% MobileViT-v2 Macro-F1), showing the shortcut lives inside pixel statistics rather than file headers. "
    "Automated foliage masking fell back to the central ellipse (~52.6%–57.9% coverage) on 83%–92% of cluttered field canopies, leaving peripheral background borders (~42%–47% area) in the background-only probe with zero central leaf pixels. Remarkably, background-only ConvNeXt-Tiny and MobileViT-v2 still achieve 60.65% / 58.66% accuracy and 97.62% / 98.80% Healthy F1 (100% Healthy recall) solely from peripheral soil and framing pixels."
)
add_p(
    "Zero-Shot External Validation (N = 1,027 Non-Samsung Leaves, Table 8, Figure 7c): Across three independent CC BY 4.0 external benchmarks with zero Samsung SM-A135F/Galaxy F34 EXIF overlap—PlantDoc Soyabean (n = 56 healthy), Mendeley 10.17632/6fhphxg297.2 (n = 188: 96 healthy, 92 rust on Motorola Moto Z4 and Canon EOS 7D Mark II), and Mendeley 10.17632/bycbh73438.1 (n = 783: 383 healthy, 400 caterpillar/Diabrotica pest)—unconstrained Healthy Recall collapses from 100.0% in-domain to 19.79% (ConvNeXt), 23.96% (MobileViT-v2), and 32.29% (Swin) on Motorola/Canon 6fhphxg297.2 (14.58% for acquisition-invariant ConvNeXt), and 48.21%–76.79% on PlantDoc, predominantly misclassifying non-Samsung healthy leaves as mosaic virus and pest attack. On bycbh73438.1, models predict healthy broadly (92.4%–97.1%) but fail on Brazilian pest damage (0.0%–4.0% pest recall)."
)
add_table(
    "Table 7: Causal shortcut stress perturbations, 1:1 re-encoding, leaf-only, and background-only probes (Fold 0).",
    ["Probe / Perturbation (Fold 0)", "ConvNeXt Acc / F1-6 / F1-5D / H-F1", "MobileViT-v2 Acc / F1-6 / F1-5D / H-F1", "AcqInv-ConvNeXt Acc / F1-6 / F1-5D / H-F1"],
    [
        ["Clean Baseline (320 px cache)", "77.62 / 75.85 / 71.02 / 100.00", "75.81 / 74.08 / 68.90 / 100.00", "77.26 / 75.50 / 70.60 / 100.00"],
        ["Grayscale (L → RGB)", "57.40 / 59.03 / 51.32 / 97.62", "61.55 / 62.33 / 55.04 / 98.80", "69.31 / 69.34 / 63.45 / 98.80"],
        ["Gaussian Blur (r = 2.5)", "44.95 / 44.57 / 33.75 / 98.77", "44.77 / 46.19 / 35.69 / 98.77", "69.86 / 66.71 / 60.53 / 97.62"],
        ["JPEG q = 20", "72.20 / 70.36 / 64.73 / 98.77", "67.51 / 67.74 / 61.29 / 100.00", "77.08 / 75.77 / 70.92 / 100.00"],
        ["Re-encode 1:1 (JPEG q = 85, no EXIF)", "74.91 / 72.85 / 67.66 / 98.80", "72.56 / 71.30 / 65.56 / 100.00", "Not evaluated"],
        ["Leaf-Only (Trained on masked BG)", "76.53 / 75.83 / 71.23 / 98.80", "72.38 / 71.38 / 65.65 / 100.00", "Not evaluated"],
        ["Background-Only (Zero center leaf)", "60.65 / 59.29 / 51.62 / 97.62", "58.66 / 58.23 / 50.12 / 98.80", "Not evaluated"],
    ],
    font_pt=7.8,
    col_widths_in=[1.8, 1.7, 1.7, 1.7]
)
add_table(
    "Table 8: Zero-shot external validation across three independent non-Samsung CC BY 4.0 datasets (N = 1,027).",
    ["External Benchmark (Zero-Shot)", "N", "EXIF Devices", "ConvNeXt H-Rec / MapF1", "Swin H-Rec / MapF1", "MobileViT H-Rec / MapF1", "3-Ens H-Rec / MapF1"],
    [
        ["PlantDoc Soyabean (CC BY 4.0)", "56", "Canon/Nikon/None", "76.79% / N/A", "76.79% / N/A", "48.21% / N/A", "75.00% / N/A"],
        ["Mendeley 6fhphxg297.2 (H+Rust)", "188", "Moto Z4, Canon 7DII", "19.79% / 88.26%", "32.29% / 96.28%", "23.96% / 89.89%", "27.08% / 92.55%"],
        ["Mendeley bycbh73438.1 (H+Pest)", "783", "No EXIF (Brazil)", "97.13% / 32.67%", "95.04% / 32.89%", "92.43% / 36.20%", "97.13% / 32.85%"],
    ],
    font_pt=7.6,
    col_widths_in=[1.55, 0.35, 1.0, 1.0, 1.0, 1.0, 1.0]
)
add_fig("fig07_shortcut_and_external_proof.png", "Figure 7: (a) Stress perturbation robustness; (b) Background-only & 1:1 re-encode probes; (c) Zero-shot External Healthy Recall collapse.")

add_h2("5.5 Five-Fold HNSR (448 × 448), Calibrated Residual-HNSR & Ablations (RQ3)")
add_p(
    "Across all 5 folds (Seed 42, N = 2,769 OOF, Table 9, Figure 8), naive Hard-HNSR yields modest, non-significant gains for ConvNeXt-Tiny (+0.48 pp Macro-F1: 75.41% → 75.89%, Frog-eye +7.34 pp to 58.66%, Septoria −5.45 pp, Pooled OOF McNemar p = 0.536) and drops MobileViT-v2 (−1.43 pp: 74.01% → 72.57%, p = 0.061). "
    "Calibrated Residual-HNSR (fusion weight α and specialist temperature T_B tuned strictly on each fold's validation set) consistently improves both architectures: ConvNeXt-Tiny rises +0.80 pp to 76.21 ± 1.15% Macro-F1 (78.01% Acc, Frog-eye +5.03 pp to 56.35%, ECE 0.0597 → 0.0527, OOF McNemar p = 0.124), and MobileViT-v2 rises +0.37 to +0.48 pp (74.01% → 74.49% Val-F1-opt; Septoria +2.49 pp to 60.97%, ECE 0.0492 → 0.0413, OOF McNemar p = 0.0785). On Fold 0, 320 × 320 Class-Balanced Focal Loss alone improves ConvNeXt-Tiny to 78.70% Acc / 77.21% F1 (ECE 0.0374)."
)
add_table(
    "Table 9: Five-fold (N = 2,769) Baseline Generalist vs. Hard-HNSR vs. Calibrated Residual-HNSR comparison.",
    ["5-Fold Method (Seed 42, N = 2,769)", "Acc (%)", "Macro-F1 (%)", "Rust F1 (%)", "Septoria F1 (%)", "Frog-eye F1 (%)", "ECE", "NB p / OOF McNemar"],
    [
        ["ConvNeXt-T Baseline Generalist", "77.46 ± 0.48", "75.41 ± 0.78", "77.51", "64.48", "51.32", "0.0597", "Reference"],
        ["ConvNeXt-T + Hard-HNSR (448 px)", "77.79 ± 0.95", "75.89 ± 1.85", "78.57", "59.03", "58.66", "0.0464", "p = 0.648 / p = 0.536"],
        ["ConvNeXt-T + Residual-HNSR (Val-NLL)", "78.01 ± 0.57", "76.21 ± 1.15", "78.61", "63.32", "56.35", "0.0527", "p = 0.198 / p = 0.124"],
        ["MobileViT-v2 Baseline Generalist", "75.59 ± 1.10", "74.01 ± 1.57", "75.32", "58.48", "54.00", "0.0492", "Reference"],
        ["MobileViT-v2 + Hard-HNSR (448 px)", "74.61 ± 1.73", "72.57 ± 1.82", "72.80", "57.10", "49.37", "0.0521", "p = 0.292 / p = 0.061"],
        ["MobileViT-v2 + Residual-HNSR (Val-NLL)", "76.16 ± 0.90", "74.38 ± 1.60", "76.16", "60.97", "52.97", "0.0413", "p = 0.331 / p = 0.129"],
    ],
    font_pt=7.8,
    col_widths_in=[1.8, 0.85, 0.85, 0.65, 0.7, 0.7, 0.5, 0.85]
)
add_fig("fig08_hnsr_5fold_comparison.png", "Figure 8: Five-fold (N = 2,769) Baseline Generalist vs. Hard-HNSR vs. Calibrated Residual-HNSR across (a) F1 metrics and (b) ECE calibration.")

add_h2("5.6 Calibration, Grad-CAM Faithfulness & 2,769-Image Confident Learning Audit (RQ4)")
add_p(
    "Across 5 folds × 3 seeds (N = 2,769 OOF), models are moderately calibrated: temperature scaling improves ConvNeXt-Tiny ECE from 0.0539 to 0.0519 (NLL 0.6770 → 0.6756), Swin-Tiny NLL from 0.6504 to 0.6488 (ECE 0.0517), and MobileViT-v2 ECE from 0.0519 to 0.0515. "
    "On Fold 0, a 3-model calibrated ensemble improves Macro-F1 to 76.54% (77.98% Acc, NLL 0.6124). "
    "Grad-CAM 10-step deletion AUC (n = 120 stratified, Figure 9) demonstrates genuine spatial faithfulness for MobileViT-v2 (0.2835 vs. 0.3753 random, gap +0.0918) and ConvNeXt-Tiny (0.3293 vs. 0.3464, gap +0.0171). Swin-Tiny's final post-LayerNorm features[-1] appear near-random (0.3308 vs. 0.3335, gap +0.0027), whereas targeting pre-LN features[-2] restores positive faithfulness (0.3110 vs. 0.3320, gap +0.0210)."
)
add_p(
    f"Full-Dataset Confident Learning (N = 2,769 OOF, 9-Run Calibrated Ensemble): Applying Northcutt et al. [34] across all 2,769 curated images flags {oof_cl['total_disputed']} disputed labels ({oof_cl['pct_disputed']:.2f}%). "
    "Crucially, 0/204 (0.0%) of Healthy images are disputed, whereas necrotic spot classes show the highest ambiguity: Frog-eye 26/169 (15.4%), Septoria 33/268 (12.3%), Rust 88/845 (10.4%), Pest attack 48/577 (8.3%), and Mosaic virus 36/706 (5.1%). "
    "Top disputed pairs are rust → frog-eye (40), rust → septoria (24), mosaic → pest (20), rust → pest (18), and septoria → frog-eye (16), directly explaining why hard-class F1 plateaus around 55%–65%."
)
add_fig("fig09_gradcam_faithfulness.png", "Figure 9: 10-step Grad-CAM pixel deletion AUC vs. random baseline across 120 stratified test images.")

add_h2("5.7 True Hardware Efficiency, Kernel Launch Overhead & ONNX INT8 Deployment (RQ4)")
add_p(
    "Table 10 and Figure 10 resolve the paradox between FLOP count and RTX 4050 latency: although MobileViT-v2 requires 3.2× fewer true PyTorch FLOPs (5.66 GFLOPs; 2.92 thop GMACs) than ConvNeXt-Tiny (18.18 GFLOPs; 9.12 GMACs), it is 1.8× slower at GPU batch size 1 (12.21 ms vs. 6.72 ms FP16) because PyTorch profiler traces show MobileViT-v2 spends only 19.7% of batch-1 wall time executing CUDA kernels (Swin-Tiny 26.4%) versus 57.0% for ConvNeXt-Tiny. At batch size 32 FP16, MobileViT-v2 overtakes ConvNeXt-Tiny (54.90 ms vs. 65.69 ms). "
    "Crucially, CPU ONNX 4-thread profiling uncovers a severe quantization pitfall: FP32 ONNX MobileViT-v2 delivers 34.4 ms CPU inference (16.9 MB, 99.82% PyTorch Top-1 agreement), whereas dynamic INT8 ONNX collapses to 20.76% Top-1 agreement and slows to 512.3 ms (14.9× slower) due to unsupported attention-slice quantization operators. Swin-Tiny INT8 speeds up (113.0 → 79.2 ms, 98.56% agreement), and ConvNeXt-Tiny FP32 ONNX achieves 100.00% agreement at 95.0 ms."
)
add_table(
    "Table 10: Native 320 × 320 hardware efficiency, GPU kernel-busy fraction, and CPU ONNX FP32/INT8 deployment benchmarks.",
    ["Backbone", "Params", "GMACs", "True GFLOPs", "B1 FP16 (ms)", "B32 FP16", "GPU-Busy", "ONNX FP32", "ONNX INT8"],
    [
        ["ConvNeXt-Tiny", "27.82 M", "9.12", "18.18", "6.72 ± 0.73 (197 MB)", "65.69 ms", "57.0%", "95.0 ms (100.0%)", "343.8 ms (98.38%)"],
        ["Swin-Tiny", "27.52 M", "9.93", "19.80", "18.51 ± 3.26 (202 MB)", "102.89 ms", "26.4%", "113.0 ms (100.0%)", "79.2 ms (98.56%)"],
        ["MobileViT-v2", "4.39 M", "2.92", "5.66", "12.21 ± 0.77 (63 MB)", "54.90 ms", "19.7%", "34.4 ms (99.82%)", "512.3 ms (20.76%)"],
    ],
    font_pt=7.5,
    col_widths_in=[0.85, 0.55, 0.50, 0.65, 1.15, 0.62, 0.58, 1.0, 1.0]
)
add_fig("fig10_efficiency_deployment.png", "Figure 10: (a) thop GMACs vs. true PyTorch GFLOPs at 320 × 320; (b) RTX 4050 FP16 latency vs. GPU kernel busy fraction; (c) CPU ONNX FP32 vs. dynamic INT8 latency and Top-1 agreement.")

# Section 6 & 7
add_h1("6. Discussion")
add_p(
    "What the Benchmark Proves & The Acquisition Shortcut Synthesis: Across 90 five-fold CV runs and nine architectures, ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 perform within ~1–2 pp of one another, with zero statistically significant differences once capture-date sessions are blocked (Friedman p = 0.4493). "
    "The apparent 100% Healthy accuracy reported across all in-domain runs is an acquisition shortcut: 100% of healthy leaves come from a 2023 Samsung SM-A135F, 100% of diseased leaves from a 2024 Samsung Galaxy F34 5G, background-only CNNs score 97.62%–98.80% Healthy F1 without any central leaf tissue, and external non-Samsung healthy leaves suffer a 19.79%–32.29% recall collapse."
)
add_p(
    "Why Hard Classes Are a Data/Annotation Ceiling: Removing the 13/13 exact cross-class duplicates is necessary, yet 8.34% of the remaining 2,769 images (up to 15.4% in Frog-eye) exhibit high-margin label ambiguity among visually overlapping necrotic spot lesions. Thus, high-resolution Residual-HNSR (+0.80 pp 5-fold Macro-F1, +5.03 pp Frog-eye F1) improves calibration and fine-lesion sensitivity, but cannot surpass the underlying annotation noise floor."
)
add_p(
    "Deployment Recommendations & Limitations: For mobile/Android edge deployment (such as the 16.8 MB ONNX assets), practitioners must export MobileViT-v2 in FP32 ONNX (34.4 ms CPU, 99.82% agreement) or FP16, never naive dynamic INT8 (20.76% agreement collapse). For server-side batch throughput, MobileViT-v2 leads at batch 32 (54.90 ms) while ConvNeXt-Tiny wins single-image GPU latency (6.72 ms). "
    "Key limitations include single-region Indian collection for MH-SoyaHealthVision, lack of field-plot GPS coordinates requiring capture-date session grouping, and class-subset mismatches in external public benchmarks."
)

add_h1("7. Conclusion")
add_p(
    "This study delivers a rigorous, leakage-aware forensic benchmark of six-class soybean leaf disease classification on MH-SoyaHealthVision. "
    "We prove that prior four-class benchmarks mask diagnostic difficulty via dilution and spill-over, uncover 13/13 cross-class duplicate conflicts and a 100.0% camera-hardware confound driving background shortcuts and external generalization failure, establish 0.00%-overlap session-blocked five-fold performance (~72%–73% Macro-F1 across backbones), validate 448 × 448 Calibrated Residual-HNSR (+0.80 pp, improved ECE), and provide actionable ONNX deployment guidelines."
)

add_h1("Declarations")
add_p("Data and Code Availability: In-domain data come from Mendeley Data v1 (DOI: 10.17632/hkbgh5s3b7.1) [1, 59]. External zero-shot validation benchmarks are publicly available under CC BY 4.0 from PlantDoc (https://github.com/pratikkayal/PlantDoc-Dataset) [11], Mendeley Data (DOI: 10.17632/6fhphxg297.2) [60], and Mendeley Data (DOI: 10.17632/bycbh73438.1) [61]. All evaluation scripts, SHA-256/EXIF manifests, session-blocked 5-fold splits, and OOF confident-learning lists are packaged in the reproducibility bundle (Python 3.13.17, PyTorch 2.14.1+cu130, timm 1.0.30, onnxruntime 1.31.0, RTX 4050) and will be released via GitHub/Zenodo upon publication.")
add_p("CRediT Authorship Contribution Statement: Author 1: Conceptualization, Methodology, Software, Investigation, Formal analysis, Writing – original draft. Author 2: Data curation, Validation, Visualization, Writing – review & editing. Author 3: Supervision, Resources, Project administration, Writing – review & editing.")
add_p("Declaration of Competing Interest: The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.")
add_p("Funding: This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
add_p("Ethics Statement: Not applicable; this study analyzes publicly available plant leaf imagery and involves no human or animal subjects.")
add_p("Declaration of Generative AI and AI-Assisted Technologies in the Writing Process: During the preparation of this work, the authors used AI-assisted coding and editing tools to accelerate statistical scripting, LaTeX/DOCX formatting, and prose clarity checks. After using these tools, the authors reviewed, executed, and independently verified all numerical computations, figures, and manuscript text, and take full responsibility for the content of the publication.")

add_h1("References")
ref_texts = []
for idx, (key, fb) in enumerate(REF_LIST, 1):
    rt_str = fmt_ref(idx, key, fb)
    ref_texts.append(rt_str)
    add_p(rt_str, size=9.5)

docx_out = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
doc.save(docx_out)

# Synchronize main_final.tex figure numbering (Figure 3 = fig05, Figure 4 = fig03, Figure 5 = fig04) & ConvNeXt-V2 (1e-4)
tex_p = FINAL / "main_final.tex"
tex_s = tex_p.read_text(encoding="utf-8")
tex_s = tex_s.replace(
    "all 13/13", "all 13/13"  # no-op check
).replace(
    r"\begin{figure}[htbp]\centering\includegraphics[width=0.95\linewidth]{fig03_cv_group_vs_session.pdf}\caption{5-Fold $\times$ 3-Seed Group vs. Session-Blocked Macro-F1.}\label{fig:cv}\end{figure}" + "\n" +
    r"\begin{figure}[htbp]\centering\includegraphics[width=\linewidth]{fig04_confusion_and_perclass.pdf}\caption{Pooled OOF ($N=2{,}769$) per-class F1 and confusion matrix.}\label{fig:pc}\end{figure}" + "\n" +
    r"\begin{figure}[htbp]\centering\includegraphics[width=0.95\linewidth]{fig05_training_curves_verified.pdf}\caption{Verified per-epoch validation Macro-F1 curves from CSV logs.}\label{fig:tr}\end{figure}",
    r"\begin{figure}[htbp]\centering\includegraphics[width=0.95\linewidth]{fig05_training_curves_verified.pdf}\caption{Verified per-epoch validation Macro-F1 curves from CSV logs.}\label{fig:tr}\end{figure}" + "\n" +
    r"\begin{figure}[htbp]\centering\includegraphics[width=0.95\linewidth]{fig03_cv_group_vs_session.pdf}\caption{5-Fold $\times$ 3-Seed Group vs. Session-Blocked Macro-F1.}\label{fig:cv}\end{figure}" + "\n" +
    r"\begin{figure}[htbp]\centering\includegraphics[width=\linewidth]{fig04_confusion_and_perclass.pdf}\caption{Pooled OOF ($N=2{,}769$) per-class F1 and confusion matrix.}\label{fig:pc}\end{figure}"
)
tex_p.write_text(tex_s, encoding="utf-8")

# Re-export main_final.pdf via MS Word COM & measure exact page count
pdf_out = FINAL / "main_final.pdf"
pdf_pages = "UNKNOWN"
try:
    import win32com.client
    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    wdoc = word.Documents.Open(str(docx_out.resolve()))
    wdoc.Repaginate()
    pdf_pages = wdoc.ComputeStatistics(2)  # wdStatisticPages = 2
    wdoc.SaveAs(str(pdf_out.resolve()), FileFormat=17)
    wdoc.Close(False)
    word.Quit()
except Exception as e:
    pdf_pages = f"ERR ({e})"

# Mirror to Desktop\FINAL_SUBMISSION
for fn in ["Soybean_Leaf_Disease_FINAL.docx", "main_final.pdf", "main_final.tex", "references.bib", "RESPONSE_TO_REVIEWER.docx", "RESPONSE_TO_REVIEWER.md"]:
    fp = FINAL / fn
    if fp.exists():
        shutil.copy2(fp, DESKTOP / fn)
shutil.copytree(FIG_DIR, DESKTOP / "figures", dirs_exist_ok=True)

# ==============================================================================
# FINAL POLISH AUDIT -> D:\MHsoy2\FINAL_POLISH_QA.txt
# ==============================================================================
d_chk = docx.Document(docx_out)
all_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for r in t.rows for c in r.cells])
with zipfile.ZipFile(docx_out, "r") as zf:
    xml_txt = zf.read("word/document.xml").decode("utf-8", errors="replace")
hl_cnt = len(re.findall(r"w:highlight", xml_txt))

SCAN_TOKENS = [
    "`", "->", "+/-", "!", "&amp;", "Chlingaryan", "Vaibhavv", "Dr.Vahida",
    "Fig. 5 in manuscript", "[[", "]]", "PENDING", "TODO", "web demo", "synthetic"
]
scan_res = {tok: all_txt.count(tok) for tok in SCAN_TOKENS}

qa_lines = [
    "=" * 80,
    "FINAL PRINT-GRADE POLISH QA REPORT",
    "=" * 80,
    f"Timestamp: {datetime.now().isoformat(timespec='seconds')}",
    f"DOCX: {docx_out} ({docx_out.stat().st_size} B)",
    f"PDF:  {pdf_out} ({pdf_out.stat().st_size} B) | Pages={pdf_pages}",
    f"Desktop_Mirror: {DESKTOP}",
    "",
    "--- ZERO-DEFECT SCAN COUNTS (ALL MUST BE 0) ---",
    f"  Token counts: {scan_res}",
    f"  yellow_highlights: {hl_cnt}",
    "",
    f"--- TABLE CAPTIONS IN ORDER ({len(table_captions_seen)} tables) ---",
] + [f"  {c}" for c in table_captions_seen] + [
    "",
    f"--- FIGURE CAPTIONS IN ORDER ({len(fig_captions_seen)} figures) ---",
] + [f"  {c}" for c in fig_captions_seen] + [
    "",
    "--- COMPLETED ConvNeXt-V2 (1e-4) TABLE 6 ROW ---",
    f"  Acc={cnv2_1e4['acc']:.2f}%, F1-6={cnv2_1e4['macro_f1_6']:.2f}%, F1-5D={cnv2_1e4['macro_f1_5dis']:.2f}%, H-F1={cnv2_1e4['healthy_f1']:.2f}%, Sept={cnv2_1e4['septoria_f1']:.2f}%, Frog={cnv2_1e4['frogeye_f1']:.2f}%, MCC={cnv2_1e4['mcc']:.4f}, AUC={cnv2_1e4['ovr_auc']:.4f}, ECE={cnv2_1e4['ece_cal']:.4f}, McNemar_p={cnv2_1e4['mcnemar_p_vs_convnext']:.4f}",
    "",
    "--- FIXED REFERENCES [5], [8], [17], [37], [42], [47], [59] ---",
]
for idx_r in [5, 8, 17, 37, 42, 47, 59]:
    qa_lines.append(f"  {ref_texts[idx_r - 1]}")
qa_lines.append("=" * 80)

qa_p = ROOT / "FINAL_POLISH_QA.txt"
qa_p.write_text("\n".join(qa_lines) + "\n", encoding="utf-8")
print(f"PATH: {qa_p}")
print(f"SIZE_BYTES: {qa_p.stat().st_size}")
print(f"LINE_COUNT: {len(qa_lines)}")
