"""Generate native 1:1 print-scale (5.65 in wide, 10.5-12 pt fonts) DFDs,
workflow, architecture, Android pipeline, and modality overview diagrams
for D:\\MHsoy2\\MHsoy2_Project_Report.
"""

import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
import pymupdf
from PIL import Image
from pptx import Presentation

ROOT = Path(r"D:\MHsoy2")
OUT = ROOT / "report_assets"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.unicode_minus": False,
    "figure.dpi": 300,
    "savefig.dpi": 300,
})


def extract_nist_logos():
    doc = pymupdf.open(r"D:\Detection and Protection of Phising Attack on Mobile Devices report.pdf")
    for idx, info in enumerate(doc[0].get_images(full=True)):
        pix = doc.extract_image(info[0])
        p = OUT / f"nist_logo_pdf_{idx}.{pix['ext']}"
        p.write_bytes(pix["image"])

    prs = Presentation(r"D:\MHsoy2\minorPPt.pptx")
    for idx, sh in enumerate(prs.slides[0].shapes):
        if sh.shape_type == 13 and idx < 4:
            p = OUT / f"ppt_s0_img_{idx}.{sh.image.ext}"
            p.write_bytes(sh.image.blob)


def draw_entity(ax, cx, cy, w, h, title, facecolor="#1F4E79", edgecolor="#0F2C4C", textcolor="white", fontsize=11):
    box = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.6, facecolor=facecolor, edgecolor=edgecolor, zorder=3,
    )
    ax.add_patch(box)
    ax.text(cx, cy, title, ha="center", va="center", fontsize=fontsize, fontweight="bold", color=textcolor, zorder=4)


def draw_process(ax, cx, cy, w, h, num, title, facecolor="#E8F1FA", edgecolor="#1F4E79", fontsize=10.5):
    box = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.22",
        linewidth=1.8, facecolor=facecolor, edgecolor=edgecolor, zorder=3,
    )
    ax.add_patch(box)
    ax.text(cx, cy + h * 0.25, num, ha="center", va="center", fontsize=fontsize, fontweight="bold", color="#0F2C4C", zorder=4)
    ax.plot([cx - w / 2 + 0.08, cx + w / 2 - 0.08], [cy + h * 0.08, cy + h * 0.08], color=edgecolor, lw=1.0, zorder=4)
    ax.text(cx, cy - h * 0.18, title, ha="center", va="center", fontsize=fontsize, fontweight="bold", color="#111827", zorder=4)


def draw_datastore(ax, cx, cy, w, h, code, title, facecolor="#FEF9E7", edgecolor="#8A5A00", fontsize=10.5):
    x0, y0 = cx - w / 2, cy - h / 2
    rect = patches.Rectangle((x0, y0), w, h, facecolor=facecolor, edgecolor="none", zorder=2)
    ax.add_patch(rect)
    ax.plot([x0, x0 + w], [y0 + h, y0 + h], color=edgecolor, lw=1.5, zorder=3)
    ax.plot([x0, x0 + w], [y0, y0], color=edgecolor, lw=1.5, zorder=3)
    ax.plot([x0, x0], [y0, y0 + h], color=edgecolor, lw=1.5, zorder=3)
    ax.plot([x0 + 0.42, x0 + 0.42], [y0, y0 + h], color=edgecolor, lw=1.2, zorder=3)
    ax.text(x0 + 0.21, cy, code, ha="center", va="center", fontsize=fontsize, fontweight="bold", color="#6E4700", zorder=4)
    ax.text(x0 + 0.42 + (w - 0.42) / 2, cy, title, ha="center", va="center", fontsize=fontsize - 0.3, fontweight="bold", color="#1F2937", zorder=4)


def draw_arrow(ax, p1, p2, label="", lx=None, ly=None, color="#334155", rad=0.0, fontsize=10.0):
    arr = FancyArrowPatch(
        p1, p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=6.5,head_width=4.0",
        linewidth=1.4, color=color, zorder=2,
    )
    ax.add_patch(arr)
    if label:
        mx = (p1[0] + p2[0]) / 2 if lx is None else lx
        my = (p1[1] + p2[1]) / 2 if ly is None else ly
        ax.text(
            mx, my, label,
            ha="center", va="center", fontsize=fontsize, color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", lw=0.7),
            zorder=5,
        )


