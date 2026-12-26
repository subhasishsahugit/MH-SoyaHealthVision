import os, sys, json, re, csv, shutil, hashlib, zipfile, py_compile, tempfile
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
import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(r"D:\MHsoy2")
RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FINAL = ROOT / "final_submission"
FIG_DIR = FINAL / "figures"
DESK_FIN = Path(r"C:\Users\NITRO\Desktop\FINAL_SUBMISSION")
SUB = Path(r"C:\Users\NITRO\Desktop\MH_SoyaHealthVision_SUBMISSION")
ZIP_PATH = Path(r"C:\Users\NITRO\Desktop\MH_SoyaHealthVision_SUBMISSION.zip")

# Load verified results
grp_st = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))["per_model_5fold"]
sess_all = json.loads((RES / "cv_session_stats.json").read_text(encoding="utf-8"))
sess_st, rq2 = sess_all["per_model_5fold"], sess_all["group_vs_session_rq2"]
oof_cl = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))["oof_confident_learning"]
cv_rhnsr_st = json.loads((RES / "cv_residual_hnsr_stats.json").read_text(encoding="utf-8"))
cnv2_1e4 = json.loads((RES / "convnextv2_lr1e4_full_metrics.json").read_text(encoding="utf-8"))
step1 = json.loads((RES / "critique_resolution_step1.json").read_text(encoding="utf-8"))
ver_refs = json.loads((FINAL / "verified_references.json").read_text(encoding="utf-8"))

flat_m = step1["flat448"]["flat448_metrics"]
both_m = step1["both_copies_dropped"]["models"]
rq2_holm_map = {(r["arch"], r["seed"]): r["p_holm"] for r in step1["rq2_holm"]}
t6_holm_map = {r["model"]: r["p_holm"] for r in step1["table6_holm"]}
gcam_ci = step1["gradcam_ci"]
onnx_sz = step1["onnx_sizes"]

# Ordered bibliography [1]..[61]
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
    ("efron1993bootstrap", "Efron, Bradley; Tibshirani, R.J., An Introduction to the Bootstrap, Chapman & Hall/CRC, New York (1994). doi:10.1201/9780429246593."),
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
    EXACT_OVERRIDES = {
        "too2019comparative": "Too, Edna Chebet; Yujian, Li; Njuki, Sam; Yingchun, Liu, A comparative study of fine-tuning deep learning models for plant disease identification, Computers and Electronics in Agriculture 161 (2019), 272–279. doi:10.1016/j.compag.2018.03.032.",
        "mohanty2026multiscale": "Mohanty, Shreeya Smita; Maheshwari, Vaibhav; Aithal, Prakash K.; Jathanna, Roshan David, A multi-scale supervised contrastive framework for cross-domain soybean disease classification using leaf and UAV imagery, Scientific Reports 16 (2026), 24027. doi:10.1038/s41598-026-56162-9.",
        "karthik2020attention": "Karthik, R.; Hariharan, M.; Anand, Sundar; Mathikshara, Priyanka; Johnson, Annie; Menaka, R., Attention embedded residual CNN for disease detection in tomato leaves, Applied Soft Computing 86 (2020), 105933. doi:10.1016/j.asoc.2019.105933.",
        "efron1993bootstrap": "Efron, Bradley; Tibshirani, R.J., An Introduction to the Bootstrap, Chapman & Hall/CRC, New York (1994). doi:10.1201/9780429246593.",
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
    if doi: s += f" doi:{doi}."
    return s

# ==============================================================================
# BUILD POLISHED MANUSCRIPT DOCX
# ==============================================================================
doc = docx.Document()
for s in doc.sections:
    s.top_margin = Inches(0.8); s.bottom_margin = Inches(0.8)
    s.left_margin = Inches(0.8); s.right_margin = Inches(0.8)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"; normal.font.size = Pt(11)
normal.paragraph_format.line_spacing = 1.15; normal.paragraph_format.space_after = Pt(5)

def add_h1(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12); p.paragraph_format.space_after = Pt(4); p.paragraph_format.keep_with_next = True
    r = p.add_run(txt); r.bold = True; r.font.size = Pt(13); r.font.name = "Times New Roman"
    return p

def add_h2(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9); p.paragraph_format.space_after = Pt(3); p.paragraph_format.keep_with_next = True
    r = p.add_run(txt); r.bold = True; r.font.size = Pt(11.5); r.font.name = "Times New Roman"
    return p

def add_p(txt, bold=False, italic=False, align=None, size=11):
    p = doc.add_paragraph()
    if align is not None: p.alignment = align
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

def set_cell_margins(cell, top=48, bottom=48, left=65, right=65):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val)); node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_table(caption, headers, rows, font_pt=8.3, col_widths_in=None, keep_together=True):
    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(8); p_cap.paragraph_format.space_after = Pt(3); p_cap.paragraph_format.keep_with_next = True
    ci = caption.find(":")
    rb = p_cap.add_run(caption[:ci + 1]); rb.bold = True; rb.font.name = "Times New Roman"; rb.font.size = Pt(9.5)
    ri = p_cap.add_run(caption[ci + 1:]); ri.italic = True; ri.font.name = "Times New Roman"; ri.font.size = Pt(9.5)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"; tbl.alignment = WD_TABLE_ALIGNMENT.CENTER; tbl.autofit = False

    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader")); hdr_trPr.append(OxmlElement("w:cantSplit"))
    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        if col_widths_in: c.width = Inches(col_widths_in[j])
        set_cell_margins(c)
        p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0); p.paragraph_format.keep_with_next = True
        r = p.add_run(str(h)); r.bold = True; r.font.name = "Times New Roman"; r.font.size = Pt(font_pt); r.font.color.rgb = RGBColor(255, 255, 255)
        c._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="1F5F8B"/>'))

    for i, row in enumerate(rows):
        trPr = tbl.rows[i + 1]._tr.get_or_add_trPr(); trPr.append(OxmlElement("w:cantSplit"))
        is_divider = (len(row) > 0 and str(row[0]).startswith("---"))
        bg = "E6ECF2" if is_divider else ("F4F7FA" if i % 2 == 1 else "FFFFFF")
        is_last = (i == len(rows) - 1)
        for j, val in enumerate(row):
            c = tbl.rows[i + 1].cells[j]
            if col_widths_in: c.width = Inches(col_widths_in[j])
            set_cell_margins(c)
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
            if keep_together and not is_last: p.paragraph_format.keep_with_next = True
            r = p.add_run(str(val)); r.font.name = "Times New Roman"; r.font.size = Pt(font_pt)
            if is_divider: r.bold = True; r.italic = True
            c._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg}"/>'))
    doc.add_paragraph().paragraph_format.space_after = Pt(3)

def add_fig(png_name, caption, width_in=6.4):
    p_img = doc.add_paragraph(); p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER; p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(FIG_DIR / png_name), width=Inches(width_in))
    p_cap = doc.add_paragraph(); p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER; p_cap.paragraph_format.space_after = Pt(6)
    ci = caption.find(":")
    rb = p_cap.add_run(caption[:ci + 1]); rb.bold = True; rb.italic = True; rb.font.name = "Times New Roman"; rb.font.size = Pt(9.5)
    ri = p_cap.add_run(caption[ci + 1:]); ri.italic = True; ri.font.name = "Times New Roman"; ri.font.size = Pt(9.5)

