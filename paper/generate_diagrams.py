"""
Generate publication-quality vector PDF diagrams matching reviewer overhaul requirements:
1. paper/figures/fig_flow_clean.pdf
2. paper/figures/fig_arch_clean.pdf
3. paper/figures/fig_app_ui.pdf
"""
import os
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT_DIR, "paper", "figures")
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams['font.sans-serif'] = 'Arial'
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['mathtext.fontset'] = 'dejavusans'

# ==============================================================================
# 1. FLOW DIAGRAM (fig_flow_clean.pdf)
# ==============================================================================
def create_flow_diagram():
    fig, ax = plt.subplots(figsize=(15, 6.2), dpi=300)
    ax.set_xlim(0, 15)
    ax.set_ylim(0, 6.2)
    ax.axis('off')

    stages = [
        {
            "num": "1",
            "title": "Raw Data & Reconciliation",
            "bg": "#E3F2FD", "border": "#1565C0",
            "x": 0.3, "y": 0.6, "w": 2.6, "h": 5.0,
            "lines": [
                "MH-SoyaHealthVision V1",
                "• 2,782 Leaf Images",
                "• 2,842 UAV Frames",
                "-----------------------",
                "Inventory Reconciliation:",
                "• Frog Eye: 169 vs 222 desc.",
                "  (53 image shortfall)",
                "• UAV: 3 frame shortfall",
                "• Total Raw: 5,624 images"
            ]
        },
        {
            "num": "2",
            "title": "SHA-256 & dHash Audit",
            "bg": "#E8F5E9", "border": "#2E7D32",
            "x": 3.3, "y": 0.6, "w": 2.6, "h": 5.0,
            "lines": [
                "Byte-Exact Deduplication:",
                "• 20 Exact Clones Purged",
                "  (13 Leaf + 7 UAV)",
                "• 2,769 Curated Leaf",
                "• 2,835 Curated UAV",
                "-----------------------",
                "dHash Audit (dist <= 4):",
                "• Leaf: 0 Near Dup Clusters",
                "• UAV: 71 Flight Clusters",
                "  (192 Contaminated Frames)"
            ]
        },
        {
            "num": "3",
            "title": "Group-Stratified Split",
            "bg": "#FFF3E0", "border": "#E65100",
            "x": 6.3, "y": 0.6, "w": 2.6, "h": 5.0,
            "lines": [
                "Disjoint 5-Fold Partition:",
                "• Deterministic Frozen Split",
                "• Zero Cross Fold Leakage",
                "-----------------------",
                "Split Allocations (60/20/20):",
                "• Training: 1,661 Leaf / 1,701 UAV",
                "• Validation: 554 Leaf / 567 UAV",
                "  (Checkpoint Selection)",
                "• Held Out Test: 554 Leaf / 567 UAV",
                "  (Strict Single Evaluation)"
            ]
        },
        {
            "num": "4",
            "title": "Two-Phase Training",
            "bg": "#F3E5F5", "border": "#7B1FA2",
            "x": 9.3, "y": 0.6, "w": 2.6, "h": 5.0,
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
                "• 13 Unfrozen Cosine Epochs"
            ]
        },
        {
            "num": "5",
            "title": "Held-Out Evaluation",
            "bg": "#E0F2F1", "border": "#00695C",
            "x": 12.3, "y": 0.6, "w": 2.6, "h": 5.0,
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
                "• Clean RTX 4050 Latency"
            ]
        }
    ]

    for st in stages:
        box = FancyBboxPatch((st["x"], st["y"]), st["w"], st["h"],
                             boxstyle="round,pad=0.08,rounding_size=0.15",
                             facecolor=st["bg"], edgecolor=st["border"], linewidth=2.0)
        ax.add_patch(box)

        # Header bar
        hbar = FancyBboxPatch((st["x"], st["y"] + st["h"] - 0.75), st["w"], 0.75,
                              boxstyle="round,pad=0.06,rounding_size=0.12",
                              facecolor=st["border"], edgecolor=st["border"])
        ax.add_patch(hbar)
        header_text = f"Stage {st['num']}: {st['title']}"
        ax.text(st["x"] + st["w"] / 2.0, st["y"] + st["h"] - 0.38, header_text,
                ha='center', va='center', fontsize=9.2, fontweight='bold', color='white')

        y_t = st["y"] + st["h"] - 1.0
        for line in st["lines"]:
            if line.startswith("---"):
                ax.plot([st["x"] + 0.15, st["x"] + st["w"] - 0.15], [y_t, y_t],
                        color=st["border"], linestyle=':', linewidth=1.0)
                y_t -= 0.18
            elif ":" in line and not line.startswith("•"):
                ax.text(st["x"] + 0.12, y_t, line, fontsize=8.2, fontweight='bold',
                        color='#1A237E', va='top')
                y_t -= 0.30
            else:
                ax.text(st["x"] + 0.12, y_t, line, fontsize=7.8,
                        color='#212121', va='top')
                y_t -= 0.25

    # Connecting arrows
    arrow_props = dict(facecolor='#37474F', edgecolor='#263238', width=2.2, headwidth=7.5, headlength=6.5)
    for i in range(len(stages) - 1):
        x1 = stages[i]["x"] + stages[i]["w"] + 0.04
        x2 = stages[i+1]["x"] - 0.04
        y_mid = 3.1
        ax.annotate('', xy=(x2, y_mid), xytext=(x1, y_mid), arrowprops=arrow_props)

    plt.tight_layout()
    pdf_p = os.path.join(OUT_DIR, "fig_flow_clean.pdf")
    png_p = os.path.join(OUT_DIR, "fig_flow_clean.png")
    plt.savefig(pdf_p, bbox_inches='tight', dpi=300)
    plt.savefig(png_p, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Created: {pdf_p}")

# ==============================================================================
# 2. ARCHITECTURE DIAGRAM (fig_arch_clean.pdf)
# ==============================================================================
def create_architecture_diagram():
    fig, ax = plt.subplots(figsize=(15, 8.2), dpi=300)
    ax.set_xlim(0, 15)
    ax.set_ylim(-0.2, 8.2)
    ax.axis('off')

    c_inp = '#E8EAF6'
    c_inp_b = '#3F51B5'
    c_cx = '#E1F5FE'
    c_cx_b = '#0288D1'
    c_sv = '#EDE7F6'
    c_sv_b = '#512DA8'
    c_mv = '#E8F5E9'
    c_mv_b = '#2E7D32'
    c_head = '#FFF3E0'
    c_head_b = '#E65100'

    # Input Box (Left)
    inp_box = FancyBboxPatch((0.4, 2.0), 2.2, 4.4, boxstyle="round,pad=0.08,rounding_size=0.15",
                             facecolor=c_inp, edgecolor=c_inp_b, linewidth=2.0)
    ax.add_patch(inp_box)
    ax.text(1.5, 6.0, "Input Imagery", ha='center', fontsize=11, fontweight='bold', color=c_inp_b)
    ax.text(1.5, 5.3, "Soybean Leaf / UAV", ha='center', fontsize=9.5, fontweight='bold', color='#1A237E')
    ax.text(1.5, 4.6, "Resolution:\n320 x 320 x 3", ha='center', fontsize=9, color='#37474F')
    ax.text(1.5, 3.6, "Preprocessing:\n• Short side: 364 px\n• 320x320 centre crop\n• Torchvision norm",
            ha='center', fontsize=8.5, color='#455A64')
    ax.text(1.5, 2.4, "(Inference Mode)", ha='center', fontsize=8, fontstyle='italic', color='#546E7A')

    # Stream 1: ConvNeXt-Tiny (Top)
    y_cx = 5.6
    b_cx = FancyBboxPatch((3.4, y_cx), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15",
                          facecolor=c_cx, edgecolor=c_cx_b, linewidth=2.0)
    ax.add_patch(b_cx)
    ax.text(3.6, y_cx + 1.7, "Stream A: ConvNeXt-Tiny (Modern Pure Convolutional Backbone)",
            fontsize=10.5, fontweight='bold', color=c_cx_b)
    desc_cx = (
        "• Patchify stem (4x4 conv, stride 4, C=96) → 4 stages with (3, 3, 9, 3) inverted bottleneck blocks\n"
        "• 7x7 Depthwise Conv → LayerNorm → 1x1 Conv (4C) → GELU → 1x1 Conv (C) with residual skip connections\n"
        "• Preservation of translational equivariance; optimal for localized necrotic spot lesions (Rust pustules, Septoria)\n"
        "• 27.82 M parameters | 9.12 GFLOPs @ 320 | Batch-1 FP16 Latency: 6.30 ± 0.83 ms (Peak VRAM: 140.7 MB)"
    )
    ax.text(3.6, y_cx + 0.3, desc_cx, fontsize=8.2, color='#1A237E', va='bottom', linespacing=1.35)

    # Stream 2: Swin-Tiny (Middle)
    y_sv = 3.0
    b_sv = FancyBboxPatch((3.4, y_sv), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15",
                          facecolor=c_sv, edgecolor=c_sv_b, linewidth=2.0)
    ax.add_patch(b_sv)
    ax.text(3.6, y_sv + 1.7, "Stream B: Swin-Tiny (Hierarchical Shifted Window Vision Transformer)",
            fontsize=10.5, fontweight='bold', color=c_sv_b)
    desc_sv = (
        "• Patch partition (4x4) + Linear embedding (C=96) → 4 hierarchical stages with (2, 2, 6, 2) transformer blocks\n"
        "• Alternating Local Window Self-Attention (W-MSA) & Shifted Window Self-Attention (SW-MSA, win=7x7)\n"
        "• Cross-window information propagation with O(M²N) linear complexity; captures systemic mottling & leaf distortions\n"
        "• 27.52 M parameters | 9.93 GFLOPs @ 320 | Batch-1 FP16 Latency: 18.25 ± 4.59 ms (Peak VRAM: 146.8 MB)"
    )
    ax.text(3.6, y_sv + 0.3, desc_sv, fontsize=8.2, color='#311B92', va='bottom', linespacing=1.35)

    # Stream 3: MobileViT-v2 (Bottom)
    y_mv = 0.5
    b_mv = FancyBboxPatch((3.4, y_mv), 7.8, 2.1, boxstyle="round,pad=0.08,rounding_size=0.15",
                          facecolor=c_mv, edgecolor=c_mv_b, linewidth=2.0)
    ax.add_patch(b_mv)
    ax.text(3.6, y_mv + 1.7, "Stream C: MobileViT-v2 (Lightweight Linear Separable Mobile Hybrid)",
            fontsize=10.5, fontweight='bold', color=c_mv_b)
    desc_mv = (
        "• 3x3 Conv stem → Inverted Residual MV2 blocks interlocked with Linear Separable MobileViT blocks\n"
        "• Replaces quadratic matrix attention with element-wise distribution modeling (O(N) linear token complexity)\n"
        "• Ultra-compact memory footprint: 2.3x lower peak VRAM (60.7 MB) & 3.1x lower FLOPs; ideal for micro-UAV payloads\n"
        "• 4.39 M parameters | 2.92 GFLOPs @ 320 | Batch-1 FP16 Latency: 11.05 ± 0.36 ms (Peak VRAM: 60.7 MB)"
    )
    ax.text(3.6, y_mv + 0.3, desc_mv, fontsize=8.2, color='#1B5E20', va='bottom', linespacing=1.35)

    # Output Heads Box (Right)
    head_box = FancyBboxPatch((12.0, 1.7), 2.6, 4.9, boxstyle="round,pad=0.08,rounding_size=0.15",
                              facecolor=c_head, edgecolor=c_head_b, linewidth=2.0)
    ax.add_patch(head_box)
    ax.text(13.3, 6.2, "Task Output Heads", ha='center', fontsize=11, fontweight='bold', color=c_head_b)
    ax.text(13.3, 5.6, "Global Avg Pooling\n+ Single nn.Linear", ha='center', fontsize=9.2, fontweight='bold', color='#BF360C')
    ax.text(13.3, 4.7, "Foliar Task (6 Classes):\n• Healthy Foliage (41)\n• Mosaic Virus (141)\n• Asian Rust (169)\n• Septoria Spot (53)\n• Frog Eye Spot (34)\n• Pest Attack (116)",
            ha='center', fontsize=7.8, color='#3E2723')
    ax.text(13.3, 3.1, "UAV Task (4 Classes):\n• Healthy (55)\n• Mosaic (154)\n• Rust (200)\n• Pest (158)",
            ha='center', fontsize=7.8, color='#3E2723')
    ax.text(13.3, 2.2, "Softmax Probabilities\n+ LSCE Loss (eps=0.1)", ha='center', fontsize=8.2, fontweight='bold', color='#BF360C')

    # Arrows
    arrow_props = dict(facecolor='#455A64', edgecolor='#37474F', width=2.0, headwidth=6.5, headlength=6.0)
    ax.annotate('', xy=(3.3, 6.6), xytext=(2.7, 4.6), arrowprops=arrow_props)
    ax.annotate('', xy=(3.3, 4.1), xytext=(2.7, 4.1), arrowprops=arrow_props)
    ax.annotate('', xy=(3.3, 1.6), xytext=(2.7, 3.6), arrowprops=arrow_props)

    ax.annotate('', xy=(11.9, 4.6), xytext=(11.3, 6.6), arrowprops=arrow_props)
    ax.annotate('', xy=(11.9, 4.1), xytext=(11.3, 4.1), arrowprops=arrow_props)
    ax.annotate('', xy=(11.9, 3.6), xytext=(11.3, 1.6), arrowprops=arrow_props)

    plt.tight_layout()
    pdf_p = os.path.join(OUT_DIR, "fig_arch_clean.pdf")
    png_p = os.path.join(OUT_DIR, "fig_arch_clean.png")
    plt.savefig(pdf_p, bbox_inches='tight', pad_inches=0.18, dpi=300)
    plt.savefig(png_p, bbox_inches='tight', pad_inches=0.18, dpi=300)
    plt.close()
    print(f"Created: {pdf_p}")

# ==============================================================================
# 3. APPLICATION SCREENSHOTS (fig_app_ui.pdf)
# ==============================================================================
def create_application_figure():
    p1 = os.path.join(ROOT_DIR, "website", "assets", "screenshot_frogeye_recognized.png")
    p2 = os.path.join(ROOT_DIR, "website", "assets", "screenshot_heatmap_studio.png")

    if not os.path.exists(p1) or not os.path.exists(p2):
        print("Application screenshots not found, skipping composite.")
        return

    im1 = Image.open(p1)
    im2 = Image.open(p2)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), dpi=300)

    axes[0].imshow(im1)
    axes[0].set_title("(a) Source Photo View with Real-Time Foliar Disease Diagnosis",
                      fontsize=9.5, fontweight='bold', pad=8)
    axes[0].axis('off')

    axes[1].imshow(im2)
    axes[1].set_title("(b) Lesion Attention Map Highlighting Salient Necrotic Lesion Features",
                      fontsize=9.5, fontweight='bold', pad=8)
    axes[1].axis('off')

    plt.tight_layout()
    pdf_p = os.path.join(OUT_DIR, "fig_app_ui.pdf")
    png_p = os.path.join(OUT_DIR, "fig_app_ui.png")
    plt.savefig(pdf_p, bbox_inches='tight', dpi=300)
    plt.savefig(png_p, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Created: {pdf_p}")

if __name__ == "__main__":
    create_flow_diagram()
    create_architecture_diagram()
    create_application_figure()
    print("Clean overhaul diagrams generated successfully.")
