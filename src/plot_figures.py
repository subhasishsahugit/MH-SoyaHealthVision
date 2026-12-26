"""Unified figure generator for publication-grade vector PDF and 300-DPI raster PNG figures."""

import argparse
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
LABEL = {
    "convnext_tiny": "ConvNeXt-T",
    "swin_t": "Swin-T",
    "mobilevitv2_100": "MobileViT-v2",
}
COLOR = {
    "convnext_tiny": "#1f5f8b",
    "swin_t": "#b23a48",
    "mobilevitv2_100": "#2a9d8f",
}
MARK = {
    "convnext_tiny": "o",
    "swin_t": "s",
    "mobilevitv2_100": "^",
}

CLS_LABEL = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic virus",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria brown spot",
    "frog_eye_leaf_spot": "Frog eye leaf spot",
    "pest_attack": "Pest attack",
}

SHORT = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria",
    "frog_eye_leaf_spot": "Frog eye",
    "pest_attack": "Pest",
}

PUBLISHED_RAW = {
    "leaf": {
        "healthy": 204,
        "mosaic_virus": 707,
        "rust": 852,
        "septoria_brown_spot": 268,
        "frog_eye_leaf_spot": 222,
        "pest_attack": 582,
    },
    "uav": {
        "healthy": 281,
        "mosaic_virus": 773,
        "rust": 1001,
        "pest_attack": 790,
    },
}

PUBLISHED_FOUR = 87.08