def make_dfd_level0():
    """Vertical 3-tier Level 0 DFD sized 5.65x5.35 in so all text prints at 10.5-12 pt."""
    fig, ax = plt.subplots(figsize=(5.65, 5.35), dpi=300)
    ax.set_xlim(0, 5.65)
    ax.set_ylim(0, 5.35)
    ax.axis("off")

    ax.text(2.825, 5.15, "Level 0 Context Data Flow Diagram", ha="center", va="center", fontsize=12.5, fontweight="bold", color="#0F2C4C")

    draw_entity(ax, 1.38, 4.42, 2.52, 0.72, "Field User / Scout\n(Mobile & Web Client)", fontsize=10.8)
    draw_entity(ax, 4.27, 4.42, 2.52, 0.72, "Mendeley Data V1\n(MH-SoyaHealthVision)", facecolor="#1B6B58", edgecolor="#0F473A", fontsize=10.8)

    draw_process(ax, 2.825, 2.65, 4.65, 1.25, "Process 0", "MHsoy2 Soybean Disease Diagnostic &\nBenchmark System (Training + Web + APK)", fontsize=11.0)

    draw_entity(ax, 1.38, 0.62, 2.52, 0.76, "Agronomist Report &\nField Mitigation Advice", facecolor="#2E5A88", edgecolor="#17375E", fontsize=10.8)
    draw_entity(ax, 4.27, 0.62, 2.52, 0.76, "Verified Benchmarks &\nOffline ONNX APK", facecolor="#5B2C83", edgecolor="#3B1959", fontsize=10.8)

    draw_arrow(ax, (1.05, 4.04), (1.35, 3.30), "Photo URI &\nModel Choice", lx=0.92, ly=3.68, fontsize=10.0)
    draw_arrow(ax, (1.88, 3.30), (1.68, 4.04), "Diagnosis, Softmax\n& CAM Overlay", lx=2.25, ly=3.68, fontsize=10.0)
    draw_arrow(ax, (4.27, 4.04), (3.85, 3.30), "5,624 Raw Images\n(6 Leaf + 4 UAV)", lx=4.35, ly=3.68, fontsize=10.0)

    draw_arrow(ax, (1.85, 2.00), (1.38, 1.02), "Severity, Fungicide\nDosage & IPM Tips", lx=1.35, ly=1.55, fontsize=10.0)
    draw_arrow(ax, (3.80, 2.00), (4.27, 1.02), "5-Fold Splits, CIs,\nMcNemar & APK", lx=4.28, ly=1.55, fontsize=10.0)

    plt.tight_layout(pad=0.1)
    fig.savefig(OUT / "fig_dfd_level0.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_dfd_level1():
    """Portrait Level 1 DFD sized 5.65x8.15 in with 10.5-12 pt labels."""
    fig, ax = plt.subplots(figsize=(5.65, 8.15), dpi=300)
    ax.set_xlim(0, 5.65)
    ax.set_ylim(0, 8.15)
    ax.axis("off")

    ax.text(2.825, 7.95, "Level 1 Data Flow Diagram — End-to-End MHsoy2 Pipeline", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#0F2C4C")

    # Row 1: Raw source & Process 1.0
    draw_entity(ax, 1.25, 7.12, 2.28, 0.72, "Raw Mendeley V1\n(10 Archives, 5,624)", facecolor="#1B6B58", edgecolor="#0F473A", fontsize=10.5)
    draw_process(ax, 4.22, 7.12, 2.60, 0.90, "1.0 Audit & Deduplication", "SHA-256 Clone Removal\n& 64-bit dHash Clustering", facecolor="#E8F4EE", edgecolor="#1B6B58", fontsize=10.3)
    draw_arrow(ax, (2.41, 7.12), (2.90, 7.12), "Raw\nFiles", lx=2.66, ly=7.52, fontsize=9.8)

    # Row 2: D1 and Process 2.0
    draw_process(ax, 4.22, 5.55, 2.60, 0.92, "2.0 Partition & Cache", "StratifiedGroupKFold (5x)\n& 352 px JPEG Cache", facecolor="#EAF2FC", edgecolor="#1F4E79", fontsize=10.3)
    draw_datastore(ax, 1.25, 5.55, 2.32, 0.72, "D1", "Clean Splits Metadata\n(5,604 Curated Imgs)", fontsize=10.2)
    draw_arrow(ax, (4.22, 6.65), (4.22, 6.03), "-20 Clones · 71 Clusters", lx=4.22, ly=6.34, fontsize=9.8)
    draw_arrow(ax, (2.90, 5.55), (2.43, 5.55), "60/20/20\nCSV", lx=2.67, ly=5.95, fontsize=9.8)

    # Row 3: Process 3.0 & Process 4.0
    draw_process(ax, 4.22, 3.92, 2.60, 0.94, "3.0 2-Phase AMP Training", "ConvNeXt / Swin / MViT\n(2 Warm-up + 13 Cosine)", facecolor="#F3ECFA", edgecolor="#5B2C83", fontsize=10.2)
    draw_process(ax, 1.28, 3.92, 2.38, 0.94, "4.0 Audit & Profiling", "2,000 Bootstrap, McNemar\n& RTX 4050 Timing", facecolor="#FDF2E9", edgecolor="#B45309", fontsize=10.2)
    draw_arrow(ax, (4.22, 5.07), (4.22, 4.41), "Train / Val Batches", lx=4.22, ly=4.74, fontsize=9.8)
    draw_arrow(ax, (2.90, 3.92), (2.49, 3.92), "Logits", lx=2.69, ly=4.26, fontsize=9.8)

    # Row 4: Datastores D2 & D3
    draw_datastore(ax, 4.22, 2.38, 2.60, 0.72, "D2", "Checkpoints (.pt) &\n3 ONNX (logits+cams)", fontsize=10.2)
    draw_datastore(ax, 1.28, 2.38, 2.38, 0.72, "D3", "Disease Mitigation &\nDosage Catalog", fontsize=10.2)
    draw_arrow(ax, (4.22, 3.43), (4.22, 2.76), "Verified Weights", lx=4.22, ly=3.10, fontsize=9.8)

    # Row 5: Process 5.0 & Field User
    draw_process(ax, 2.825, 1.18, 3.55, 0.90, "5.0 Android & Web Inference", "ONNX Runtime 1.32 / PyTorch CUDA\n+ ReLU CAM + Agronomy Advice", facecolor="#EAF2FC", edgecolor="#1F4E79", fontsize=10.2)
    draw_arrow(ax, (4.22, 2.00), (3.65, 1.66), "ONNX Assets", lx=4.35, ly=1.84, fontsize=9.8)
    draw_arrow(ax, (1.28, 2.00), (1.95, 1.66), "IPM Tips", lx=1.22, ly=1.84, fontsize=9.8)

    draw_entity(ax, 2.825, 0.24, 5.15, 0.40, "Field Scout: Camera / Gallery  ->  Class, Softmax & CAM", facecolor="#1F4E79", edgecolor="#0F2C4C", fontsize=10.2)
    draw_arrow(ax, (2.30, 0.45), (2.30, 0.72), color="#0F2C4C")
    draw_arrow(ax, (3.35, 0.72), (3.35, 0.45), color="#0F2C4C")

    plt.tight_layout(pad=0.08)
    fig.savefig(OUT / "fig_dfd_level1.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_flow_report_diagram():
    """Vertical 5-stage pipeline card diagram at 5.65x7.9 in with 10.5-12 pt typography."""
    fig, ax = plt.subplots(figsize=(5.65, 7.9), dpi=300)
    ax.set_xlim(0, 5.65)
    ax.set_ylim(0, 7.9)
    ax.axis("off")

    ax.text(2.825, 7.72, "Five-Stage Experimental Workflow (MH-SoyaHealthVision)", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#0F2C4C")

    stages = [
        ("Stage 1\nRaw Data &\nReconciliation", "#E3F2FD", "#1565C0",
         "• Ingested 10 Mendeley V1 archives (10.47 GB)\n• Extracted 2,782 Leaf + 2,842 UAV = 5,624 files\n• Reconciled counts: Frog-eye 169 vs 222 reported"),
        ("Stage 2\nSHA-256 &\ndHash Audit", "#E8F5E9", "#2E7D32",
         "• SHA-256 purged 20 exact clones (13 Leaf + 7 UAV)\n• Clean totals: 2,769 Foliar + 2,835 UAV (5,604)\n• 64-bit dHash (<=4): 0 Leaf & 71 UAV clusters (192)"),
        ("Stage 3\nGroup-Stratified\n5-Fold Split", "#FFF3E0", "#D9530F",
         "• StratifiedGroupKFold (seed 42): zero cluster leaks\n• Fixed 60/20/20: 1,661 / 554 / 554 Leaf imgs\n• Fixed 60/20/20: 1,701 / 567 / 567 UAV frames"),
        ("Stage 4\nTwo-Phase AMP\nTraining", "#F3E5F5", "#6A1B9A",
         "• 320x320 crop, flip/rot/jitter, WeightedRandomSampler\n• AdamW (wd=0.05), LSCE (eps=0.1), Cosine LR\n• 2 frozen head epochs (3e-3) + 13 full epochs (3e-4)"),
        ("Stage 5\nHeld-Out Eval &\nEdge Export", "#E0F2F1", "#00695C",
         "• Tasks: 6-Class Leaf, 4-Class Leaf, 4-Class UAV\n• 2,000 Bootstrap CIs, McNemar tests, 3-seed runs\n• RTX 4050 latency + Offline ONNX Universal APK"),
    ]

    h = 1.24
    gap = 0.24
    top_y = 7.42
    for i, (left_lbl, bg, ec, body) in enumerate(stages):
        y0 = top_y - (i + 1) * h - i * gap
        outer = FancyBboxPatch((0.08, y0), 5.49, h, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor=bg, edgecolor=ec, zorder=2)
        ax.add_patch(outer)
        badge = FancyBboxPatch((0.08, y0), 1.48, h, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor=ec, edgecolor=ec, zorder=3)
        ax.add_patch(badge)
        ax.text(0.82, y0 + h / 2, left_lbl, ha="center", va="center", fontsize=10.8, fontweight="bold", color="white", zorder=4)
        ax.text(1.68, y0 + h / 2, body, ha="left", va="center", fontsize=10.3, color="#111827", linespacing=1.35, zorder=4)
        if i < len(stages) - 1:
            draw_arrow(ax, (2.825, y0 - 0.02), (2.825, y0 - gap + 0.02), color="#334155")

    plt.tight_layout(pad=0.08)
    fig.savefig(OUT / "report_fig_flow.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_arch_report_diagram():
    """Portrait comparative architecture diagram at 5.65x8.35 in with 10.2-11.5 pt typography."""
    fig, ax = plt.subplots(figsize=(5.65, 8.35), dpi=300)
    ax.set_xlim(0, 5.65)
    ax.set_ylim(0, 8.35)
    ax.axis("off")

    ax.text(2.825, 8.15, "Evaluated Vision Backbones & Task Output Heads", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#0F2C4C")

    # Top Input card
    inp = FancyBboxPatch((0.10, 6.82), 5.45, 1.05, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor="#E8EAF6", edgecolor="#3F51B5", zorder=2)
    ax.add_patch(inp)
    ax.text(2.825, 7.60, "Standardized Input Imagery (Ground Leaf & UAV)", ha="center", va="center", fontsize=11.0, fontweight="bold", color="#283593")
    ax.text(2.825, 7.12, "Short edge 364 px -> 320x320 Center Crop (RGB)\nImageNet Mean/Std Normalization", ha="center", va="center", fontsize=10.3, color="#111827", linespacing=1.25)

    draw_arrow(ax, (2.825, 6.80), (2.825, 6.50), color="#37474F")

    streams = [
        ("Stream A: ConvNeXt-Tiny (Pure Modern ConvNet)", "#E1F5FE", "#0277BD",
         "• 4x4 Stem -> 4 stages (3,3,9,3); 7x7 DW Conv + LN + GELU\n"
         "• Strong local bias for rust pustules & spot borders\n"
         "• 27.82 M | 9.12 GFLOPs | FP16: 6.30 ms | VRAM: 140.7 MB"),
        ("Stream B: Swin-Tiny (Shifted Window Transformer)", "#EDE7F6", "#512DA8",
         "• 4x4 Patch Embed -> W-MSA & SW-MSA (7x7 windows)\n"
         "• Global context for systemic mottling & leaf distortion\n"
         "• 27.52 M | 9.93 GFLOPs | FP16: 18.25 ms | VRAM: 146.8 MB"),
        ("Stream C: MobileViT-v2 (Separable Mobile Hybrid)", "#E8F5E9", "#2E7D32",
         "• 3x3 Stem + MV2 blocks + O(N) separable self-attention\n"
         "• Top UAV Acc (99.47%), 2.3x lower VRAM, 16.8 MB ONNX\n"
         "• 4.39 M | 2.92 GFLOPs | FP16: 11.05 ms | VRAM: 60.7 MB"),
    ]

    bh = 1.50
    top_b = 6.46
    for idx, (hdr, bg, ec, desc) in enumerate(streams):
        y0 = top_b - (idx + 1) * bh - idx * 0.16
        box = FancyBboxPatch((0.10, y0), 5.45, bh, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor=bg, edgecolor=ec, zorder=2)
        ax.add_patch(box)
        ax.text(0.24, y0 + bh - 0.25, hdr, ha="left", va="center", fontsize=10.8, fontweight="bold", color=ec, zorder=3)
        ax.plot([0.22, 5.42], [y0 + bh - 0.43, y0 + bh - 0.43], color=ec, lw=0.8, alpha=0.6)
        ax.text(0.24, y0 + (bh - 0.43) / 2, desc, ha="left", va="center", fontsize=10.0, color="#111827", linespacing=1.35, zorder=3)

    draw_arrow(ax, (2.825, 1.62), (2.825, 1.32), color="#37474F")

    # Bottom Output Head card
    head = FancyBboxPatch((0.10, 0.15), 5.45, 1.14, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor="#FFF3E0", edgecolor="#E65100", zorder=2)
    ax.add_patch(head)
    ax.text(2.825, 0.98, "Task Heads: Global Avg Pool + Linear + ReLU CAM", ha="center", va="center", fontsize=10.8, fontweight="bold", color="#BF360C")
    ax.text(2.825, 0.48, "6-Class Foliar (n=554 test)  |  4-Class UAV (n=567 test)\nSoftmax Probabilities + Label-Smoothed CE (eps=0.1)", ha="center", va="center", fontsize=10.0, color="#111827", linespacing=1.25)

    plt.tight_layout(pad=0.08)
    fig.savefig(OUT / "report_fig_arch.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_android_architecture():
    """2x2 serpentine pipeline diagram at 5.65x5.75 in with 10.5-12 pt fonts."""
    fig, ax = plt.subplots(figsize=(5.65, 5.75), dpi=300)
    ax.set_xlim(0, 5.65)
    ax.set_ylim(0, 5.75)
    ax.axis("off")

    ax.text(2.825, 5.55, "Offline Android ONNX Runtime Diagnostic Pipeline", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#0F2C4C")

    cards = [
        (0.10, 2.95, "1. Input & Compose UI", "#E8F1FA", "#1F4E79", [
            "Model Tab Switch (3 Models)",
            "Camera (FileProvider) / Picker",
            "ImageDecoder ARGB_8888",
        ]),
        (3.00, 2.95, "2. Tensor Preprocessing", "#E8F4EE", "#1B6B58", [
            "Aspect Scale: Short = 364 px",
            "Center Crop: 320 x 320 px",
            "ImageNet Norm FloatBuffer",
        ]),
        (3.00, 0.18, "3. Offline ONNX Engine", "#F3ECFA", "#5B2C83", [
            "leaf6_convnext_tiny (106 MB)",
            "leaf6_mobilevitv2 (16.8 MB)",
            "uav4_mobilevitv2 (16.8 MB)",
        ]),
        (0.10, 0.18, "4. Output & Mitigation", "#FDF2E9", "#B45309", [
            "Softmax Scores & Time (ms)",
            "10x10 ReLU CAM Jet Overlay",
            "Dosage & Field IPM Tips",
        ]),
    ]

    cw, ch = 2.55, 2.35
    for x0, y0, hdr, fc, ec, items in cards:
        outer = FancyBboxPatch((x0, y0), cw, ch, boxstyle="round,pad=0.02,rounding_size=0.10", lw=1.6, facecolor=fc, edgecolor=ec, zorder=2)
        ax.add_patch(outer)
        ax.text(x0 + cw / 2, y0 + ch - 0.25, hdr, ha="center", va="center", fontsize=11.0, fontweight="bold", color=ec, zorder=3)
        for j, txt in enumerate(items):
            cy = y0 + ch - 0.72 - j * 0.62
            inner = FancyBboxPatch((x0 + 0.12, cy - 0.23), cw - 0.24, 0.46, boxstyle="round,pad=0.01,rounding_size=0.06", lw=1.0, facecolor="white", edgecolor=ec, zorder=3)
            ax.add_patch(inner)
            ax.text(x0 + cw / 2, cy, txt, ha="center", va="center", fontsize=10.2, color="#111827", zorder=4)

    draw_arrow(ax, (2.67, 4.12), (2.98, 4.12), color="#1F2937")
    draw_arrow(ax, (4.28, 2.93), (4.28, 2.55), color="#1F2937")
    draw_arrow(ax, (2.98, 1.35), (2.67, 1.35), color="#1F2937")

    plt.tight_layout(pad=0.08)
    fig.savefig(OUT / "fig_android_pipeline.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_uav_and_modality_chart():
    """Vertical 2-panel modality + 60/20/20 split chart at 5.65x6.4 in with 10.5-11.5 pt text."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5.65, 6.45), dpi=300, gridspec_kw={"height_ratios": [1.0, 1.55]})

    counts_mod = [2769, 2835]
    labels_mod = ["Ground Leaf\n(2,769 images)", "UAV Canopy\n(2,835 frames)"]
    colors_mod = ["#1F4E79", "#1B8A7A"]
    _, _, autotexts = ax1.pie(
        counts_mod,
        labels=labels_mod,
        autopct="%1.1f%%",
        startangle=90,
        colors=colors_mod,
        explode=(0.03, 0.03),
        textprops={"fontsize": 11.0},
    )
    for t in autotexts:
        t.set_color("white")
        t.set_fontweight("bold")
    ax1.set_title("(a) Curated MH-SoyaHealthVision Share (5,604 Images)", fontsize=11.5, fontweight="bold", color="#0F2C4C")

    classes = [
        "Leaf: Rust", "Leaf: Mosaic", "Leaf: Pest", "Leaf: Septoria", "Leaf: Healthy", "Leaf: Frog-Eye",
        "UAV: Rust", "UAV: Pest", "UAV: Mosaic", "UAV: Healthy",
    ]
    train = np.array([507, 424, 345, 161, 123, 101, 600, 471, 464, 166])
    val = np.array([169, 141, 116, 54, 40, 34, 200, 157, 154, 56])
    test = np.array([169, 141, 116, 53, 41, 34, 200, 158, 154, 55])
    y = np.arange(len(classes))

    ax2.barh(y, train, color="#1F4E79", label="Train (60%)")
    ax2.barh(y, val, left=train, color="#1B8A7A", label="Val (20%)")
    ax2.barh(y, test, left=train + val, color="#D97706", label="Test (20%)")
    for idx in range(len(classes)):
        tot = int(train[idx] + val[idx] + test[idx])
        ax2.text(tot + 15, y[idx], str(tot), va="center", fontsize=10.2, fontweight="bold", color="#111827")
    ax2.set_yticks(y)
    ax2.set_yticklabels(classes, fontsize=10.5)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 1160)
    ax2.set_xlabel("Curated Image / Frame Count", fontsize=11.0)
    ax2.tick_params(axis="x", labelsize=10.5)
    ax2.set_title("(b) Fixed 60/20/20 Split Counts Across All 10 Subsets", fontsize=11.5, fontweight="bold", color="#0F2C4C", pad=26)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=3, fontsize=10.5, frameon=True)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)

    plt.tight_layout(h_pad=1.6)
    fig.savefig(OUT / "fig_modality_split_overview.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    extract_nist_logos()
    make_dfd_level0()
    make_dfd_level1()
    make_flow_report_diagram()
    make_arch_report_diagram()
    make_android_architecture()
    make_uav_and_modality_chart()
    print("All native 1:1 11-12pt diagrams built cleanly in", OUT)