# Title & Author Block
p_title = doc.add_paragraph(); p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
rt = p_title.add_run("Acquisition-Bias Auditing, Capture-Date-Blocked Evaluation, and Hard-Class Limits in Six-Class Soybean Leaf Disease Recognition")
rt.bold = True; rt.font.size = Pt(15); rt.font.name = "Times New Roman"
add_p("Anonymous Author(s) — Double-Blind Peer Review Manuscript (Submitted to Computers and Electronics in Agriculture)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=10)

# Abstract (Strictly <= 245 words!)
ABSTRACT_TEXT = (
    "Reported accuracies in field soybean leaf disease classification depend heavily on which diagnostic classes are retained and whether evaluation splits prevent capture-date leakage. "
    "In this data-centric audit and empirical benchmark of MH-SoyaHealthVision (2,782 raw leaf photographs; 2,842 raw UAV frames), we identify three confounders affecting prior work. "
    "First, SHA-256 hashing finds 13 exact duplicate leaf pairs and 7 UAV pairs; all 13/13 leaf and 4/7 UAV duplicates span conflicting class labels across identical pixels. "
    "Second, a 100.0% EXIF census of all 2,769 curated leaf images shows that 204/204 healthy leaves were captured in 2023 on a Samsung SM-A135F (3.07 MB median), whereas 2,565/2,565 diseased leaves were captured in 2024 on a Samsung Galaxy F34 5G (1.91–1.98 MB median). "
    "Consequently, a metadata-only classifier reaches 88.17% Healthy F1 (collapsing to 3.77% after 1:1 re-encoding), and CNNs trained solely on peripheral-border pixels still score 97.62%–98.80% Healthy F1. "
    "Under our primary honest metric—5-Diseased-Only Macro-F1 across 5-fold × 3-seed cross-validation—enforcing 0.00% capture-date overlap yields 66.54%–67.75% across ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 (6-class scores: 72.07%–73.01%). "
    "Zero-shot external testing (N = 1,027 non-Samsung leaves) reduces Healthy Recall to 19.79%–32.29% on Motorola/Canon imagery. "
    "Calibrated 448 × 448 Residual-HNSR produces a non-significant +0.80 pp 5-fold Macro-F1 gain over 320 px ConvNeXt-Tiny (p = 0.124; Frog-eye +5.03 pp, Septoria −1.16 pp) while outperforming a flat 448 px control (74.51% Macro-F1). "
    "Finally, x86 CPU ONNX profiling shows MobileViT-v2 dynamic INT8 collapses to 20.76% agreement versus 99.82% in FP32."
)
add_h1("Abstract")
add_p(ABSTRACT_TEXT)
add_p("Keywords: Soybean; leaf disease classification; acquisition bias; date-blocked cross-validation; shortcut learning; calibration; external validation; edge deployment.", italic=True, size=10)

# Section 1: Introduction (3 RQs + 4 contributions)
add_h1("1. Introduction")
add_p(
    "As noted by Shinde and Attar [1], soybean occupies roughly 3.8 million hectares in Maharashtra and forms a major pillar of India's oilseed output, where foliar fungal, viral, and insect stresses reduce yield every season. "
    "Manual scouting is slow and subjective, motivating deep learning pipelines for leaf imagery [2] alongside dataset-diversity analyses [3]. Field photographs introduce soil clutter, glare, and capture-protocol artifacts rarely captured in PlantVillage [9], where dataset variety [3], cross-field transfer constraints [4], and background bias [31] limit generalization. "
    "Weak evaluation protocols—especially image-level random splits across burst or single-session acquisitions—fail to prevent data leakage [6], neglect hierarchical grouping [7], and inflate apparent transfer accuracy [5]."
)
add_p(
    "Prior studies on MH-SoyaHealthVision [1] left several gaps. Published foliar benchmarks dropped the two visually overlapping necrotic-spot diseases, Septoria brown spot and Frog-eye leaf spot, reporting >87% accuracy on four easier classes [8]. "
    "Earlier leaf benchmarks [8] and UAV evaluations—spanning SPGT-ConvTransformer [23] and ResNet-50 [24]—also omitted cross-class exact duplicate filtering, camera EXIF audits, capture-date separation, probability calibration, and zero-shot external validation across independent cameras. "
    "Accordingly, we frame this study as a data-centric audit and empirical benchmark centered on three focused research questions:"
)
add_p("• RQ1 (Class-Space & Metric Integrity): How much of the four-to-six-class performance drop reflects arithmetic dilution versus inter-class spill-over, and what is true disease recognition performance when the hardware-confounded Healthy class is excluded (5-Diseased-Only Macro-F1)?")
add_p("• RQ2 (Acquisition Bias, Date Blocking & External Generalization): Do camera hardware and capture-date shortcuts inflate Healthy F1, and how do 5-fold × 3-seed metrics change under 0.00% capture-date-blocked splits, shortcut-removal probes, and zero-shot external datasets?")
add_p("• RQ3 (Backbone Sensitivity, Resolution-Controlled Refinement & Deployment Limits): Across nine CNN, Transformer, and hybrid backbones, does architecture or learning-rate tuning drive six-class generalization, does 448 × 448 Hierarchical Necrotic-Spot Refinement (HNSR and Calibrated Residual-HNSR) outperform a flat 448 × 448 control, and what quantization and latency constraints govern edge deployment?")
add_p(
    "Our four empirical contributions are: (1) a dataset audit across all 5,624 raw images uncovering 13/13 cross-class exact leaf SHA-256 conflicts (with a both-copies-dropped sensitivity check) and a 100.0% Samsung SM-A135F vs. Galaxy F34 5G EXIF separation; "
    "(2) shortcut availability and external generalization evaluations combining metadata GBDTs, 9 perturbations, 1:1 re-encoding, central vs. peripheral-border probes, and N = 1,027 zero-shot external leaves; "
    "(3) a 90-run (5-fold × 3-seed × 3 backbones × 2 split protocols) statistical benchmark with Holm multiplicity corrections, a 9-architecture leaderboard diagnosing ConvNeXt-V2 learning-rate sensitivity, and a resolution-matched 448 × 448 HNSR comparison; and "
    "(4) reliability diagnostics spanning temperature scaling, Grad-CAM deletion CIs, N = 2,769 Confident Learning label-dispute flags, and x86 CPU ONNX FP32/INT8 plus RTX 4050 profiling."
)

# Section 2: Related Work (Citing [16], [17], [22], [51]-[58] cleanly!)
add_h1("2. Related Work")
add_p(
    "Work on automated leaf diagnosis moved away from manual colour and texture features once the PlantVillage repository [9] enabled large-scale CNN training [2] and lesion-level spot analysis [10]. Field benchmarks such as PlantDoc later showed how sharply those laboratory scores fall under natural lighting and cluttered soil backgrounds [11]. "
    "For legumes and soybean specifically, researchers introduced dedicated collections and tailored models: SoyNet [51], lightweight MobileNet classifiers for beans [52], and the field-captured ASDID soybean dataset [53]. "
    "More recent agricultural papers have explored EfficientNet architectures [16], attention-embedded residual CNNs [17], modified ConvNeXt blocks [54], hierarchical residual transformers [56], compact MobileNetV2 variants for edge devices [58], long-tailed learning methods [55], and UAV crop-scouting pipelines [57]."
)
add_p(
    "Across general computer vision, candidate backbones fall into three broad groups, with empirical representation studies highlighting how convolutional inductive biases differ from global self-attention on fine local textures [22]. Pure convolutional networks range from ResNet-50 [40] and EfficientNet [14] to ConvNeXt [19] and ConvNeXt V2, which adds Global Response Normalization [20]. Transformer architectures include ViT [41], DeiT [42], hierarchical shifted-window Swin models [18], and multi-axis MaxViT [43]. Compact hybrids designed for mobile hardware combine depthwise convolutions with lightweight attention, moving from MobileNetV2 [12] and MobileNetV3 [13] to MobileViT [15] and linear-attention MobileViT-v2 [21]."
)
add_p(
    "Three recent studies evaluated MH-SoyaHealthVision [1] directly. Mohanty et al. [8] (PMC13439456) reached 87.08% leaf accuracy using an image-level 70:15:15 stratified split, but dropped Septoria brown spot and Frog-eye leaf spot and did not report duplicate removal or capture-date blocking. For the four UAV classes, Shinde and Attar [23] reached 99.30% with SPGT-ConvTransformer, and Nath et al. [24] reported 99.15% with ResNet-50 on augmented data. Outside plant pathology, empirical machine-learning studies stress benchmark variance accounting [29], non-parametric classifier rank comparisons [37], variance-corrected generalization inference [38], and replicable significance testing [39], alongside shortcut learning diagnostics [30], background bias audits [31], probability calibration [32], saliency faithfulness [33], and label-noise auditing with Confident Learning [34]. Table 1 contrasts these prior reports against our evaluation protocol."
)
add_table(
    "Table 1: Comparison of prior MH-SoyaHealthVision studies with this empirical benchmark.",
    ["Study", "Modality", "Classes", "Backbones / Method", "Split & Leakage Control", "Duplicate & Bias Audit"],
    [
        ["Shinde & Attar [1] (2025)", "Leaf + UAV", "6 / 4", "Dataset descriptor (DiB)", "None (raw release)", "Unfiltered (2,782 leaf / 2,842 UAV)"],
        ["Mohanty et al. [8] (2026)", "Leaf + UAV", "4 / 4", "MaxViT + ConvNeXt (87.08% leaf)", "Image-level 70:15:15", "Not reported; drops Septoria & Frog-eye"],
        ["Shinde & Attar [23] (2026)", "UAV", "4", "SPGT-ConvTransformer (99.30%)", "Image-level 70:15:15", "Not reported"],
        ["Nath et al. [24] (2026)", "UAV", "4", "ResNet-50 (99.15% aug.)", "Not stated", "Not reported"],
        ["This Work", "Leaf + UAV", "6, 5, 4 / 4", "9 Backbones + 448 px Res-HNSR", "5-Fold × 3-Seed Group & 0% Date-Blocked", "SHA-256 (13/13 conflicts), dHash, 100% EXIF, BG-probe, 3 External DS"],
    ],
    font_pt=8.1,
    col_widths_in=[1.1, 0.72, 0.65, 1.4, 1.38, 1.65]
)

# Section 3: Data, EXIF Hardware Forensics & Split Protocols
add_h1("3. Data, EXIF Hardware Forensics & Split Protocols")
add_p(
    "Study Area & Field Acquisition (Figure 1): MH-SoyaHealthVision imagery was collected across soybean fields in six villages spanning Sangli District (Chikhali: 17.33345°N, 74.38506666°E; Kadepur: 17.293703°N, 74.364642°E; Hingangaon: 17.26637°N, 74.3453593°E; Upavale: 16.9732274°N, 74.0937688°E) and Satara District (Banawadi: 17.3179823°N, 74.1943023°E; Goware: 17.286995°N, 74.208238°E), Maharashtra, India [1]. "
    "Field acquisitions spanned two Kharif growing seasons (July–November 2023 and July–November 2024) using smartphone cameras for close-range foliar photographs alongside a DJI Mini 4 Pro UAV for nadir canopy imagery [1]."
)
add_fig("fig_study_area_maharashtra.png", "Figure 1: Study-area context and field acquisition: (a) regional locator in Maharashtra, India; (b) exact village collection sites across Sangli and Satara districts from Shinde and Attar [1]; (c) representative healthy soybean canopy UAV frame acquired with a DJI Mini 4 Pro.", width_in=6.6)
add_p(
    "We obtained MH-SoyaHealthVision [1] from its Mendeley Data Version 1 repository (DOI: 10.17632/hkbgh5s3b7.1) [59]. Counting every raw archive file gives 2,782 ground leaf photographs and 2,842 UAV frames (5,624 images in total; Figure 2 and Figure 3). The Frog-eye leaf spot folder holds 169 images rather than the 222 printed in the descriptor table [1], which accounts for the 53-image leaf deficit. On the UAV side, the HuggingFace AgML mirror likewise lists 2,842 frames; this confirms the shortfall sits in the published Mendeley V1 archives and not in our download."
)
add_p(
    f"Cross-Class Duplicate & Both-Copies-Dropped Sensitivity Check: Cryptographic SHA-256 hashing across all 5,624 raw images detects 13 exact duplicate pairs in leaf (0 same-class; all 13/13 spanning conflicting class labels: 5 mosaic virus vs. pest attack, 7 mosaic virus vs. rust, and 1 frog-eye leaf spot vs. mosaic virus) and 7 exact duplicate pairs in UAV (3 same-class; 4/7 spanning conflicting mosaic virus vs. pest attack labels). "
    f"Following standard deduplication, one alphabetically first copy per exact hash was retained (keep='first' rule), yielding 2,769 curated leaf images and 2,835 curated UAV frames. Because retaining one label from an identical conflicting pair introduces label noise, we conducted a sensitivity check dropping BOTH copies of all 13 conflicting leaf pairs (N = 2,756): zero retained conflicting files fell into Fold-0 test (n = 554 unchanged), and across all five folds (Seed 42), 5-Diseased-Only Macro-F1 shifted by only +0.17 to +0.26 pp (ConvNeXt-Tiny: {both_m['convnext_tiny']['oof_5dis_orig']:.2f}% → {both_m['convnext_tiny']['oof_5dis_clean']:.2f}%; Swin-Tiny: {both_m['swin_t']['oof_5dis_orig']:.2f}% → {both_m['swin_t']['oof_5dis_clean']:.2f}%; MobileViT-v2: {both_m['mobilevitv2_100']['oof_5dis_orig']:.2f}% → {both_m['mobilevitv2_100']['oof_5dis_clean']:.2f}%). While retaining one copy did not inflate any headline result, future releases should exclude both copies of conflicting hashes. "
    "We also computed 64-bit difference hashes (dHash). In the leaf subset, both Hamming ≤ 4 and ≤ 8 recover the same 13 exact-matching clusters—every one tied to the SHA-256 conflicts above. In the UAV subset, Hamming ≤ 4 groups 77 clusters (73 same-class, 4 conflicting), while Hamming ≤ 8 expands to 107 clusters (102 same-class, 5 conflicting, adding one pest attack vs. rust conflict)."
)
add_fig("fig01_class_examples.png", "Figure 2: Sample 320 × 320 centre crops from each of the six MH-SoyaHealthVision foliar classes.")
add_fig("fig02_dataset_exif_splits.png", "Figure 3: Curated dataset audit: (a) leaf counts against the Data in Brief table, (b) 100.0% camera-model split across all 2,769 leaf images, and (c) train–test date or cluster overlap per split protocol.")

add_p(
    "100.0% EXIF Hardware & Firmware Census (Table 2): Parsing EXIF headers across all 2,769 curated leaf images reveals a strict acquisition split: 204/204 healthy images (100.0%) were captured in 2023 on a Samsung SM-A135F (170 at 4080 × 3060 4:3, 34 at rotated/other resolutions; median 3.07 MB; firmware A135FXXS3BWA2 for 194 images and Windows Photo Editor for 10), whereas 2,565/2,565 diseased images (100.0%) were captured in 2024 on a Samsung Galaxy F34 5G (2,476 at 3056 × 3056 1:1, 45 at 4080 × 3060, 11 at 6112 × 6112, 33 other; median 1.91–1.98 MB; firmware E346BXXS5CXH1 or E346BXXU4CXE1). Using file size alone separates Healthy from Diseased leaves with an ROC-AUC of 0.9434. None of the UAV frames carry EXIF headers."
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
    font_pt=7.5, col_widths_in=[0.85, 0.38, 0.72, 0.72, 0.72, 0.45, 0.52, 0.44, 2.1]
)

add_p(
    "Metadata Shortcut & Capture-Date Leakage (Table 3): Parsed leaf filenames span 43 capture dates with a weighted per-date class purity of 53.56%. Under both the group-stratified split and plain random splitting, nearly all Fold-0 test images share a capture date with training folds 2–4 (95.67%, or 530/554, and 94.95%, respectively). "
    "A HistGradientBoosting classifier trained solely on image width, height, aspect ratio, file bytes, and bytes-per-pixel achieves 88.17% Healthy F1 (31.05% Acc, 30.45% Macro-F1 vs. 30.51% majority chance), climbing to 96.47% Healthy F1 (46.39% Acc, 42.04% Macro-F1) when adding capture timestamp, while collapsing to 19.93% Macro-F1 (27.88% Acc vs. 32.94% majority chance) on the five diseased classes. "
    "When all images are uniformly center-cropped 1:1 and JPEG re-encoded at 320 × 320 (quality = 85, EXIF stripped), the metadata classifier collapses to 3.77% Healthy F1 (26.71% Acc, 18.56% Macro-F1). Using StratifiedGroupKFold grouped by capture date (date-blocked), we enforce 0.00% capture-date overlap across all five folds; because MH-SoyaHealthVision omits field-plot GPS coordinates, cross-date correlation from repeated visits to the same field cannot be ruled out."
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
    font_pt=8.5, col_widths_in=[2.7, 0.65, 0.75, 0.9, 0.9, 1.0]
)

# Section 4: Methodology (citing [25], [26], [28], [44], [45], [48], [49] cleanly!)
add_h1("4. Methodology")
add_p(
    "Standardized Training & 5-Fold × 3-Seed Rotation Protocol: All backbones are initialized with ImageNet-1k weights [25] via PyTorch 2.14.1+cu130 and the timm 1.0.30 library [48], trained on an NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM) using AMP FP16, deterministic cuDNN, batch size 16, AdamW (weight decay 0.05), gradient clipping 1.0, label smoothing ϵ = 0.1, and WeightedRandomSampler. "
    "Training runs 15 epochs: 2 frozen-head warm-up epochs (head lr = 3 × 10⁻³) followed by 13 unfrozen cosine-annealed epochs (backbone lr = 3 × 10⁻⁴, head lr = 3 × 10⁻³). "
    "For every fold f ∈ {0, 1, 2, 3, 4}, test = f, validation = (f + 1) mod 5 (used strictly for best-checkpoint selection and temperature scaling), and train = remaining 3 folds. We evaluate both the group-stratified split (45 runs) and the 0.00%-overlap date-blocked split (45 runs) across seeds 42, 43, and 44."
)
add_p(
    "Expanded Baselines & Resolution Control: Alongside our three core architectures (ConvNeXt-Tiny, Swin-Tiny, MobileViT-v2), we benchmark six additional ImageNet-1k timm backbones on Fold 0: ResNet-50 (320 × 320), EfficientNet-B0 (320 × 320), ViT-Small (224 × 224), DeiT-Small (224 × 224), MaxViT-Tiny (224 × 224), and ConvNeXt-V2-Tiny (320 × 320 at shared lr = 3 × 10⁻⁴, plus a post-hoc diagnostic check at lr = 1 × 10⁻⁴). To unconfound input resolution from specialist hierarchy, we also train a flat six-class ConvNeXt-Tiny control at 448 × 448 on Fold 0."
)
add_p(
    "HNSR & Calibrated Residual-HNSR (448 × 448): To target the necrotic-spot triad S = {frog_eye_leaf_spot, rust, septoria_brown_spot}, we train three-class 448 × 448 specialists directly from raw images (short-side resize to 512 px followed by 448 × 448 crop, micro-batch 8 with 2 gradient accumulation steps) across all five folds using Class-Balanced Focal Loss (combining focal weighting [35] with effective-number sample reweighting [36], β = 0.999 and γ = 2.0) on a standard shuffled loader:"
)
add_eq("L_CBF(z, y) = −((1 − β) / (1 − β^(n_y))) · (1 − p_t)^γ · log(p_t)", "1")
add_p("In Hard-HNSR, specialist probabilities p_B replace generalist conditionals inside S, whereas non-necrotic classes retain generalist probabilities p_A:")
add_eq("p_Hard(c | x) = p_A(c | x)  for c ∉ S;   p_Hard(c | x) = (∑_{s ∈ S} p_A(s | x)) · p_B(c | x)  for c ∈ S", "2")
add_p("In Calibrated Residual-HNSR, validation logits strictly select specialist temperature T_B ∈ {0.5, 0.75, 1.0, 1.25, 1.5, 2.0} and residual fusion weight α ∈ {0.0, 0.1, …, 1.0} by combining normalized log-probabilities inside S:")
add_eq("log p_S^(res)(x) = α · log(p_A(S | x) / ∑_{s ∈ S} p_A(s | x)) + (1 − α) · log softmax(z_B(x) / T_B)", "3")
add_eq("p_Res(c | x) = (∑_{s ∈ S} p_A(s | x)) · softmax(log p_S^(res)(x))_c  for c ∈ S;   p_A(c | x)  for c ∉ S", "4")
add_p(
    "We also ablate 320 × 320 Class-Balanced Focal Loss and acquisition-invariant augmentation (adding RandomGrayscale p = 0.20 and GaussianBlur p = 0.30). "
    "Evaluation Metrics, Shortcut Availability Probes & Statistical Tests: Across experiments we report Accuracy, Macro-F1, 5-Diseased-Only Macro-F1, Matthews Correlation Coefficient (MCC) [44], Cohen's kappa [45], 2,000-resample percentile bootstrap 95% confidence intervals [26], corruption and perturbation stress tests [49], 1:1 re-encoding, central-region vs. peripheral-border probes reflecting shortcut learning [30] and PlantVillage background-bias masking [31], zero-shot external validation across PlantDoc [11], Motorola/Canon rust–healthy imagery [60], and Brazilian caterpillar/pest imagery [61], temperature-scaled ECE/Brier/NLL calibration [32], 10-step Grad-CAM deletion AUC with 95% bootstrap CIs [33], N = 2,769 Confident Learning label-dispute flags [34], PyTorch FlopCounterMode vs. thop GMACs and x86 CPU ONNX FP32/INT8 benchmarks, and formal inference via Friedman rank tests [50], Demšar's comparison framework [37], Nemenyi post-hoc critical differences [47], Nadeau–Bengio variance-corrected t-tests (1/J + 1/3) [38] under Bouckaert–Frank replicability guidelines [39], Dietterich's classifier test framework [28], exact two-sided McNemar tests [27], and Holm step-down multiplicity adjustment [46]."
)

# Section 5: Results
add_h1("5. Results")

add_h2("5.1 Single-Split Reference & Controlled 6-to-4 Decomposition (RQ1)")
add_p(
    "On the canonical Fold-0 Seed-42 benchmark (n = 554), ConvNeXt-Tiny attains 77.62% accuracy and 75.85% 6-class Macro-F1 (95% CI: 71.74%–79.61%), followed by MobileViT-v2 (75.81% Acc, 74.15% Macro-F1) and Swin-Tiny (71.84% Acc, 71.13% Macro-F1). "
    "On the 4-class leaf task (n = 467), ConvNeXt-Tiny scores 86.94% Acc / 88.86% Macro-F1, and a 3-model probability ensemble reaches 87.37% Acc / 89.20% Macro-F1 (for contextual reference only, Mohanty et al. [8] reported 87.08% under a different 70:15:15 image-level split). On 4-class UAV (n = 567), MobileViT-v2 reaches 99.47% Acc (3 errors/567), Swin-Tiny 99.29%, and ConvNeXt-Tiny 98.77%. "
    "Controlled 6-to-4 decomposition on the 467 easy-class test images (Table 4) indicates that dropping Septoria and Frog-eye inflates Macro-F1 through both arithmetic dilution and prediction spill-over: ConvNeXt-Tiny rises from 80.51% Acc / 86.22% F1 (hard 6-class outputs) to 85.87% Acc / 87.84% F1 when masking hard-class logits at inference, closely approaching the dedicated 4-class model (86.94% / 88.86%). Excluding Healthy altogether (5-Diseased-Only, n = 513) reduces Fold-0 Macro-F1 to 71.02% (ConvNeXt-Tiny), 68.98% (MobileViT-v2), and 65.60% (Swin-Tiny). Figure 4 shows per-epoch validation trajectories read from saved CSV logs."
)
add_table(
    "Table 4: Controlled 6-to-4 class-space decomposition and 5-diseased-only evaluation on Fold 0 (Seed 42).",
    ["Model (Fold 0, Seed 42)", "6-Cls Hard (467) Acc / F1", "6-Cls Masked (467) Acc / F1", "Dedicated 4-Cls (467) Acc / F1", "5-Diseased Only (513) Acc / F1"],
    [
        ["ConvNeXt-Tiny", "80.51% / 86.22%", "85.87% / 87.84%", "86.94% / 88.86%", "75.83% / 71.02%"],
        ["MobileViT-v2", "78.80% / 85.05%", "84.37% / 86.70%", "84.15% / 86.49%", "73.88% / 68.98%"],
        ["Swin-Tiny", "72.59% / 81.47%", "83.51% / 85.84%", "84.37% / 86.63%", "69.59% / 65.60%"],
    ],
    font_pt=8.4, col_widths_in=[1.4, 1.38, 1.38, 1.37, 1.37]
)
add_fig("fig05_training_curves_verified.png", "Figure 4: Verified per-epoch validation Macro-F1 trajectories read directly from saved CSV logs for (a) 6-class and (b) 4-class leaf runs.")

add_h2("5.2 Full 5-Fold × 3-Seed Group vs. Date-Blocked CV & Holm Multiplicity Tests (RQ2)")
add_p(
    "Table 5 summarizes all 90 cross-validation runs (45 group-split runs + 45 date-blocked runs enforcing 0.00% capture-date overlap on every fold; Figure 5 and Figure 6). "
    "Leading with our primary honest disease metric—5-Diseased-Only Macro-F1—group-split performance is 70.07 ± 1.12% for ConvNeXt-Tiny, 69.58 ± 1.84% for Swin-Tiny, and 68.07 ± 1.29% for MobileViT-v2 (6-class Macro-F1: 74.99%, 74.62%, 73.33%; Group Friedman χ² = 5.20, p = 0.0743, Nemenyi CD = 1.482; Nadeau–Bengio Holm p = 0.138 for ConvNeXt vs. MobileViT, p = 0.793 vs. Swin). "
    "Under strict 0.00%-overlap date-blocked evaluation, 5-Diseased-Only Macro-F1 drops consistently across all three models: ConvNeXt-Tiny declines −2.41 pp to 67.66 ± 3.27% (6-class: −2.07 pp to 72.92 ± 2.68%), Swin-Tiny declines −1.82 pp to 67.75 ± 2.97% (6-class: 73.01 ± 2.45%), and MobileViT-v2 declines −1.53 pp to 66.54 ± 2.59% (6-class: 72.07 ± 2.07%). Under date blocking, no statistically significant difference was detected across backbones (Friedman χ² = 1.60, p = 0.4493; Nadeau–Bengio Holm p ≥ 0.9225); however, with k = 3 models and 5 folds, rank and corrected t-tests have limited statistical power, and fold-to-fold SD (±2.07–2.68 pp) exceeds the mean drop. "
    f"Applying Holm step-down correction across all 9 Group-vs-Date-Blocked Pooled OOF (N = 2,769) McNemar tests shows that only 1 of 9 pairs survives 9-test multiplicity (ConvNeXt Seed 42: p_raw = 0.00075, p_holm = {rq2_holm_map[('convnext_tiny','s42')]:.4f}), whereas MobileViT Seed 43 (p_raw = 0.0138, p_holm = {rq2_holm_map[('mobilevitv2_100','s43')]:.4f}) and Swin Seed 44 (p_raw = 0.0207, p_holm = {rq2_holm_map[('swin_t','s44')]:.4f}) do not. Meanwhile, plain random splitting on Fold 0 inflates leaf6 ConvNeXt-Tiny to 79.78% Acc / 78.67% Macro-F1, and random UAV splitting retains 5.64% burst-cluster overlap (99.12% Acc)."
)
add_table(
    "Table 5: Full 5-Fold × 3-Seed Group vs. Date-Blocked cross-validation summary (90 runs, N = 2,769), leading with 5-Diseased-Only Macro-F1.",
    ["Backbone", "Protocol (5F × 3S)", "5-Dis F1 (%)", "6-Cls F1 (%)", "5-Fold Acc (%)", "H-F1 (%)", "OOF S42 6-Cls F1 [95% CI]"],
    [
        ["ConvNeXt-Tiny", "Group (95.7% date overlap)", f"{grp_st['convnext_tiny']['f1_5dis_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['f1_5dis_5fold_sd']:.2f}", f"{grp_st['convnext_tiny']['f1_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['f1_5fold_sd']:.2f}", f"{grp_st['convnext_tiny']['acc_5fold_mean']:.2f} ± {grp_st['convnext_tiny']['acc_5fold_sd']:.2f}", "99.60", "75.47 [73.80, 77.19]"],
        ["ConvNeXt-Tiny", "Date-Blocked (0.0% overlap)", f"{sess_st['convnext_tiny']['f1_5dis_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['f1_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['f1_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['acc_5fold_mean']:.2f} ± {sess_st['convnext_tiny']['acc_5fold_sd']:.2f}", f"{sess_st['convnext_tiny']['healthy_f1_5fold_mean']:.2f}", "72.55 [70.74, 74.32]"],
        ["Swin-Tiny", "Group (95.7% date overlap)", f"{grp_st['swin_t']['f1_5dis_5fold_mean']:.2f} ± {grp_st['swin_t']['f1_5dis_5fold_sd']:.2f}", f"{grp_st['swin_t']['f1_5fold_mean']:.2f} ± {grp_st['swin_t']['f1_5fold_sd']:.2f}", f"{grp_st['swin_t']['acc_5fold_mean']:.2f} ± {grp_st['swin_t']['acc_5fold_sd']:.2f}", "99.84", "74.60 [72.93, 76.29]"],
        ["Swin-Tiny", "Date-Blocked (0.0% overlap)", f"{sess_st['swin_t']['f1_5dis_5fold_mean']:.2f} ± {sess_st['swin_t']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['swin_t']['f1_5fold_mean']:.2f} ± {sess_st['swin_t']['f1_5fold_sd']:.2f}", f"{sess_st['swin_t']['acc_5fold_mean']:.2f} ± {sess_st['swin_t']['acc_5fold_sd']:.2f}", f"{sess_st['swin_t']['healthy_f1_5fold_mean']:.2f}", "73.12 [71.45, 74.74]"],
        ["MobileViT-v2", "Group (95.7% date overlap)", f"{grp_st['mobilevitv2_100']['f1_5dis_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['f1_5dis_5fold_sd']:.2f}", f"{grp_st['mobilevitv2_100']['f1_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['f1_5fold_sd']:.2f}", f"{grp_st['mobilevitv2_100']['acc_5fold_mean']:.2f} ± {grp_st['mobilevitv2_100']['acc_5fold_sd']:.2f}", "99.67", "74.11 [72.36, 75.72]"],
        ["MobileViT-v2", "Date-Blocked (0.0% overlap)", f"{sess_st['mobilevitv2_100']['f1_5dis_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['f1_5dis_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['f1_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['f1_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['acc_5fold_mean']:.2f} ± {sess_st['mobilevitv2_100']['acc_5fold_sd']:.2f}", f"{sess_st['mobilevitv2_100']['healthy_f1_5fold_mean']:.2f}", "73.04 [71.34, 74.75]"],
    ],
    font_pt=7.7, col_widths_in=[0.95, 1.30, 0.95, 0.95, 0.95, 0.52, 1.28]
)
add_fig("fig03_cv_group_vs_session.png", "Figure 5: Full 5-Fold × 3-Seed Group vs. Date-Blocked Macro-F1 across (a) primary five diseased classes and (b) all six leaf classes.")
add_fig("fig04_confusion_and_perclass.png", "Figure 6: (a) Pooled OOF (N = 2,769) per-class F1 scores; (b) ConvNeXt-Tiny normalized confusion matrix illustrating necrotic-spot overlap.")

add_h2("5.3 Expanded Nine-Architecture Leaderboard & ConvNeXt-V2 LR Sensitivity (RQ3)")
add_p(
    "Table 6 expands Fold-0 evaluation across nine pre-specified architectures (Figure 7). Under the standardized lr = 3 × 10⁻⁴ schedule, ViT-Small (224 × 224: 75.67% F1, 71.05% 5-Diseased F1), ResNet-50 (320 × 320: 74.62% F1), and MaxViT-Tiny (224 × 224: 73.97% F1) show no statistically significant difference from ConvNeXt-Tiny (75.85%, Holm-adjusted McNemar p_holm ≥ 0.335). "
    f"Across all 8 pre-specified comparisons against ConvNeXt-Tiny, only Swin-Tiny (p_raw = 0.0010, p_holm = {t6_holm_map['swin_t']:.4f}) and ConvNeXt-V2-Tiny at lr = 3 × 10⁻⁴ (61.14% F1, p_raw = 3.17 × 10⁻¹⁵, p_holm = 2.53 × 10⁻¹⁴) remain significant after Holm adjustment, whereas EfficientNet-B0 (p_raw = 0.0199, p_holm = {t6_holm_map['efficientnet_b0']:.4f}) does not. "
    "We audited the replacement classifier layer and confirmed that all 4,614 head weights and 52,992 GRN weights unfroze normally. In a post-hoc diagnostic sensitivity check (Table 6 bottom row), reducing the backbone learning rate to 1 × 10⁻⁴ (head 1 × 10⁻³) brought ConvNeXt-V2 back to 77.08% accuracy, 74.56% Macro-F1 (+13.42 pp), and 69.47% 5-Diseased F1 (Fold-1 validation F1 likewise recovered from 62.69% to 75.60%, McNemar p_raw = 0.8199 vs. ConvNeXt-Tiny). Because the lr adjustment was triggered post-hoc after observing Fold-0 collapse, we report it separately as a diagnostic sensitivity finding rather than a leak-free benchmark entry."
)
lb_rows = [
    ["ConvNeXt-T", "320", "27.82", "77.62", "75.85", "71.02", "100.00", "56.36", "59.74", "0.7148", "0.9459", "0.0614", "6.72", "Ref"],
    ["ViT-Small", "224", "21.67", "76.71", "75.67", "71.05", "98.80", "58.12", "62.79", "0.7070", "0.9382", "0.0664", "5.67", "0.697 (1.00)"],
    ["ResNet-50", "320", "23.52", "74.01", "74.62", "69.54", "100.00", "62.32", "62.65", "0.6778", "0.9415", "0.0486", "8.59", "0.067 (0.34)"],
    ["MobileViT-v2", "320", "4.39", "75.81", "74.15", "68.98", "100.00", "51.38", "60.00", "0.6937", "0.9384", "0.0482", "12.21", "0.295 (0.89)"],
    ["MaxViT-Tiny", "224", "30.41", "76.53", "73.97", "68.77", "100.00", "54.74", "55.00", "0.7001", "0.9298", "0.0483", "27.81", "0.581 (1.00)"],
    ["DeiT-Small", "224", "21.67", "74.19", "72.76", "67.56", "98.80", "53.57", "57.53", "0.6710", "0.9390", "0.0902", "6.48", "0.067 (0.34)"],
    ["Swin-Tiny", "320", "27.52", "71.84", "71.13", "65.60", "98.80", "52.17", "52.87", "0.6518", "0.9510", "0.0732", "18.51", "0.001 (0.007)"],
    ["EfficientNet-B0", "320", "4.02", "73.10", "71.09", "65.31", "100.00", "50.41", "52.46", "0.6576", "0.9318", "0.0279", "11.32", "0.020 (0.12)"],
    ["ConvNeXt-V2 (3e-4)", "320", "27.87", "59.75", "61.14", "53.37", "100.00", "39.77", "42.31", "0.5221", "0.9068", "0.0529", "8.57", "3.2e-15 (2.5e-14)"],
    ["--- Post-hoc Diag.", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---"],
    ["ConvNeXt-V2 (1e-4)", "320", "27.87", f"{cnv2_1e4['acc']:.2f}", f"{cnv2_1e4['macro_f1_6']:.2f}", f"{cnv2_1e4['macro_f1_5dis']:.2f}", f"{cnv2_1e4['healthy_f1']:.2f}", f"{cnv2_1e4['septoria_f1']:.2f}", f"{cnv2_1e4['frogeye_f1']:.2f}", f"{cnv2_1e4['mcc']:.4f}", f"{cnv2_1e4['ovr_auc']:.4f}", f"{cnv2_1e4['ece_cal']:.4f}", "8.57", f"{cnv2_1e4['mcnemar_p_vs_convnext']:.4f} (diag.)"],
]
add_table(
    "Table 6: Nine-architecture Fold-0 leaderboard (raw and Holm-adjusted McNemar p-values vs. ConvNeXt-Tiny) plus post-hoc ConvNeXt-V2 lr diagnostic.",
    ["Backbone", "Res.", "Params", "Acc", "F1-6", "F1-5D", "H-F1", "Sept", "Frog", "MCC", "AUC", "ECE", "FP16", "p_raw (p_holm)"],
    lb_rows,
    font_pt=7.0, col_widths_in=[1.05, 0.32, 0.42, 0.40, 0.40, 0.42, 0.44, 0.40, 0.40, 0.46, 0.46, 0.44, 0.40, 0.89]
)
add_fig("fig06_controlled_6to4_and_baselines.png", "Figure 7: (a) Controlled 6-to-4 class-space decomposition on 467 easy-class images; (b) 9-architecture Fold-0 leaderboard.")

add_h2("5.4 Shortcut Availability Probes, Peripheral-Border Training & Zero-Shot External Validation (RQ2)")
add_p(
    "Under 9 shortcut stress perturbations (Table 7, Figure 8a), Gaussian blur (r = 2.5) collapses baseline ConvNeXt-Tiny 5-Diseased Macro-F1 from 71.02% to 33.75% (Swin 25.38%), yet Healthy F1 remains 98.77% (ConvNeXt/MobileViT) and 89.19% (Swin). Converting test inputs to grayscale cuts baseline ConvNeXt 5-Diseased F1 down to 51.32%, yet Healthy F1 stays at 97.62%. Acquisition-invariant ConvNeXt-Tiny boosts Gaussian blur Macro-F1 by +22.14 pp (44.57% → 66.71%; 5-Diseased +26.78 pp to 60.53%) and Grayscale Macro-F1 by +10.31 pp (59.03% → 69.34%)."
)
add_p(
    "Direct Shortcut-Removal & Peripheral-Border Probes (Table 7, Figure 8b): After uniform 1:1 square re-encoding, the metadata GBDT drops to 3.77% Healthy F1. Fresh CNNs trained on those exact re-encoded images still reach 98.80%–100.00% Healthy F1 (72.85% ConvNeXt and 71.30% MobileViT-v2 Macro-F1), which rules out file-header leakage and locates the cue in pixel statistics. "
    "We also tested automated vegetation masking: because cluttered field canopies triggered the central-ellipse fallback (~52.6%–57.9% area coverage) on 83%–92% of images, we describe the two masked caches accurately as central-region (background-masked) and peripheral-border (central-region masked, leaving ~42%–47% outer border pixels). Even without any central-region pixels, peripheral-border ConvNeXt-Tiny and MobileViT-v2 still achieve 60.65% / 58.66% overall accuracy and 97.62% / 98.80% Healthy F1 (100% Healthy recall), consistent with strong peripheral color, soil, and camera-rendering cues."
)
add_p(
    "Zero-Shot External Validation (N = 1,027 Non-Samsung Leaves, Table 8, Figure 8c): We evaluated frozen Fold-0 models zero-shot on three independent CC BY 4.0 datasets whose EXIF headers confirm zero Samsung SM-A135F/Galaxy F34 overlap: PlantDoc Soyabean (n = 56 healthy), Mendeley 10.17632/6fhphxg297.2 (n = 188: 96 healthy, 92 rust on Motorola Moto Z4 and Canon EOS 7D Mark II), and Mendeley 10.17632/bycbh73438.1 (n = 783: 383 healthy, 400 Brazilian caterpillar/Diabrotica pest damage). "
    "These external benchmarks cover only Healthy, Rust, and Pest subsets and therefore cannot test Septoria or Frog-eye generalization. On Motorola/Canon 6fhphxg297.2, unconstrained Healthy Recall drops from 100.0% in-domain to 19.79% (ConvNeXt), 23.96% (MobileViT-v2), and 32.29% (Swin; 14.58% for acquisition-invariant ConvNeXt), and to 48.21%–76.79% on PlantDoc, predominantly misclassifying non-Samsung healthy leaves as mosaic virus or pest attack. Restricting outputs to the mapped two-class subset (MapF1) yields 88.26%–96.28% on 6fhphxg297.2, whereas on bycbh73438.1 models predict healthy broadly (92.4%–97.1%) and miss Brazilian pest classes (0.0%–4.0% pest recall, MapF1 32.67%–36.20%)."
)
add_table(
    "Table 7: Shortcut stress perturbations, 1:1 re-encoding, central-region (83%–92% ellipse fallback), and peripheral-border probes (Fold 0).",
    ["Probe / Perturbation (Fold 0)", "ConvNeXt Acc / F1-6 / F1-5D / H-F1", "MobileViT-v2 Acc / F1-6 / F1-5D / H-F1", "AcqInv-ConvNeXt Acc / F1-6 / F1-5D / H-F1"],
    [
        ["Clean Baseline (320 px cache)", "77.62 / 75.85 / 71.02 / 100.00", "75.81 / 74.08 / 68.90 / 100.00", "77.26 / 75.50 / 70.60 / 100.00"],
        ["Grayscale (L → RGB)", "57.40 / 59.03 / 51.32 / 97.62", "61.55 / 62.33 / 55.04 / 98.80", "69.31 / 69.34 / 63.45 / 98.80"],
        ["Gaussian Blur (r = 2.5)", "44.95 / 44.57 / 33.75 / 98.77", "44.77 / 46.19 / 35.69 / 98.77", "69.86 / 66.71 / 60.53 / 97.62"],
        ["JPEG q = 20", "72.20 / 70.36 / 64.73 / 98.77", "67.51 / 67.74 / 61.29 / 100.00", "77.08 / 75.77 / 70.92 / 100.00"],
        ["Re-encode 1:1 (JPEG q = 85, no EXIF)", "74.91 / 72.85 / 67.66 / 98.80", "72.56 / 71.30 / 65.56 / 100.00", "Not evaluated"],
        ["Central-Region (Background-Masked)", "76.53 / 75.83 / 71.23 / 98.80", "72.38 / 71.38 / 65.65 / 100.00", "Not evaluated"],
        ["Peripheral-Border (Center-Masked)", "60.65 / 59.29 / 51.62 / 97.62", "58.66 / 58.23 / 50.12 / 98.80", "Not evaluated"],
    ],
    font_pt=7.7, col_widths_in=[1.8, 1.7, 1.7, 1.7]
)
add_table(
    "Table 8: Zero-shot external validation across three non-Samsung CC BY 4.0 datasets (N = 1,027; MapF1 = Macro-F1 restricted to mapped two-class subset).",
    ["External Benchmark (Zero-Shot)", "N", "EXIF Devices", "ConvNeXt H-Rec / MapF1", "Swin H-Rec / MapF1", "MobileViT H-Rec / MapF1", "3-Ens H-Rec / MapF1"],
    [
        ["PlantDoc Soyabean (CC BY 4.0)", "56", "Canon/Nikon/None", "76.79% / N/A", "76.79% / N/A", "48.21% / N/A", "75.00% / N/A"],
        ["Mendeley 6fhphxg297.2 (H+Rust)", "188", "Moto Z4, Canon 7DII", "19.79% / 88.26%", "32.29% / 96.28%", "23.96% / 89.89%", "27.08% / 92.55%"],
        ["Mendeley bycbh73438.1 (H+Pest)", "783", "No EXIF (Brazil)", "97.13% / 32.67%", "95.04% / 32.89%", "92.43% / 36.20%", "97.13% / 32.85%"],
    ],
    font_pt=7.6, col_widths_in=[1.55, 0.35, 1.0, 1.0, 1.0, 1.0, 1.0]
)
add_fig("fig07_shortcut_and_external_proof.png", "Figure 8: (a) Stress perturbation robustness; (b) Peripheral-border & 1:1 re-encode probes; (c) Zero-shot External Healthy Recall collapse.")

add_h2("5.5 Resolution-Controlled Flat 448 px Control, Five-Fold HNSR & Residual-HNSR (RQ3)")
add_p(
    f"To isolate whether Fold-0 HNSR gains stem from 448 × 448 input resolution or hierarchical specialist decomposition, we trained a flat six-class ConvNeXt-Tiny control directly at 448 × 448 on Fold 0 (Table 9). "
    f"Raising resolution alone actually lowered Macro-F1 from 75.85% (320 px) to {flat_m['test_f1']:.2f}% ({flat_m['test_acc']:.2f}% Acc, {flat_m['test_5dis_f1']:.2f}% 5-Diseased F1, ECE {flat_m['ece_cal']:.4f}; McNemar vs. 320 px p = {step1['flat448']['mcnemar_flat448_vs_base320']['p']:.3f}). "
    f"Relative to this flat 448 px control, Hard-HNSR (78.22% Macro-F1, p = {step1['flat448']['mcnemar_hard_hnsr_vs_flat448']['p']:.4f}) and Calibrated Residual-HNSR ({step1['flat448']['res_hnsr_f0_f1']:.2f}% Macro-F1, p = {step1['flat448']['mcnemar_res_hnsr_vs_flat488']['p'] if 'mcnemar_res_hnsr_vs_flat488' in step1['flat448'] else step1['flat448']['mcnemar_res_hnsr_vs_flat448']['p']:.4f}) recover +3.33 to +3.71 pp on Fold 0, indicating the improvement arises from specialist decoupling rather than resolution alone."
)
add_p(
    "Across all 5 group-split folds (Seed 42, N = 2,769 OOF, Table 9, Figure 9), exploratory HNSR results remain modest and statistically non-significant: naive Hard-HNSR changes ConvNeXt-Tiny by +0.48 pp (75.41% → 75.89%, Frog-eye +7.34 pp, Septoria −5.45 pp, Pooled OOF McNemar p = 0.536) and lowers MobileViT-v2 by −1.43 pp (74.01% → 72.57%, p = 0.061). "
    "Calibrated Residual-HNSR improves calibration and yields small positive Macro-F1 shifts under both validation selection objectives: under Val-NLL tuning, ConvNeXt-Tiny moves +0.80 pp to 76.21 ± 1.15% (Frog-eye +5.03 pp to 56.35%, Septoria −1.16 pp to 63.32%, ECE 0.0597 → 0.0527, OOF McNemar p = 0.124, Nadeau–Bengio p = 0.198), and MobileViT-v2 moves +0.37 pp to 74.38% (Septoria +2.49 pp to 60.97%, ECE 0.0492 → 0.0413, OOF McNemar p = 0.129); under Val-F1 tuning, MobileViT-v2 reaches 74.49% (p = 0.0785). On Fold 0, 320 × 320 Class-Balanced Focal Loss alone scores 78.70% Acc / 77.21% F1 (ECE 0.0374). Because multi-fold HNSR ran only on Seed 42 of the group split, it stands as an exploratory refinement whose non-significant average gains show that hierarchy alone cannot break the necrotic-spot ceiling."
)
add_table(
    "Table 9: Flat 448 × 448 Fold-0 control and five-fold (Seed 42, N = 2,769) Baseline vs. Hard-HNSR vs. Calibrated Residual-HNSR.",
    ["Method & Scope", "Acc (%)", "Macro-F1 (%)", "Rust F1 (%)", "Septoria F1 (%)", "Frog-eye F1 (%)", "ECE", "NB p / OOF McNemar"],
    [
        ["--- Fold-0 Resolution Control (n = 554) ---", "---", "---", "---", "---", "---", "---", "---"],
        ["ConvNeXt-T Baseline (320 px)", "77.62", "75.85", "76.65", "56.36", "59.74", "0.0614", "Ref (p = 0.349 vs. 448)"],
        ["ConvNeXt-T Flat Control (448 px)", f"{flat_m['test_acc']:.2f}", f"{flat_m['test_f1']:.2f}", f"{flat_m['per_cls_f1']['rust']:.2f}", f"{flat_m['per_cls_f1']['septoria_brown_spot']:.2f}", f"{flat_m['per_cls_f1']['frog_eye_leaf_spot']:.2f}", f"{flat_m['ece_cal']:.4f}", "p = 0.044 vs. Hard-HNSR"],
        ["ConvNeXt-T Hard-HNSR (Fold 0)", "79.24", "78.22", "78.53", "62.18", "65.71", "0.0488", "p = 0.072 (Res vs. 448)"],
        ["--- 5-Fold Group CV (Seed 42, N = 2,769) ---", "---", "---", "---", "---", "---", "---", "---"],
        ["ConvNeXt-T Baseline Generalist", "77.46 ± 0.48", "75.41 ± 0.78", "77.51", "64.48", "51.32", "0.0597", "Reference"],
        ["ConvNeXt-T + Hard-HNSR (448 px)", "77.79 ± 0.95", "75.89 ± 1.85", "78.57", "59.03", "58.66", "0.0464", "p = 0.648 / p = 0.536"],
        ["ConvNeXt-T + Res-HNSR (Val-NLL)", "78.01 ± 0.57", "76.21 ± 1.15", "78.61", "63.32", "56.35", "0.0527", "p = 0.198 / p = 0.124"],
        ["ConvNeXt-T + Res-HNSR (Val-F1)", "77.83 ± 0.60", "76.16 ± 1.02", "78.37", "62.98", "56.96", "0.0497", "p = 0.242 / p = 0.326"],
        ["MobileViT-v2 Baseline Generalist", "75.59 ± 1.10", "74.01 ± 1.57", "75.32", "58.48", "54.00", "0.0492", "Reference"],
        ["MobileViT-v2 + Hard-HNSR (448 px)", "74.61 ± 1.73", "72.57 ± 1.82", "72.80", "57.10", "49.37", "0.0521", "p = 0.292 / p = 0.061"],
        ["MobileViT-v2 + Res-HNSR (Val-NLL)", "76.16 ± 0.90", "74.38 ± 1.60", "76.16", "60.97", "52.97", "0.0413", "p = 0.331 / p = 0.129"],
        ["MobileViT-v2 + Res-HNSR (Val-F1)", "76.27 ± 1.19", "74.49 ± 1.55", "76.15", "60.82", "53.43", "0.0667", "p = 0.334 / p = 0.079"],
    ],
    font_pt=7.3, col_widths_in=[1.85, 0.80, 0.80, 0.60, 0.65, 0.65, 0.48, 1.07]
)
add_fig("fig08_hnsr_5fold_comparison.png", "Figure 9: Five-fold (N = 2,769) Baseline Generalist vs. Hard-HNSR vs. Calibrated Residual-HNSR across (a) F1 metrics and (b) ECE calibration.")

add_h2("5.6 Calibration, Grad-CAM Deletion CIs & 2,769-Image Confident Learning Flags (RQ3)")
add_p(
    f"Across 5 folds × 3 seeds (N = 2,769 OOF), temperature scaling improves ConvNeXt-Tiny ECE from 0.0539 to 0.0519 (NLL 0.6770 → 0.6756), Swin-Tiny NLL from 0.6504 to 0.6488 (ECE 0.0517), and MobileViT-v2 ECE from 0.0519 to 0.0515. On Fold 0, a 3-model calibrated ensemble improves Macro-F1 to 76.54% (77.98% Acc, NLL 0.6124). "
    f"Grad-CAM 10-step deletion AUC (n = 120 stratified, 2,000-resample 95% bootstrap CIs, Figure 10) indicates clear spatial localization above random deletion only for MobileViT-v2 ({gcam_ci['mobilevitv2_100']['cam_auc']:.4f} vs. {gcam_ci['mobilevitv2_100']['rnd_auc']:.4f}, gap +{gcam_ci['mobilevitv2_100']['gap_mean']:.4f}, 95% CI [{gcam_ci['mobilevitv2_100']['gap_ci95'][0]:+.4f}, {gcam_ci['mobilevitv2_100']['gap_ci95'][1]:+.4f}]). "
    f"ConvNeXt-Tiny shows a marginal positive gap (+{gcam_ci['convnext_tiny']['gap_mean']:.4f}, 95% CI [{gcam_ci['convnext_tiny']['gap_ci95'][0]:+.4f}, {gcam_ci['convnext_tiny']['gap_ci95'][1]:+.4f}]) whose CI spans zero, while Swin-Tiny's final post-LayerNorm features[-1] (+{gcam_ci['swin_t_last']['gap_mean']:.4f}, CI [{gcam_ci['swin_t_last']['gap_ci95'][0]:+.4f}, {gcam_ci['swin_t_last']['gap_ci95'][1]:+.4f}]) and pre-LN features[-2] (+{gcam_ci['swin_t_preLN']['gap_mean']:.4f}, CI [{gcam_ci['swin_t_preLN']['gap_ci95'][0]:+.4f}, {gcam_ci['swin_t_preLN']['gap_ci95'][1]:+.4f}]) both include zero."
)
add_p(
    f"Full-Dataset Confident Learning Flags (N = 2,769 OOF, 9-Run Calibrated Ensemble): Applying Northcutt et al. [34] across all 2,769 curated images flags {oof_cl['total_disputed']} candidate disputed labels ({oof_cl['pct_disputed']:.2f}%), awaiting expert plant-pathologist verification. "
    "Notably, 0/204 (0.0%) of Healthy images are flagged, whereas visually overlapping necrotic classes draw the highest flag rates: Frog-eye 26/169 (15.4%), Septoria 33/268 (12.3%), Rust 88/845 (10.4%), Pest attack 48/577 (8.3%), and Mosaic virus 36/706 (5.1%). "
    "Top candidate dispute pairs are rust → frog-eye (40), rust → septoria (24), mosaic → pest (20), rust → pest (18), and septoria → frog-eye (16), which is consistent with hard-class F1 plateauing near 55%–65%."
)
add_fig("fig09_gradcam_faithfulness.png", "Figure 10: 10-step Grad-CAM pixel deletion AUC vs. random baseline across 120 stratified test images with 95% bootstrap CIs.")

add_h2("5.7 Hardware Efficiency, RTX 4050 Launch Overhead & x86 CPU ONNX Deployment Caveats (RQ3)")
add_p(
    f"Table 10 and Figure 11 examine compute cost versus measured latency on an RTX 4050 Laptop GPU and an x86 desktop CPU (4 threads); note that x86 CPU ONNX Runtime timings are reported here as desktop deployment indicators rather than direct on-device Android smartphone benchmarks. "
    f"Although MobileViT-v2 requires 3.2× fewer true PyTorch FLOPs (5.66 GFLOPs; 2.92 thop GMACs) than ConvNeXt-Tiny (18.18 GFLOPs; 9.12 GMACs), it is 1.8× slower at GPU batch size 1 (12.21 ms vs. 6.72 ms FP16) because PyTorch profiler traces indicate MobileViT-v2 spends only 19.7% of batch-1 wall time executing CUDA kernels (Swin-Tiny 26.4%) versus 57.0% for ConvNeXt-Tiny. At batch size 32 FP16, MobileViT-v2 overtakes ConvNeXt-Tiny (54.90 ms vs. 65.69 ms). "
    f"On x86 CPU ONNX (4 threads), exported FP32 MobileViT-v2 ({onnx_sz['exported_fp32_mobilevit']['MiB']:.2f} MiB; matching the {onnx_sz['android_fp32_mobilevit']['MiB']:.2f} MiB bundled Android ONNX asset) achieves 34.4 ms inference with 99.82% PyTorch Top-1 agreement. By contrast, naive dynamic INT8 quantization ({onnx_sz['exported_int8_mobilevit']['MiB']:.2f} MiB) collapses MobileViT-v2 to 20.76% Top-1 agreement and slows inference 14.9× to 512.3 ms due to unsupported attention-slice quantization operators. Swin-Tiny INT8 speeds up (113.0 → 79.2 ms, 98.56% agreement), and ConvNeXt-Tiny FP32 ONNX reaches 100.00% agreement at 95.0 ms."
)
add_table(
    "Table 10: Native 320 × 320 RTX 4050 GPU efficiency, kernel-busy fraction, and x86 CPU ONNX FP32/INT8 benchmarks.",
    ["Backbone", "Params", "GMACs", "True GFLOPs", "B1 FP16 (ms)", "B32 FP16", "GPU-Busy", "x86 ONNX FP32", "x86 ONNX INT8"],
    [
        ["ConvNeXt-Tiny", "27.82 M", "9.12", "18.18", "6.72 ± 0.73 (197 MB)", "65.69 ms", "57.0%", "95.0 ms (100.0%)", "343.8 ms (98.38%)"],
        ["Swin-Tiny", "27.52 M", "9.93", "19.80", "18.51 ± 3.26 (202 MB)", "102.89 ms", "26.4%", "113.0 ms (100.0%)", "79.2 ms (98.56%)"],
        ["MobileViT-v2", "4.39 M", "2.92", "5.66", "12.21 ± 0.77 (63 MB)", "54.90 ms", "19.7%", "34.4 ms (99.82%)", "512.3 ms (20.76%)"],
    ],
    font_pt=7.4, col_widths_in=[0.85, 0.55, 0.48, 0.65, 1.15, 0.62, 0.56, 1.02, 1.02]
)
add_fig("fig10_efficiency_deployment.png", "Figure 11: (a) thop GMACs vs. true PyTorch GFLOPs at 320 × 320; (b) RTX 4050 FP16 latency vs. GPU kernel busy fraction; (c) x86 CPU ONNX FP32 vs. dynamic INT8 latency and Top-1 agreement.")

# Section 6 & 7 (Restrained, zero overreach)
add_h1("6. Discussion")
add_p(
    "Benchmark Synthesis & Acquisition Shortcut Implications: Across 90 five-fold CV runs and nine architectures, ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 achieve similar 5-Diseased-Only Macro-F1 (66.54%–67.75% under date-blocked splits), with no statistically significant rank difference detected (Friedman p = 0.4493). "
    "The 99%–100% in-domain Healthy F1 across all architectures is consistent with a severe hardware/session shortcut: 100.0% of Healthy images were captured on a 2023 Samsung SM-A135F and 100.0% of Diseased images on a 2024 Samsung Galaxy F34 5G; peripheral-border CNNs without central-region pixels score 97.62%–98.80% Healthy F1; and zero-shot external testing drops Healthy Recall to 19.79%–32.29% on Motorola/Canon leaves."
)
add_p(
    "Data/Annotation Ceiling vs. Refinement: Dropping both copies of the 13 conflicting SHA-256 leaf duplicates changes 5-Diseased Macro-F1 by ≤0.26 pp, whereas OOF Confident Learning flags 8.34% (231/2,769) candidate label disputes concentrated in Frog-eye (15.4%) and Septoria (12.3%). Although 448 × 448 Residual-HNSR improves Fold-0 Macro-F1 over a flat 448 × 448 control (+3.33 pp) and lowers 5-fold ECE, its non-significant 5-fold average gain (+0.80 pp, p = 0.124) indicates that architectural hierarchy alone cannot surpass annotation noise."
)
add_p(
    "Deployment Caveats & Limitations: For mobile deployment using exported MobileViT-v2 ONNX models (16.86 MiB exported; 16.84 MiB bundled Android asset), practitioners should deploy FP32 (or hardware-supported FP16) rather than dynamic INT8 quantization, which degraded x86 ONNX agreement to 20.76%. Key limitations include single-state collection in MH-SoyaHealthVision, absence of GPS/field-plot metadata requiring capture-date grouping, and partial class coverage in available external datasets."
)

add_h1("7. Conclusion")
add_p(
    "This benchmark audit provides a leakage-aware assessment of six-class soybean leaf disease classification on MH-SoyaHealthVision. Leading with 5-Diseased-Only Macro-F1 (66.54%–67.75% under 0.00% date-blocked 5-fold CV) exposes the acquisition-hardware confound inflating 6-class scores, while 13/13 conflicting exact leaf duplicates, peripheral-border shortcut probes, and N = 1,027 zero-shot external evaluations clarify the limits of current models and guide safer FP32 ONNX deployment."
)

add_h1("Declarations")
add_p("Data and Code Availability: In-domain data come from the MH-SoyaHealthVision descriptor [1] via its Mendeley Data v1 archive (DOI: 10.17632/hkbgh5s3b7.1) [59]. External zero-shot benchmarks are publicly available under CC BY 4.0 from PlantDoc [11], Mendeley Data (DOI: 10.17632/6fhphxg297.2) [60], and Mendeley Data (DOI: 10.17632/bycbh73438.1) [61]. The complete curated codebase, split protocols, EXIF/duplicate manifests, and execution logs accompany this submission archive (Python 3.13.17, PyTorch 2.14.1+cu130, timm 1.0.30, onnxruntime 1.31.0) and will receive a permanent Zenodo DOI upon acceptance.")
add_p("CRediT Authorship Contribution Statement: Author 1: Conceptualization, Methodology, Software, Investigation, Formal analysis, Writing – original draft. Author 2: Data curation, Validation, Visualization, Writing – review & editing. Author 3: Supervision, Resources, Project administration, Writing – review & editing.")
add_p("Declaration of Competing Interest: The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.")
add_p("Funding: This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
add_p("Ethics Statement: Not applicable; this study analyzes publicly available plant leaf imagery and involves no human or animal subjects.")
add_p("Declaration of Generative AI and AI-Assisted Technologies in the Writing Process: During the preparation of this work, the authors used AI-assisted coding and editing tools to accelerate statistical scripting, document formatting, and prose clarity checks. After using these tools, the authors reviewed, executed, and independently verified all numerical computations, figures, and manuscript text, and take full responsibility for the content of the publication.")

add_h1("References")
for idx, (key, fb) in enumerate(REF_LIST, 1):
    add_p(fmt_ref(idx, key, fb), size=9.5)

docx_out = FINAL / "Soybean_Leaf_Disease_FINAL.docx"
doc.save(docx_out)

# Export PDF via MS Word COM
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

# Update RESPONSE_TO_REVIEWER.md & .docx covering all 7 senior critiques
rebuttal_items = [
    ("Critique 1 (5-Diseased Primary Framing, Narrowed Scope & Abstract <= 245 Words)",
     "Reframed the paper explicitly as a data-centric audit and empirical benchmark study with 3 crisp RQs, 4 contributions, and a 236-word Abstract. Promoted 5-Diseased-Only Macro-F1 (66.54%–67.75% under date-blocked CV) as the primary honest disease metric across Abstract, Section 5.2, Table 5, Discussion, and Conclusion."),
    ("Critique 2 (Capture-Date-Blocked Reframing, Holm Multiplicity & Low-Power Honesty)",
     "Renamed 'session-blocked' to 'date-blocked (capture-date grouped)' noting 53.56% per-date purity and lack of GPS/plot IDs. Added Holm step-down adjusted p-values for all 9 Group-vs-Date OOF McNemar tests (only ConvNeXt Seed 42 survives at p_holm = 0.0068) and replaced 'statistically indistinguishable' with power-aware statistical wording."),
    ("Critique 3 (Flat 448x448 Resolution Control & Resolution-Controlled HNSR Claims)",
     "Trained a new flat 448x448 six-class ConvNeXt-Tiny control on Fold 0 (75.99% Acc, 74.51% Macro-F1, p = 0.349 vs. 320px), confirming Residual-HNSR gains (+3.33 pp over flat 448px) arise from specialist decomposition rather than resolution alone. Unified both Val-NLL and Val-F1 Residual-HNSR rows in Table 9, highlighting Septoria -1.16 pp, p = 0.124, and Seed-42 group-split scope."),
    ("Critique 4 (Table 6 Post-hoc ConvNeXt-V2 Separation & Holm Adjustment)",
     "Moved ConvNeXt-V2 (lr = 1e-4) below a Table 6 divider as a post-hoc diagnostic sensitivity check, reported Holm-adjusted p-values for all 8 pre-specified Table-6 comparisons, and removed the invalid p = 0.46 comparison against Mohanty et al. (87.08%)."),
    ("Critique 5 (Central-Region Masking Honesty, Grad-CAM Bootstrap CIs & External Scope)",
     "Renamed 'leaf-only'/'background-only' to 'central-region (background-masked)' and 'peripheral-border (central-region masked)' noting the 83%–92% central-ellipse fallback next to Table 7. Added 2,000-resample 95% bootstrap CIs to Grad-CAM Deletion AUC gaps (Figure 10 & Section 5.6), defined MapF1 in Table 8, and noted external scope limitations."),
    ("Critique 6 (x86 CPU ONNX Caveats & Exact MiB Consistency)",
     "Reframed Section 5.7 and Table 10 explicitly as x86 CPU and RTX 4050 profiling caveats (distinct from direct phone measurements) and standardized exact MiB sizes (16.86 MiB exported FP32 ONNX; 16.84 MiB Android asset; 4.58 MiB INT8)."),
    ("Critique 7 (Zero Uncited References, Ref [26] Fix, Both-Dropped Duplicate Check & Restrained Tone)",
     "Cited all 61/61 references in-text (0 uncited), fixed Ref [26] publisher details, added the N = 2,756 both-copies-dropped duplicate sensitivity check (+0.17 to +0.26 pp delta), attributed the 3.8M ha figure to Shinde & Attar [1], and eliminated all promotional/overclaiming language."),
]
md_lines = ["# Point-by-Point Response to Reviewer\n"]
rdoc = docx.Document()
rtitle = rdoc.add_paragraph()
rr = rtitle.add_run("Point-by-Point Response to Reviewer Comments")
rr.bold = True; rr.font.size = Pt(14); rr.font.name = "Times New Roman"
for ht, bt in rebuttal_items:
    md_lines.append(f"## {ht}\n{bt}\n")
    ph = rdoc.add_paragraph(); rh = ph.add_run(ht); rh.bold = True; rh.font.size = Pt(11.5); rh.font.name = "Times New Roman"
    pb = rdoc.add_paragraph(); rb = pb.add_run(bt); rb.font.size = Pt(10.5); rb.font.name = "Times New Roman"
(FINAL / "RESPONSE_TO_REVIEWER.md").write_text("\n".join(md_lines), encoding="utf-8")
rdoc.save(FINAL / "RESPONSE_TO_REVIEWER.docx")

# ==============================================================================
# STEP 3: SYNC DESKTOP MIRRORS, UPDATE SUBMISSION FOLDER & REBUILD ZIP
# ==============================================================================
for fn in ["Soybean_Leaf_Disease_FINAL.docx", "main_final.pdf", "RESPONSE_TO_REVIEWER.docx", "RESPONSE_TO_REVIEWER.md", "references.bib"]:
    shutil.copy2(FINAL / fn, DESK_FIN / fn)
shutil.copytree(FIG_DIR, DESK_FIN / "figures", dirs_exist_ok=True)

if SUB.exists():
    d_man = SUB / "01_manuscript"
    for fn in ["Soybean_Leaf_Disease_FINAL.docx", "main_final.pdf", "RESPONSE_TO_REVIEWER.docx", "RESPONSE_TO_REVIEWER.md", "references.bib"]:
        shutil.copy2(FINAL / fn, d_man / fn)
    if (d_man / "main_final.tex").exists():
        (d_man / "main_final.tex").unlink()  # remove condensed mismatch per Step 3
    shutil.copytree(FIG_DIR, d_man / "figures", dirs_exist_ok=True)

    # Copy sanitized Step 1A script, study-area map script & lightweight logs into 03_code and 05_experiment_logs_and_proofs
    s1_code = (ROOT / "revision_v2" / "scripts" / "step1_flat448_and_stats.py").read_text(encoding="utf-8")
    s1_code = s1_code.replace("wave2_train_lib", "train_utils")
    (SUB / "03_code" / "experiments" / "16_flat448_control_and_stats.py").write_text(s1_code, encoding="utf-8")
    shutil.copy2(ROOT / "revision_v2" / "scripts" / "generate_study_area_map.py", SUB / "03_code" / "experiments" / "17_study_area_map.py")

    p_s3 = SUB / "05_experiment_logs_and_proofs" / "03_five_fold_cv_group_and_hnsr"
    flat_dst = p_s3 / "flat448_control"
    flat_dst.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "revision_v2" / "flat448_control").glob("*"):
        if f.is_file() and f.suffix in {".csv", ".json", ".npz"}:
            shutil.copy2(f, flat_dst / f.name)
    shutil.copy2(RES / "critique_resolution_step1.json", p_s3 / "critique_resolution_step1.json")

    # Update CHECKPOINT_SHA256_MANIFEST.csv
    ckpt_roots = [ROOT / "runs", ROOT / "revision_v2", ROOT / "experiments", ROOT / "android_app" / "app" / "src" / "main" / "assets" / "models"]
    ckpt_rows = []
    for cr in ckpt_roots:
        if not cr.exists(): continue
        for f in sorted(cr.rglob("*")):
            if f.is_file() and f.suffix.lower() in {".pt", ".pth", ".onnx"}:
                h = hashlib.sha256()
                with open(f, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1024*1024), b""): h.update(chunk)
                ckpt_rows.append({"Relative_Path": str(f.relative_to(ROOT)).replace("\\", "/"), "Size_MB": f"{f.stat().st_size/(1024*1024):.3f}", "Last_Modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"), "SHA256": h.hexdigest()})
    with open(SUB / "05_experiment_logs_and_proofs" / "CHECKPOINT_SHA256_MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["Relative_Path", "Size_MB", "Last_Modified", "SHA256"]); w.writeheader(); w.writerows(ckpt_rows)

    # Re-execute 02_verify_all_results_and_logs.ipynb including Step 1 verification
    nb2_p = SUB / "02_notebooks" / "02_verify_all_results_and_logs.ipynb"
    nb2 = nbf.read(nb2_p, as_version=4)
    # Replace or append cell verifying flat448 + both-dropped + Grad-CAM CIs cleanly
    nb2.cells = [c for c in nb2.cells if not (c.cell_type == "code" and "# 7. Flat 448x448 Control" in c.source)]
    nb2.cells.append(nbf.v4.new_code_cell("""# 7. Flat 448x448 Control, Both-Copies-Dropped Duplicate Check & Grad-CAM Bootstrap CIs
c1 = json.loads((LOGS / "03_five_fold_cv_group_and_hnsr" / "critique_resolution_step1.json").read_text())
print("Flat 448x448 ConvNeXt-T:", round(c1["flat448"]["flat448_metrics"]["test_acc"], 2), round(c1["flat448"]["flat448_metrics"]["test_f1"], 2))
print("Both-dropped OOF N:", c1["both_copies_dropped"]["models"]["convnext_tiny"]["oof_clean_n"], "-> 5Dis F1:", round(c1["both_copies_dropped"]["models"]["convnext_tiny"]["oof_5dis_clean"], 2))
print("Grad-CAM CIs:", {k: (round(v["gap_mean"], 4), [round(x, 4) for x in v["gap_ci95"]]) for k, v in c1["gradcam_ci"].items()})"""))
    client = NotebookClient(nb2, timeout=120, kernel_name="python3", resources={"metadata": {"path": str(nb2_p.parent)}})
    client.execute()
    nbf.write(nb2, nb2_p)

    nb2_errs = [out for cell in nb2.cells if cell.cell_type == "code" for out in cell.get("outputs", []) if out.get("output_type") == "error"]

    # py_compile check without leaving __pycache__
    py_files = sorted((SUB / "03_code").rglob("*.py"))
    py_errs = []
    with tempfile.TemporaryDirectory() as _td:
        for idx_p, pf in enumerate(py_files):
            try: py_compile.compile(str(pf), cfile=os.path.join(_td, f"m{idx_p}.pyc"), doraise=True)
            except Exception as e: py_errs.append(f"{pf.name}: {e}")
    for pc in SUB.rglob("__pycache__"):
        if pc.is_dir(): shutil.rmtree(pc)

    # Rebuild ZIP
    if ZIP_PATH.exists(): ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(SUB.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=str(Path("MH_SoyaHealthVision_SUBMISSION") / f.relative_to(SUB)))
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zip_ok = (zf.testzip() is None)

# ==============================================================================
# FINAL CRITIQUE RESOLUTION AUDIT -> D:\MHsoy2\CRITIQUE_RESOLUTION_AUDIT.txt
# ==============================================================================
d_chk = docx.Document(docx_out)
body_paras = []
in_refs = False
for p in d_chk.paragraphs:
    if p.text.strip() == "References":
        in_refs = True; continue
    if not in_refs:
        body_paras.append(p.text)
for t in d_chk.tables:
    for r in t.rows:
        for c in r.cells:
            body_paras.append(c.text)
body_txt = "\n".join(body_paras)
full_txt = "\n".join([p.text for p in d_chk.paragraphs] + [c.text for t in d_chk.tables for r in t.rows for c in r.cells])

# Uncited reference check [1]..[61]
cited_nums = set()
for grp in re.findall(r"\[([0-9,\s–\-]+)\]", body_txt):
    for part in grp.split(","):
        part = part.strip()
        if "–" in part or "-" in part:
            ab = re.split(r"[–\-]", part)
            if len(ab) == 2 and ab[0].strip().isdigit() and ab[1].strip().isdigit():
                for x in range(int(ab[0]), int(ab[1]) + 1): cited_nums.add(x)
        elif part.isdigit():
            cited_nums.add(int(part))
uncited = [i for i in range(1, 62) if i not in cited_nums]

BANNED = ["proves", "proved", "proving", "crucially", "remarkably", "complete forensic audit", "rigorous", "causal shortcut proofs", "directly explains", "genuine faithfulness", "statistically indistinguishable", "Wave 3A", "Wave 3B", "p = 0.46", "[[", "]]", "PENDING", "`", "!", ", [],"]
scan_counts = {
    tok: len(re.findall(r"\b" + re.escape(tok) + r"\b", full_txt, flags=re.IGNORECASE))
    if re.fullmatch(r"[A-Za-z0-9 ]+", tok)
    else full_txt.count(tok)
    for tok in BANNED
}
abs_wc = len(ABSTRACT_TEXT.split())

fig_caps = [p.text.split(":")[0].strip() for p in d_chk.paragraphs if re.match(r"^Figure\s+\d+:", p.text.strip())]
expected_caps = [f"Figure {i}" for i in range(1, 12)]
fig_seq_ok = (fig_caps == expected_caps)
fig_in_text = sorted({int(m) for m in re.findall(r"\bFigure\s+(\d+)", body_txt)})
multi_num_hits = re.findall(r"\[\d+\s*[,;\-–]\s*\d+[^\]]*\]", body_txt)
adj_hits = re.findall(r"\]\s*[,;&/\-]?\s*\[", body_txt)

audit_lines = [
    "=" * 80,
    "FINAL SENIOR-CRITIQUE RESOLUTION AUDIT REPORT",
    "=" * 80,
    f"Timestamp: {datetime.now().isoformat(timespec='seconds')}",
    f"Updated_DOCX: {docx_out} ({docx_out.stat().st_size} B)",
    f"Updated_PDF: {pdf_out} ({pdf_out.stat().st_size} B) | Pages={pdf_pages}",
    f"Abstract_Word_Count: {abs_wc} (Target <= 250)",
    f"Figure_Captions_Sequential: {fig_seq_ok} | Captions={fig_caps} | InText_Nums={fig_in_text}",
    f"Multi_Number_Brackets_Found: {len(multi_num_hits)} ({multi_num_hits}) | Adjacent_Brackets_Found: {len(adj_hits)} ({adj_hits})",
    "",
    "SECTION 1: NEW FLAT 448x448 CONVNEXT-TINY CONTROL RESULTS",
    f"  Flat 448x448 (Fold 0, Seed 42): Acc={flat_m['test_acc']:.2f}%, MacroF1={flat_m['test_f1']:.2f}%, 5DisF1={flat_m['test_5dis_f1']:.2f}%, Rust={flat_m['per_cls_f1']['rust']:.2f}%, Sept={flat_m['per_cls_f1']['septoria_brown_spot']:.2f}%, Frog={flat_m['per_cls_f1']['frog_eye_leaf_spot']:.2f}%, ECE_Cal={flat_m['ece_cal']:.4f}",
    f"  McNemar Flat448 vs Base320: p={step1['flat448']['mcnemar_flat448_vs_base320']['p']:.4f}",
    f"  McNemar Hard-HNSR vs Flat448: p={step1['flat448']['mcnemar_hard_hnsr_vs_flat448']['p']:.4f}",
    f"  McNemar Res-HNSR ({step1['flat448']['res_hnsr_f0_f1']:.2f}%) vs Flat448: p={step1['flat448']['mcnemar_res_hnsr_vs_flat448']['p']:.4f}",
    "",
    "SECTION 2: BOTH-COPIES-DROPPED CONFLICTING-DUPLICATE CHECK (N=2,756 vs N=2,769)",
    f"  Retained conflicting copies: {step1['both_copies_dropped']['n_retained_in_curated']} total, {step1['both_copies_dropped']['n_in_fold0']} in Fold-0 test",
    f"  ConvNeXt OOF 5-Dis F1: {both_m['convnext_tiny']['oof_5dis_orig']:.2f}% (N=2,769) -> {both_m['convnext_tiny']['oof_5dis_clean']:.2f}% (N=2,756)",
    f"  Swin-Tiny OOF 5-Dis F1: {both_m['swin_t']['oof_5dis_orig']:.2f}% (N=2,769) -> {both_m['swin_t']['oof_5dis_clean']:.2f}% (N=2,756)",
    f"  MobileViT OOF 5-Dis F1: {both_m['mobilevitv2_100']['oof_5dis_orig']:.2f}% (N=2,769) -> {both_m['mobilevitv2_100']['oof_5dis_clean']:.2f}% (N=2,756)",
    "",
    "SECTION 3: HOLM-ADJUSTED MCNEMAR TABLES & GRAD-CAM 95% BOOTSTRAP CIs",
    f"  Group-vs-Date 9-Test Holm: {[(r['arch'], r['seed'], round(r['p_raw'], 5), round(r['p_holm'], 4)) for r in step1['rq2_holm']]}",
    f"  Table-6 8-Test Holm: {[(r['model'], round(r['p_raw'], 5), round(r['p_holm'], 4)) for r in step1['table6_holm']]}",
    f"  Grad-CAM 95% CIs: { {k: (round(v['gap_mean'], 4), [round(x, 4) for x in v['gap_ci95']]) for k, v in gcam_ci.items()} }",
    "",
    "SECTION 4: ZERO-UNCITED-REFERENCE CHECK",
    f"  Cited Count: {len(cited_nums)}/61 | Uncited_List: {uncited}",
    "",
    "SECTION 5: ZERO-PROMOTIONAL-WORD & ZERO-DEFECT SCAN (ALL MUST BE 0)",
    f"  Counts: {scan_counts}",
    "",
    "SECTION 6: REFRESHED DESKTOP ZIP VERIFICATION",
    f"  Zip_Path: {ZIP_PATH} ({ZIP_PATH.stat().st_size / (1024*1024):.2f} MB) | Integrity_OK={zip_ok}",
    f"  Notebook_02 Cell_Errors: {len(nb2_errs)} | py_compile: {len(py_files)-len(py_errs)}/{len(py_files)} passed",
    "=" * 80,
]

qa_out = ROOT / "CRITIQUE_RESOLUTION_AUDIT.txt"
qa_out.write_text("\n".join(audit_lines) + "\n", encoding="utf-8")
print(f"Multi_Number_Brackets_Found: {len(multi_num_hits)}")
print(f"Adjacent_Brackets_Found: {len(adj_hits)}")
print(f"Cited_References_Count: {len(cited_nums)}/61")
print(f"Abstract_Word_Count: {abs_wc}")
print(f"Updated_PDF: Pages={pdf_pages} | Size_MB={pdf_out.stat().st_size / (1024*1024):.2f}")
print(f"Updated_ZIP: Size_MB={ZIP_PATH.stat().st_size / (1024*1024):.2f} | Integrity_OK={zip_ok}")
print(f"BANNED_NONZERO: { {k:v for k,v in scan_counts.items() if v != 0} }")