def setup_matplotlib():
    """Sets standard academic styling for publication figures."""
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "axes.unicode_minus": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def save_figure(fig, name, output_dir, pad_inches=0.02):
    """Saves figure in both PNG and PDF formats."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        out_path = output_dir / f"{name}.{ext}"
        fig.savefig(out_path, format=ext, dpi=300, bbox_inches="tight", pad_inches=pad_inches)
    plt.close(fig)
    print(f"Generated {name}.png and {name}.pdf")


def _load_edge_df(results_dir):
    for fname in ("edge_cost_clean.csv", "hardware_profile.csv", "edge_cost.csv"):
        p = Path(results_dir) / fname
        if p.exists():
            return pd.read_csv(p).set_index("arch")
    return None


def _compute_split_stats(meta_dir):
    meta_dir = Path(meta_dir)
    stats = {
        "leaf_raw": 2782,
        "uav_raw": 2842,
        "leaf_curated": 2769,
        "uav_curated": 2835,
        "leaf_dup": 13,
        "uav_dup": 7,
        "uav_clusters": 71,
        "uav_cluster_imgs": 192,
        "leaf_train": 1661,
        "leaf_val": 554,
        "leaf_test": 554,
        "uav_train": 1701,
        "uav_val": 567,
        "uav_test": 567,
        "leaf_test_cls": {
            "healthy": 41,
            "mosaic_virus": 141,
            "rust": 169,
            "septoria_brown_spot": 53,
            "frog_eye_leaf_spot": 34,
            "pest_attack": 116,
        },
        "uav_test_cls": {
            "healthy": 55,
            "mosaic_virus": 154,
            "rust": 200,
            "pest_attack": 158,
        },
    }
    audit_p = meta_dir / "audit.csv"
    splits_p = meta_dir / "splits.csv"
    if audit_p.exists() and splits_p.exists():
        audit = pd.read_csv(audit_p)
        splits = pd.read_csv(splits_p)
        leaf_ok = audit[(audit["task"] == "leaf") & audit["ok"]]
        uav_ok = audit[(audit["task"] == "uav") & audit["ok"]]
        leaf = splits[splits["task"] == "leaf"]
        uav = splits[splits["task"] == "uav"]
        stats["leaf_raw"] = int(len(leaf_ok))
        stats["uav_raw"] = int(len(uav_ok))
        stats["leaf_curated"] = int(len(leaf))
        stats["uav_curated"] = int(len(uav))
        stats["leaf_dup"] = stats["leaf_raw"] - stats["leaf_curated"]
        stats["uav_dup"] = stats["uav_raw"] - stats["uav_curated"]
        grp = uav.groupby("group").size()
        stats["uav_clusters"] = int((grp > 1).sum())
        stats["uav_cluster_imgs"] = int(grp[grp > 1].sum())
        lc = leaf["split"].value_counts()
        uc = uav["split"].value_counts()
        stats["leaf_train"] = int(lc.get("train", 0))
        stats["leaf_val"] = int(lc.get("val", 0))
        stats["leaf_test"] = int(lc.get("test", 0))
        stats["uav_train"] = int(uc.get("train", 0))
        stats["uav_val"] = int(uc.get("val", 0))
        stats["uav_test"] = int(uc.get("test", 0))
        stats["leaf_test_cls"] = leaf[leaf["split"] == "test"]["cls"].value_counts().to_dict()
        stats["uav_test_cls"] = uav[uav["split"] == "test"]["cls"].value_counts().to_dict()
    return stats


def generate_flow_diagram(output_dir, meta_dir):
    """Generates the 5-stage pipeline workflow diagram synchronized with verified split metadata."""
    st_data = _compute_split_stats(meta_dir)
    total_raw = st_data["leaf_raw"] + st_data["uav_raw"]
    total_dup = st_data["leaf_dup"] + st_data["uav_dup"]

    with plt.rc_context({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"]}):
        fig, ax = plt.subplots(figsize=(15, 6.2), dpi=300)
        ax.set_xlim(0, 15)
        ax.set_ylim(0, 6.2)
        ax.axis("off")

        stages = [
            {
                "num": "1",
                "title": "Raw Data & Reconciliation",
                "bg": "#E3F2FD",
                "border": "#1565C0",
                "x": 0.3,
                "y": 0.6,
                "w": 2.6,
                "h": 5.0,
                "lines": [
                    "MH-SoyaHealthVision V1",
                    f"• {st_data['leaf_raw']:,} Leaf Images",
                    f"• {st_data['uav_raw']:,} UAV Frames",
                    "-----------------------",
                    "Inventory Reconciliation:",
                    "• Frog Eye: 169 vs 222 desc.",
                    "  (53 image shortfall)",
                    "• UAV: 3 frame shortfall",
                    f"• Total Raw: {total_raw:,} images",
                ],
            },
            {
                "num": "2",
                "title": "SHA-256 & dHash Audit",
                "bg": "#E8F5E9",
                "border": "#2E7D32",
                "x": 3.3,
                "y": 0.6,
                "w": 2.6,
                "h": 5.0,
                "lines": [
                    "Byte-Exact Deduplication:",
                    f"• {total_dup} Exact Clones Purged",
                    f"  ({st_data['leaf_dup']} Leaf + {st_data['uav_dup']} UAV)",
                    f"• {st_data['leaf_curated']:,} Curated Leaf",
                    f"• {st_data['uav_curated']:,} Curated UAV",
                    "-----------------------",
                    "dHash Audit (dist <= 4):",
                    "• Leaf: 0 Near Dup Clusters",
                    f"• UAV: {st_data['uav_clusters']} Flight Clusters",
                    f"  ({st_data['uav_cluster_imgs']} Contaminated Frames)",
                ],
            },
            {
                "num": "3",
                "title": "Group-Stratified Split",
                "bg": "#FFF3E0",
                "border": "#E65100",
                "x": 6.3,
                "y": 0.6,
                "w": 2.6,
                "h": 5.0,
                "lines": [
                    "Disjoint 5-Fold Partition:",
                    "• Deterministic Frozen Split",
                    "• Zero Cross Fold Leakage",
                    "-----------------------",
                    "Split Allocations (60/20/20):",
                    f"• Training: {st_data['leaf_train']:,} Leaf / {st_data['uav_train']:,} UAV",
                    f"• Validation: {st_data['leaf_val']:,} Leaf / {st_data['uav_val']:,} UAV",
                    "  (Checkpoint Selection)",
                    f"• Held Out Test: {st_data['leaf_test']:,} Leaf / {st_data['uav_test']:,} UAV",
                    "  (Strict Single Evaluation)",
                ],
            },
            {
                "num": "4",
                "title": "Two-Phase Training",
                "bg": "#F3E5F5",
                "border": "#7B1FA2",
                "x": 9.3,
                "y": 0.6,
                "w": 2.6,
                "h": 5.0,
                "lines": [
                    "Torchvision Pipeline:",
                    "• Bilinear Crop: 320x320",
                    "• Flips, Rotation, Jitter",
                    "-----------------------",
                    "Optimization Recipe:",
                    "• AdamW (weight decay 0.05)",
                    "• WeightedRandomSampler",
                    "• LSCE Loss (epsilon = 0.1)",
                    "• 2 Frozen Head Warm-up",
                    "• 13 Unfrozen Cosine Epochs",
                ],
            },
            {
                "num": "5",
                "title": "Held-Out Evaluation",
                "bg": "#E0F2F1",
                "border": "#00695C",
                "x": 12.3,
                "y": 0.6,
                "w": 2.6,
                "h": 5.0,
                "lines": [
                    "Benchmark Tasks:",
                    "• 6-Class Full Foliar",
                    "• Matched 4-Class Foliar",
                    "• 4-Class Canopy UAV",
                    "-----------------------",
                    "Statistical Rigor:",
                    "• 2,000 Bootstrap 95% CIs",
                    "• Paired McNemar Exact Tests",
                    "• 3-Seed Variance Evaluation",
                    "• Clean RTX 4050 Latency",
                ],
            },
        ]

        for st in stages:
            box = FancyBboxPatch(
                (st["x"], st["y"]),
                st["w"],
                st["h"],
                boxstyle="round,pad=0.08,rounding_size=0.15",
                facecolor=st["bg"],
                edgecolor=st["border"],
                linewidth=2.0,
            )
            ax.add_patch(box)

            hbar = FancyBboxPatch(
                (st["x"], st["y"] + st["h"] - 0.75),
                st["w"],
                0.75,
                boxstyle="round,pad=0.06,rounding_size=0.12",
                facecolor=st["border"],
                edgecolor=st["border"],
            )
            ax.add_patch(hbar)
            ax.text(
                st["x"] + st["w"] / 2.0,
                st["y"] + st["h"] - 0.38,
                f"Stage {st['num']}: {st['title']}",
                ha="center",
                va="center",
                fontsize=9.2,
                fontweight="bold",
                color="white",
            )

            y_t = st["y"] + st["h"] - 1.0
            for line in st["lines"]:
                if line.startswith("---"):
                    ax.plot([st["x"] + 0.15, st["x"] + st["w"] - 0.15], [y_t, y_t], color=st["border"], linestyle=":", linewidth=1.0)
                    y_t -= 0.18
                elif ":" in line and not line.startswith("•"):
                    ax.text(st["x"] + 0.12, y_t, line, fontsize=8.2, fontweight="bold", color="#1A237E", va="top")
                    y_t -= 0.30
                else:
                    ax.text(st["x"] + 0.12, y_t, line, fontsize=7.8, color="#212121", va="top")
                    y_t -= 0.25

        arrow_props = dict(facecolor="#37474F", edgecolor="#263238", width=2.2, headwidth=7.5, headlength=6.5)
        for i in range(len(stages) - 1):
            x1 = stages[i]["x"] + stages[i]["w"] + 0.04
            x2 = stages[i + 1]["x"] - 0.04
            ax.annotate("", xy=(x2, 3.1), xytext=(x1, 3.1), arrowprops=arrow_props)

        plt.tight_layout()
        save_figure(fig, "fig_flow", output_dir)
        # Re-render or reuse for clean alias; save_figure closes fig so generate helper once per name
    # Save clean alias identically
    with plt.rc_context({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"]}):
        fig, ax = plt.subplots(figsize=(15, 6.2), dpi=300)
        ax.set_xlim(0, 15)
        ax.set_ylim(0, 6.2)
        ax.axis("off")
        for st in stages:
            box = FancyBboxPatch((st["x"], st["y"]), st["w"], st["h"], boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=st["bg"], edgecolor=st["border"], linewidth=2.0)
            ax.add_patch(box)
            hbar = FancyBboxPatch((st["x"], st["y"] + st["h"] - 0.75), st["w"], 0.75, boxstyle="round,pad=0.06,rounding_size=0.12", facecolor=st["border"], edgecolor=st["border"])
            ax.add_patch(hbar)
            ax.text(st["x"] + st["w"] / 2.0, st["y"] + st["h"] - 0.38, f"Stage {st['num']}: {st['title']}", ha="center", va="center", fontsize=9.2, fontweight="bold", color="white")
            y_t = st["y"] + st["h"] - 1.0
            for line in st["lines"]:
                if line.startswith("---"):
                    ax.plot([st["x"] + 0.15, st["x"] + st["w"] - 0.15], [y_t, y_t], color=st["border"], linestyle=":", linewidth=1.0)
                    y_t -= 0.18
                elif ":" in line and not line.startswith("•"):
                    ax.text(st["x"] + 0.12, y_t, line, fontsize=8.2, fontweight="bold", color="#1A237E", va="top")
                    y_t -= 0.30
                else:
                    ax.text(st["x"] + 0.12, y_t, line, fontsize=7.8, color="#212121", va="top")
                    y_t -= 0.25
        for i in range(len(stages) - 1):
            ax.annotate("", xy=(stages[i + 1]["x"] - 0.04, 3.1), xytext=(stages[i]["x"] + stages[i]["w"] + 0.04, 3.1), arrowprops=arrow_props)
        plt.tight_layout()
        save_figure(fig, "fig_flow_clean", output_dir)


def generate_architecture_diagram(output_dir, meta_dir, results_dir):
    """Generates the comparative deep architecture diagram synchronized with verified test splits and hardware metrics."""
    st_data = _compute_split_stats(meta_dir)
    edge = _load_edge_df(results_dir)

    def hw_line(arch, default_txt):
        if edge is not None and arch in edge.index and "fp16_mean_ms" in edge.columns:
            r = edge.loc[arch]
            return (
                f"• {r['params_M']:.2f} M parameters | {r['gflops_320']:.2f} GFLOPs @ 320 | "
                f"Batch-1 FP16 Latency: {r['fp16_mean_ms']:.2f} ± {r['fp16_std_ms']:.2f} ms "
                f"(Peak VRAM: {r['peak_vram_mb']:.1f} MB)"
            )
        return default_txt

    lt = st_data["leaf_test_cls"]
    ut = st_data["uav_test_cls"]

    for out_name in ("fig_arch", "fig_arch_clean"):
        with plt.rc_context({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"]}):
            fig, ax = plt.subplots(figsize=(15, 8.2), dpi=300)
            ax.set_xlim(0, 15)
            ax.set_ylim(-0.2, 8.2)
            ax.axis("off")

            c_inp, c_inp_b = "#E8EAF6", "#3F51B5"
            c_cx, c_cx_b = "#E1F5FE", "#0288D1"
            c_sv, c_sv_b = "#EDE7F6", "#512DA8"
            c_mv, c_mv_b = "#E8F5E9", "#2E7D32"
            c_head, c_head_b = "#FFF3E0", "#E65100"

            inp_box = FancyBboxPatch((0.4, 2.0), 2.2, 4.4, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=c_inp, edgecolor=c_inp_b, linewidth=2.0)
            ax.add_patch(inp_box)
            ax.text(1.5, 6.0, "Input Imagery", ha="center", fontsize=11, fontweight="bold", color=c_inp_b)
            ax.text(1.5, 5.3, "Soybean Leaf / UAV", ha="center", fontsize=9.5, fontweight="bold", color="#1A237E")
            ax.text(1.5, 4.6, "Resolution:\n320 x 320 x 3", ha="center", fontsize=9, color="#37474F")
            ax.text(1.5, 3.6, "Preprocessing:\n• Short side: 364 px\n• 320x320 centre crop\n• Torchvision norm", ha="center", fontsize=8.5, color="#455A64")
            ax.text(1.5, 2.4, "(Inference Mode)", ha="center", fontsize=8, fontstyle="italic", color="#546E7A")

            # Stream 1: ConvNeXt-Tiny
            y_cx = 5.6
            ax.add_patch(FancyBboxPatch((3.4, y_cx), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=c_cx, edgecolor=c_cx_b, linewidth=2.0))
            ax.text(3.6, y_cx + 1.7, "Stream A: ConvNeXt-Tiny (Modern Pure Convolutional Backbone)", fontsize=10.5, fontweight="bold", color=c_cx_b)
            desc_cx = (
                "• Patchify stem (4x4 conv, stride 4, C=96) → 4 stages with (3, 3, 9, 3) inverted bottleneck blocks\n"
                "• 7x7 Depthwise Conv → LayerNorm → 1x1 Conv (4C) → GELU → 1x1 Conv (C) with residual skip connections\n"
                "• Preservation of translational equivariance; optimal for localized necrotic spot lesions (Rust pustules, Septoria)\n"
                + hw_line("convnext_tiny", "• 27.82 M parameters | 9.12 GFLOPs @ 320 | Batch-1 FP16 Latency: 6.30 ± 0.83 ms (Peak VRAM: 140.7 MB)")
            )
            ax.text(3.6, y_cx + 0.3, desc_cx, fontsize=8.2, color="#1A237E", va="bottom", linespacing=1.35)

            # Stream 2: Swin-Tiny
            y_sv = 3.0
            ax.add_patch(FancyBboxPatch((3.4, y_sv), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=c_sv, edgecolor=c_sv_b, linewidth=2.0))
            ax.text(3.6, y_sv + 1.7, "Stream B: Swin-Tiny (Hierarchical Shifted Window Vision Transformer)", fontsize=10.5, fontweight="bold", color=c_sv_b)
            desc_sv = (
                "• Patch partition (4x4) + Linear embedding (C=96) → 4 hierarchical stages with (2, 2, 6, 2) transformer blocks\n"
                "• Alternating Local Window Self-Attention (W-MSA) & Shifted Window Self-Attention (SW-MSA, win=7x7)\n"
                "• Cross-window information propagation with O(M²N) linear complexity; captures systemic mottling & leaf distortions\n"
                + hw_line("swin_t", "• 27.52 M parameters | 9.93 GFLOPs @ 320 | Batch-1 FP16 Latency: 18.25 ± 4.59 ms (Peak VRAM: 146.8 MB)")
            )
            ax.text(3.6, y_sv + 0.3, desc_sv, fontsize=8.2, color="#311B92", va="bottom", linespacing=1.35)

            # Stream 3: MobileViT-v2
            y_mv = 0.5
            ax.add_patch(FancyBboxPatch((3.4, y_mv), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=c_mv, edgecolor=c_mv_b, linewidth=2.0))
            ax.text(3.6, y_mv + 1.7, "Stream C: MobileViT-v2 (Lightweight Linear Separable Mobile Hybrid)", fontsize=10.5, fontweight="bold", color=c_mv_b)
            desc_mv = (
                "• 3x3 Conv stem → Inverted Residual MV2 blocks interlocked with Linear Separable MobileViT blocks\n"
                "• Replaces quadratic matrix attention with element-wise distribution modeling (O(N) linear token complexity)\n"
                "• Ultra-compact memory footprint: 2.3x lower peak VRAM (60.7 MB) & 3.1x lower FLOPs; ideal for micro-UAV payloads\n"
                + hw_line("mobilevitv2_100", "• 4.39 M parameters | 2.92 GFLOPs @ 320 | Batch-1 FP16 Latency: 11.05 ± 0.36 ms (Peak VRAM: 60.7 MB)")
            )
            ax.text(3.6, y_mv + 0.3, desc_mv, fontsize=8.2, color="#1B5E20", va="bottom", linespacing=1.35)

            # Output Heads Box (Right)
            ax.add_patch(FancyBboxPatch((12.0, 1.7), 2.6, 4.9, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=c_head, edgecolor=c_head_b, linewidth=2.0))
            ax.text(13.3, 6.2, "Task Output Heads", ha="center", fontsize=11, fontweight="bold", color=c_head_b)
            ax.text(13.3, 5.6, "Global Avg Pooling\n+ Single nn.Linear", ha="center", fontsize=9.2, fontweight="bold", color="#BF360C")
            ax.text(
                13.3,
                4.7,
                f"Foliar Task (6 Classes):\n"
                f"• Healthy Foliage ({lt.get('healthy', 41)})\n"
                f"• Mosaic Virus ({lt.get('mosaic_virus', 141)})\n"
                f"• Asian Rust ({lt.get('rust', 169)})\n"
                f"• Septoria Spot ({lt.get('septoria_brown_spot', 53)})\n"
                f"• Frog Eye Spot ({lt.get('frog_eye_leaf_spot', 34)})\n"
                f"• Pest Attack ({lt.get('pest_attack', 116)})",
                ha="center",
                fontsize=7.8,
                color="#3E2723",
            )
            ax.text(
                13.3,
                3.1,
                f"UAV Task (4 Classes):\n"
                f"• Healthy ({ut.get('healthy', 55)})\n"
                f"• Mosaic ({ut.get('mosaic_virus', 154)})\n"
                f"• Rust ({ut.get('rust', 200)})\n"
                f"• Pest ({ut.get('pest_attack', 158)})",
                ha="center",
                fontsize=7.8,
                color="#3E2723",
            )
            ax.text(13.3, 2.2, "Softmax Probabilities\n+ LSCE Loss (eps=0.1)", ha="center", fontsize=8.2, fontweight="bold", color="#BF360C")

            arrow_props = dict(facecolor="#455A64", edgecolor="#37474F", width=2.0, headwidth=6.5, headlength=6.0)
            ax.annotate("", xy=(3.3, 6.6), xytext=(2.7, 4.6), arrowprops=arrow_props)
            ax.annotate("", xy=(3.3, 4.1), xytext=(2.7, 4.1), arrowprops=arrow_props)
            ax.annotate("", xy=(3.3, 1.6), xytext=(2.7, 3.6), arrowprops=arrow_props)
            ax.annotate("", xy=(11.9, 4.6), xytext=(11.3, 6.6), arrowprops=arrow_props)
            ax.annotate("", xy=(11.9, 4.1), xytext=(11.3, 4.1), arrowprops=arrow_props)
            ax.annotate("", xy=(11.9, 3.6), xytext=(11.3, 1.6), arrowprops=arrow_props)

            plt.tight_layout()
            save_figure(fig, out_name, output_dir, pad_inches=0.18)


def generate_application_figure(output_dir, website_dir):
    """Generates the composite application interface figure."""
    website_dir = Path(website_dir)
    p1 = website_dir / "assets" / "screenshot_frogeye_recognized.png"
    p2 = website_dir / "assets" / "screenshot_heatmap_studio.png"

    if not p1.exists() or not p2.exists():
        print(f"Screenshots not found in {website_dir / 'assets'}; skipping fig_app_ui generation.")
        return

    im1 = Image.open(p1)
    im2 = Image.open(p2)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), dpi=300)
    axes[0].imshow(im1)
    axes[0].set_title("(a) Source Photo View with Real-Time Foliar Disease Diagnosis", fontsize=9.5, fontweight="bold", pad=8)
    axes[0].axis("off")

    axes[1].imshow(im2)
    axes[1].set_title("(b) Lesion Attention Map Highlighting Salient Necrotic Lesion Features", fontsize=9.5, fontweight="bold", pad=8)
    axes[1].axis("off")

    plt.tight_layout()
    save_figure(fig, "fig_app_ui", output_dir)


def generate_paper_figures(results_dir, meta_dir, figures_dir, cache_dir=None):
    """Generates figures fig01 through fig14 from saved results and metadata."""
    results_dir = Path(results_dir)
    meta_dir = Path(meta_dir)
    figures_dir = Path(figures_dir)
    pred_dir = results_dir / "predictions"
    if not (pred_dir / "preds_leaf6_convnext_tiny.npz").exists():
        pred_dir = results_dir

    if cache_dir is None:
        cache_dir = ROOT / "data" / "cache"
    else:
        cache_dir = Path(cache_dir)
    raw_dir = ROOT / "data" / "images"

    bench_all = pd.read_csv(results_dir / "benchmark_all.csv")
    leaf6 = bench_all[bench_all["tag"] == "leaf6"].set_index("arch")
    leaf4 = bench_all[bench_all["tag"] == "leaf4"].set_index("arch")
    ci = pd.read_csv(results_dir / "leaf6_bootstrap_ci.csv").set_index("arch")
    per_class = pd.read_csv(results_dir / "per_class_leaf6_all_models.csv", index_col=0)
    mcn = pd.read_csv(results_dir / "mcnemar_leaf6.csv")
    splits = pd.read_csv(meta_dir / "splits.csv")
    audit = pd.read_csv(meta_dir / "audit.csv")
    edge = _load_edge_df(results_dir)

    pred_data = {a: np.load(pred_dir / f"preds_leaf6_{a}.npz", allow_pickle=True) for a in ARCHS}
    classes = [str(c) for c in pred_data["convnext_tiny"]["classes"]]
    y_test = pred_data["convnext_tiny"]["y"]

    pred4_data = {a: np.load(pred_dir / f"preds_leaf4_{a}.npz", allow_pickle=True) for a in ARCHS}
    y4 = pred4_data["convnext_tiny"]["y"]
    ens4_acc = float((np.mean([pred4_data[a]["p"] for a in ARCHS], axis=0).argmax(1) == y4).mean() * 100)

    # ---------------- Fig 01: Dataset Composition (curated post-SHA-256 counts vs Data in Brief markers) ----------------
    count_map = {
        t: splits[splits["task"] == t]["cls"].value_counts().to_dict()
        for t in ("leaf", "uav")
    }
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), gridspec_kw={"width_ratios": [6, 4]})
    for ax, task in zip(axes, ("leaf", "uav")):
        cls_list = list(PUBLISHED_RAW[task])
        actual = [int(count_map[task].get(c, 0)) for c in cls_list]
        paper = [PUBLISHED_RAW[task][c] for c in cls_list]
        x = np.arange(len(cls_list))
        ax.bar(x, actual, width=0.62, color="#4a7ba7" if task == "leaf" else "#8aa9c1", edgecolor="black", linewidth=0.5)
        ax.scatter(x, paper, marker="_", s=180, linewidth=1.6, color="#b23a48", zorder=5, label="reported in Data in Brief")
        for xi, v in zip(x, actual):
            ax.text(xi, v + 22, str(v), ha="center", fontsize=7, color="black")
        ax.set_xticks(x)
        ax.set_xticklabels([CLS_LABEL.get(c, c.replace("_", " ").title()) for c in cls_list], rotation=30, ha="right")
        ax.set_ylabel("images")
        ax.set_title("(a) Leaf close-ups — 6 classes" if task == "leaf" else "(b) UAV frames — 4 classes", loc="left", fontsize=9)
        ax.set_ylim(0, max(max(actual), max(paper)) * 1.18)
    axes[0].legend(frameon=False, loc="upper right", handletextpad=0.2)
    save_figure(fig, "fig01_dataset_composition", figures_dir)

    # ---------------- Fig 02: Split Composition ----------------
    fig, ax = plt.subplots(figsize=(4.6, 2.6))
    leaf = splits[splits["task"] == "leaf"]
    order = ["healthy", "frog_eye_leaf_spot", "septoria_brown_spot", "pest_attack", "mosaic_virus", "rust"]
    tab = leaf.groupby(["cls", "split"]).size().unstack(fill_value=0).reindex(order).fillna(0)[["train", "val", "test"]]
    left = np.zeros(len(tab))
    split_colors = {"train": "#4a7ba7", "val": "#e9b44c", "test": "#b23a48"}
    for part in ("train", "val", "test"):
        ax.barh(np.arange(len(tab)), tab[part], left=left, color=split_colors[part], edgecolor="black", linewidth=0.4, label=part)
        left += tab[part].values
    ax.set_yticks(np.arange(len(tab)))
    ax.set_yticklabels([CLS_LABEL[c] for c in tab.index])
    ax.set_xlabel("images")
    ax.invert_yaxis()
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.grid(False)
    save_figure(fig, "fig02_split_composition", figures_dir)

    # ---------------- Fig 03: Six-Class Performance (with 95% bootstrap CI) ----------------
    fig, ax = plt.subplots(figsize=(4.4, 2.7))
    x = np.arange(2)
    w = 0.26
    for i, a in enumerate(ARCHS):
        acc = leaf6.loc[a, "accuracy"] * 100
        f1 = leaf6.loc[a, "macro_f1"] * 100
        lo, hi = ci.loc[a, "ci_lo"] * 100, ci.loc[a, "ci_hi"] * 100
        ax.bar(x + (i - 1) * w, [acc, f1], width=w, color=COLOR[a], edgecolor="black", linewidth=0.4, label=LABEL[a])
        ax.errorbar(x[1] + (i - 1) * w, f1, yerr=[[f1 - lo], [hi - f1]], fmt="none", ecolor="black", elinewidth=0.9, capsize=2.5, capthick=0.9)
        ax.text(x[0] + (i - 1) * w, acc + 0.6, f"{acc:.1f}", ha="center", fontsize=7)
        ax.text(x[1] + (i - 1) * w, hi + 1.2, f"{f1:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(["Accuracy", "Macro-F1"])
    ax.set_ylabel("score (%)")
    ax.set_ylim(55, 88)
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), columnspacing=1.0, handlelength=1.2)
    save_figure(fig, "fig03_six_class_performance", figures_dir)

    # ---------------- Fig 04 & 05: 3-Model Confusion Matrices ----------------
    def draw_conf(ax, cm, cls_names, normalize=False, title="", ylabel=None, xlabel=None):
        if normalize:
            cm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
        im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.max())
        ax.set_xticks(range(len(cls_names)))
        ax.set_yticks(range(len(cls_names)))
        ax.set_xticklabels([SHORT.get(c, c) for c in cls_names], rotation=45, ha="right", fontsize=7)
        if ylabel:
            ax.set_yticklabels([SHORT.get(c, c) for c in cls_names], fontsize=7)
            ax.set_ylabel("true label", fontsize=8)
        else:
            ax.set_yticklabels([])
        if xlabel:
            ax.set_xlabel("predicted", fontsize=8)
        ax.set_title(title, loc="left", fontsize=8.5)
        ax.grid(False)
        thr = cm.max() / 2
        for i in range(len(cls_names)):
            for j in range(len(cls_names)):
                v = cm[i, j]
                txt = f"{v:.2f}" if normalize else f"{int(v)}"
                ax.text(j, i, txt, ha="center", va="center", fontsize=6.5, color="white" if v > thr else "black")
        return im

    for norm, name in ((False, "fig04_confusion_six_class"), (True, "fig05_confusion_six_class_normalised")):
        fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7))
        fig.subplots_adjust(wspace=0.10, bottom=0.26)
        for k, (ax, a) in enumerate(zip(axes, ARCHS)):
            cm = confusion_matrix(y_test, pred_data[a]["p"].argmax(1), labels=range(len(classes)))
            im = draw_conf(ax, cm, classes, normalize=norm, ylabel=(k == 0), xlabel=True, title=f"{LABEL[a]}  (macro-F1 {leaf6.loc[a, 'macro_f1']:.3f})")
        cb = fig.colorbar(im, ax=axes, fraction=0.020, pad=0.015)
        cb.ax.tick_params(labelsize=7)
        save_figure(fig, name, figures_dir)

    # ---------------- Fig 06: Per-Class F1 ----------------
    fig, ax = plt.subplots(figsize=(7.0, 2.9))
    x_cls = np.arange(len(classes))
    w = 0.26
    for i, a in enumerate(ARCHS):
        v = per_class.loc[classes, a].values * 100
        ax.bar(x_cls + (i - 1) * w, v, width=w, color=COLOR[a], edgecolor="black", linewidth=0.4, label=LABEL[a])
    ax.set_xticks(x_cls)
    ax.set_xticklabels([CLS_LABEL[c] for c in classes], rotation=18, ha="right")
    ax.set_ylabel("F1 (%)")
    ax.set_ylim(40, 108)
    ax.set_yticks([40, 50, 60, 70, 80, 90, 100])
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.axhline(100, color="grey", linewidth=0.5, linestyle=":")
    save_figure(fig, "fig06_per_class_f1", figures_dir)

    # ---------------- Fig 07: Six vs Four Class Comparison ----------------
    fig, ax = plt.subplots(figsize=(3.9, 2.6))
    off = {"convnext_tiny": 9, "mobilevitv2_100": 0, "swin_t": -11}
    for a in ARCHS:
        v4 = leaf4.loc[a, "macro_f1"] * 100
        v6 = leaf6.loc[a, "macro_f1"] * 100
        ax.plot([0, 1], [v4, v6], marker=MARK[a], color=COLOR[a], linewidth=1.5, markersize=5, label=LABEL[a])
        ax.annotate(f"{v4:.1f}", (0, v4), xytext=(-10, off[a]), textcoords="offset points", ha="right", va="center", fontsize=7.5, color=COLOR[a])
        ax.annotate(f"{v6:.1f}", (1, v6), xytext=(10, off[a]), textcoords="offset points", ha="left", va="center", fontsize=7.5, color=COLOR[a])
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["4-class\n(septoria + frog eye dropped)", "6-class\n(all classes)"])
    ax.set_xlim(-0.45, 1.45)
    ax.set_ylabel("macro-F1 (%)")
    ax.set_ylim(70, 90)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, columnspacing=0.8, handlelength=1.2)
    save_figure(fig, "fig07_six_vs_four", figures_dir)

    # ---------------- Fig 08: 4-Class vs Published Baseline ----------------
    fig, ax = plt.subplots(figsize=(4.4, 2.6))
    names = [LABEL[a] for a in ARCHS] + ["Ensemble"]
    vals = [leaf4.loc[a, "accuracy"] * 100 for a in ARCHS] + [ens4_acc]
    cols = [COLOR[a] for a in ARCHS] + ["#6b6b6b"]
    x_pub = np.arange(len(vals))
    ax.bar(x_pub, vals, width=0.58, color=cols, edgecolor="black", linewidth=0.5)
    ax.patches[-1].set_hatch("//")
    for xi, vi in zip(x_pub, vals):
        ax.text(xi, vi + 0.25, f"{vi:.2f}", ha="center", fontsize=7.5)
    ax.axhline(PUBLISHED_FOUR, color="#b23a48", linewidth=1.1, linestyle="--")
    ax.text(-0.42, 89.7, f"{PUBLISHED_FOUR:.2f}% — Mohanty et al. 2026\n(4-class ensemble)", ha="left", va="top", fontsize=7, color="#b23a48")
    ax.set_xticks(x_pub)
    ax.set_xticklabels(names, rotation=12)
    ax.set_ylabel("accuracy (%)")
    ax.set_ylim(78, 90)
    ax.grid(axis="x", visible=False)
    save_figure(fig, "fig08_four_class_vs_published", figures_dir)

    # ---------------- Fig 09: Model-Size & FLOPs@224 Descriptor ----------------
    if edge is not None:
        fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.7))
        fig.subplots_adjust(wspace=0.30)
        for ax, col, ylabel, title in (
            (axes[0], "params_M", "parameters (M)", "(a)"),
            (axes[1], "gflops_224", "GFLOPs @ 224$^2$", "(b)"),
        ):
            vals = [edge.loc[a, col] for a in ARCHS]
            ax.bar(range(len(ARCHS)), vals, color=[COLOR[a] for a in ARCHS], edgecolor="black", linewidth=0.5, width=0.62, zorder=3)
            for i, v in enumerate(vals):
                ax.text(i, v + max(vals) * 0.02, f"{v:.2f}", ha="center", fontsize=7.5)
            ax.set_xticks(range(len(ARCHS)))
            ax.set_xticklabels([LABEL[a] for a in ARCHS], rotation=12)
            ax.set_ylabel(ylabel)
            ax.set_ylim(0, max(vals) * 1.18)
            ax.grid(axis="x", visible=False)
            ax.set_title(title, loc="left")
        save_figure(fig, "fig09_edge_cost", figures_dir)

    # ---------------- Fig 10: Training Curves ----------------
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.6), sharey=True)
    for ax_c, tag, title in ((axes[0], "leaf6", "(a) 6-class leaf"), (axes[1], "leaf4", "(b) 4-class leaf")):
        for a in ARCHS:
            hist_p = results_dir / f"{tag}_{a}_history.csv"
            if hist_p.exists():
                h = pd.read_csv(hist_p)
                val_col = "val_f1" if "val_f1" in h.columns else ("val_macro_f1" if "val_macro_f1" in h.columns else "val_acc")
                mult = 100 if h[val_col].max() <= 1.0 else 1
                ax_c.plot(h["epoch"], h[val_col] * mult, color=COLOR[a], marker=MARK[a], markersize=2.6, linewidth=1.3, label=LABEL[a])
        ax_c.set_xlabel("epoch")
        ax_c.set_title(title, loc="left")
        ax_c.set_xticks([1, 3, 5, 7, 9, 11, 13, 15])
        ax_c.set_xlim(0.5, 15.5)
        ax_c.grid(alpha=0.25)
    axes[0].set_ylabel("validation macro-F1 (%)")
    axes[0].legend(frameon=False, fontsize=7.5)
    save_figure(fig, "fig10_training_curves", figures_dir)

    # ---------------- Fig 11: McNemar Hypothesis Test Matrix ----------------
    fig, ax = plt.subplots(figsize=(4.2, 2.4))
    pairs = list(zip(mcn["A"], mcn["B"]))
    x_pairs = np.arange(len(pairs))
    w_m = 0.3
    only_a = mcn["only_A_correct"].values
    only_b = mcn["only_B_correct"].values
    ax.bar(x_pairs - w_m / 2, only_a, width=w_m, color="#4a7ba7", edgecolor="black", linewidth=0.4, label="only first model correct")
    ax.bar(x_pairs + w_m / 2, only_b, width=w_m, color="#b23a48", edgecolor="black", linewidth=0.4, label="only second model correct")
    p_col = "mcnemar_p" if "mcnemar_p" in mcn.columns else "p_exact"
    for xi, a_, b_, p_val in zip(x_pairs, only_a, only_b, mcn[p_col]):
        ax.text(xi, max(a_, b_) + 1.5, f"p = {p_val:.4f}", ha="center", fontsize=7)
    ax.set_xticks(x_pairs)
    ax.set_xticklabels([f"{LABEL[a]}\nvs {LABEL[b]}" for a, b in pairs], fontsize=7)
    ax.set_ylabel("discordant test images")
    ax.set_ylim(0, max(only_a.max(), only_b.max()) * 1.30)
    ax.legend(frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, columnspacing=1.0, handlelength=1.2)
    ax.grid(axis="x", visible=False)
    save_figure(fig, "fig11_mcnemar", figures_dir)

    # ---------------- Fig 12 & 13: Error Gallery & Class Examples ----------------
    def _resolve_img(rel_path, cache_rel):
        for p in (cache_dir / cache_rel, cache_dir / rel_path, raw_dir / rel_path):
            if p.exists():
                return p
        return None

    best = leaf6["macro_f1"].idxmax()
    y, p = y_test, pred_data[best]["p"]
    pred = p.argmax(1)
    wrong = np.flatnonzero(pred != y)
    conf = p[wrong, pred[wrong]]
    order_err = wrong[np.argsort(-conf)][:9]

    leaf_test_df = splits[(splits["task"] == "leaf") & (splits["split"] == "test")].sort_values("cache_rel")
    if len(leaf_test_df) == len(y) and _resolve_img(leaf_test_df.iloc[0]["relpath"], leaf_test_df.iloc[0]["cache_rel"]):
        test_recs = list(zip(leaf_test_df["relpath"], leaf_test_df["cache_rel"]))
        fig, axes = plt.subplots(3, 3, figsize=(6.6, 7.0))
        for ax, k in zip(axes.ravel(), order_err):
            img_p = _resolve_img(*test_recs[k])
            if img_p:
                with Image.open(img_p) as im:
                    ax.imshow(im.convert("RGB"))
            ax.set_title(
                f"true: {CLS_LABEL[classes[y[k]]]}\n"
                f"pred: {CLS_LABEL[classes[pred[k]]]}  (p = {conf[list(wrong).index(k)]:.2f})",
                fontsize=7,
            )
            ax.axis("off")
            ax.grid(False)
        fig.suptitle(f"Most confident errors — {LABEL[best]}, 6-class held-out test fold", fontsize=9, y=0.995)
        save_figure(fig, "fig12_error_gallery", figures_dir)
    else:
        print("Cache/images unavailable or count mismatch; skipping fig12_error_gallery regeneration.")

    samp = splits[(splits["task"] == "leaf") & (splits["split"] == "train")]
    if len(samp) > 0 and _resolve_img(samp.iloc[0]["relpath"], samp.iloc[0]["cache_rel"]):
        def square(im):
            im = im.convert("RGB")
            w_im, h_im = im.size
            s = min(w_im, h_im)
            return im.crop(((w_im - s) // 2, (h_im - s) // 2, (w_im - s) // 2 + s, (h_im - s) // 2 + s))

        fig, axes = plt.subplots(3, len(classes), figsize=(7.2, 4.0), gridspec_kw={"wspace": 0.03, "hspace": 0.05})
        for j, c in enumerate(classes):
            sub_c = samp[samp["cls"] == c].sort_values("cache_rel")
            recs = list(zip(sub_c["relpath"], sub_c["cache_rel"]))
            pick = [recs[i] for i in np.linspace(0, len(recs) - 1, 3).astype(int)]
            for i, pair in enumerate(pick):
                ax = axes[i, j]
                img_p = _resolve_img(*pair)
                if img_p:
                    with Image.open(img_p) as im:
                        ax.imshow(square(im))
                ax.set_xticks([])
                ax.set_yticks([])
                ax.grid(False)
                for s in ax.spines.values():
                    s.set_visible(False)
            axes[0, j].set_title(CLS_LABEL[c], fontsize=7.5, pad=3)
        save_figure(fig, "fig13_class_examples", figures_dir)
    else:
        print("Cache/images unavailable; skipping fig13_class_examples regeneration.")

    # ---------------- Fig 14: 3-Panel Native 320x320 Resource Benchmark ----------------
    if edge is not None and "fp32_mean_ms" in edge.columns:
        edge_ord = edge.reindex(ARCHS)
        fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7))
        fig.subplots_adjust(wspace=0.32, bottom=0.20)
        arch_labels = [LABEL[a] for a in edge_ord.index]
        colors = [COLOR[a] for a in edge_ord.index]
        x_idx = np.arange(len(edge_ord))

        p_vals = edge_ord["params_M"].values
        axes[0].bar(x_idx, p_vals, width=0.55, color=colors, edgecolor="black", linewidth=0.6, zorder=3)
        for xi, v in zip(x_idx, p_vals):
            axes[0].text(xi, v + max(p_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
        axes[0].set_xticks(x_idx)
        axes[0].set_xticklabels(arch_labels, rotation=15)
        axes[0].set_ylabel("Parameters (M)")
        axes[0].set_ylim(0, max(p_vals) * 1.18)
        axes[0].set_title("(a) Model Parameters", loc="left")
        axes[0].grid(axis="x", visible=False)

        f_vals = edge_ord["gflops_320"].values
        axes[1].bar(x_idx, f_vals, width=0.55, color=colors, edgecolor="black", linewidth=0.6, zorder=3)
        for xi, v in zip(x_idx, f_vals):
            axes[1].text(xi, v + max(f_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
        axes[1].set_xticks(x_idx)
        axes[1].set_xticklabels(arch_labels, rotation=15)
        axes[1].set_ylabel("GFLOPs @ 320×320")
        axes[1].set_ylim(0, max(f_vals) * 1.18)
        axes[1].set_title("(b) Computation (320×320)", loc="left")
        axes[1].grid(axis="x", visible=False)

        w_lat = 0.35
        fp32_vals = edge_ord["fp32_mean_ms"].values
        fp32_errs = edge_ord["fp32_std_ms"].values
        fp16_vals = edge_ord["fp16_mean_ms"].values
        fp16_errs = edge_ord["fp16_std_ms"].values
        axes[2].bar(x_idx - w_lat / 2, fp32_vals, width=w_lat, yerr=fp32_errs, capsize=2.5, color=colors, edgecolor="black", linewidth=0.6, label="FP32", zorder=3)
        axes[2].bar(x_idx + w_lat / 2, fp16_vals, width=w_lat, yerr=fp16_errs, capsize=2.5, color=colors, alpha=0.55, hatch="//", edgecolor="black", linewidth=0.6, label="FP16", zorder=3)
        for xi, v32, s32, v16, s16 in zip(x_idx, fp32_vals, fp32_errs, fp16_vals, fp16_errs):
            axes[2].text(xi - w_lat / 2, v32 + s32 + 0.45, f"{v32:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
            axes[2].text(xi + w_lat / 2, v16 + s16 + 0.45, f"{v16:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
        axes[2].set_xticks(x_idx)
        axes[2].set_xticklabels(arch_labels, rotation=15)
        axes[2].set_ylabel("Inference Latency (ms)")
        axes[2].set_ylim(0, max(25.5, max(max(fp32_vals + fp32_errs), max(fp16_vals + fp16_errs)) + 3.0))
        axes[2].set_title("(c) Latency (RTX 4050)", loc="left")
        axes[2].grid(axis="x", visible=False)
        axes[2].legend(frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=7.5, loc="upper left")
        save_figure(fig, "fig14_resource_320", figures_dir)


def _sync_downstream_figures(figures_dir, website_dir, results_dir):
    """Keeps website/assets/figures and runs/figures/paper aligned with paper/figures."""
    figures_dir = Path(figures_dir)
    if figures_dir.resolve() != (ROOT / "paper" / "figures").resolve():
        return
    names = [f"fig{i:02d}_" for i in range(1, 15)] + ["fig_flow_clean", "fig_arch_clean", "fig_app_ui"]
    web_figs = Path(website_dir) / "assets" / "figures"
    runs_figs = Path(results_dir) / "figures" / "paper"
    if web_figs.exists():
        for p in figures_dir.glob("*.png"):
            if any(p.stem.startswith(pref) for pref in names):
                shutil.copy2(p, web_figs / p.name)
    if runs_figs.exists():
        for p in list(figures_dir.glob("*.png")) + list(figures_dir.glob("*.pdf")):
            if any(p.stem.startswith(pref) for pref in names):
                shutil.copy2(p, runs_figs / p.name)


def run_all_plots(results_dir, meta_dir, figures_dir, website_dir, cache_dir=None):
    """Executes full plotting routine generating all publication figures."""
    setup_matplotlib()
    figures_dir = Path(figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)

    print("Generating pipeline flow and architecture vector diagrams...")
    generate_flow_diagram(figures_dir, meta_dir)
    generate_architecture_diagram(figures_dir, meta_dir, results_dir)
    generate_application_figure(figures_dir, website_dir)

    print("Generating statistical and benchmark performance figures...")
    generate_paper_figures(results_dir, meta_dir, figures_dir, cache_dir=cache_dir)
    _sync_downstream_figures(figures_dir, website_dir, results_dir)
    print("All publication figures generated successfully in:", figures_dir)


def parse_args():
    default_results = ROOT / "runs" if (ROOT / "runs").exists() else ROOT / "results"
    default_meta = ROOT / "data" / "meta" if (ROOT / "data" / "meta").exists() else ROOT / "metadata"
    default_figs = ROOT / "paper" / "figures" if (ROOT / "paper" / "figures").exists() else ROOT / "figures"
    parser = argparse.ArgumentParser(description="Generate all publication figures for soybean pathology benchmark.")
    parser.add_argument("--results-dir", default=str(default_results), help="Runs/results directory.")
    parser.add_argument("--meta-dir", default=str(default_meta), help="Metadata directory.")
    parser.add_argument("--figures-dir", default=str(default_figs), help="Figures output directory.")
    parser.add_argument("--website-dir", default=str(ROOT / "website"), help="Website directory for UI screenshots.")
    parser.add_argument("--cache-dir", default=str(ROOT / "data" / "cache"), help="Resize cache directory.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_all_plots(
        results_dir=args.results_dir,
        meta_dir=args.meta_dir,
        figures_dir=args.figures_dir,
        website_dir=args.website_dir,
        cache_dir=args.cache_dir,
    )
