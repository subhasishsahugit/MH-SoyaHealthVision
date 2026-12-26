"""Generate report-scaled (5.65 in wide, 10.5-12 pt Times New Roman fonts) PNG plots
in D:\\MHsoy2\\report_assets\\ from the exact saved artifacts in D:\\MHsoy2\\runs\\ and data\\.
Leaves D:\\MHsoy2\\paper\\figures\\ untouched.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import confusion_matrix

ROOT = Path(r"D:\MHsoy2")
RUNS = ROOT / "runs"
META = ROOT / "data" / "meta"
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "report_assets"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 11,
    "axes.labelsize": 11,
    "axes.titlesize": 11.5,
    "xtick.labelsize": 10.5,
    "ytick.labelsize": 10.5,
    "legend.fontsize": 10.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.04,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "axes.unicode_minus": False,
})

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
LABEL = {"convnext_tiny": "ConvNeXt-T", "swin_t": "Swin-T", "mobilevitv2_100": "MobileViT-v2"}
COLOR = {"convnext_tiny": "#1f5f8b", "swin_t": "#b23a48", "mobilevitv2_100": "#2a9d8f"}
MARK = {"convnext_tiny": "o", "swin_t": "s", "mobilevitv2_100": "^"}

CLS_LABEL = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic virus",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria spot",
    "frog_eye_leaf_spot": "Frog-eye spot",
    "pest_attack": "Pest attack",
}
SHORT = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria",
    "frog_eye_leaf_spot": "Frog-eye",
    "pest_attack": "Pest",
}

bench_all = pd.read_csv(RUNS / "benchmark_all.csv")
leaf6 = bench_all[bench_all.tag == "leaf6"].set_index("arch")
leaf4 = bench_all[bench_all.tag == "leaf4"].set_index("arch")
ci = pd.read_csv(RUNS / "leaf6_bootstrap_ci.csv").set_index("arch")
per_class = pd.read_csv(RUNS / "per_class_leaf6_all_models.csv", index_col=0)
mcn = pd.read_csv(RUNS / "mcnemar_leaf6.csv")
edge_p = RUNS / "edge_cost_clean.csv"
if not edge_p.exists():
    edge_p = RUNS / "edge_cost.csv"
edge = pd.read_csv(edge_p).set_index("arch")
splits = pd.read_csv(META / "splits.csv")
audit = pd.read_csv(META / "audit.csv")

PRED = {a: np.load(RUNS / f"preds_leaf6_{a}.npz", allow_pickle=True) for a in ARCHS}
CLASSES = [str(c) for c in PRED["convnext_tiny"]["classes"]]
Y6 = PRED["convnext_tiny"]["y"]

PRED4 = {a: np.load(RUNS / f"preds_leaf4_{a}.npz", allow_pickle=True) for a in ARCHS}
Y4 = PRED4["convnext_tiny"]["y"]
ENS4_ACC = float((np.mean([PRED4[a]["p"] for a in ARCHS], axis=0).argmax(1) == Y4).mean() * 100)


def save(fig, name):
    p = OUT / f"{name}.png"
    fig.savefig(p, format="png", facecolor="white")
    plt.close(fig)
    print("Saved", p.name)


def build_all():
    # 1. Dataset composition (2 rows x 1 col at 5.65 in wide -> zero tiny ticks)
    PUBLISHED = {
        "leaf": {"healthy": 204, "mosaic_virus": 707, "rust": 852, "septoria_brown_spot": 268, "frog_eye_leaf_spot": 222, "pest_attack": 582},
        "uav": {"healthy": 281, "mosaic_virus": 773, "rust": 1001, "pest_attack": 790},
    }
    COUNT = {
        t: {c: int(splits[(splits.task == t) & (splits.cls == c)].shape[0]) for c in PUBLISHED[t]}
        for t in ("leaf", "uav")
    }
    fig, axes = plt.subplots(2, 1, figsize=(5.65, 5.8))
    for ax, task in zip(axes, ("leaf", "uav")):
        classes = list(COUNT[task])
        actual = [COUNT[task][c] for c in classes]
        paper = [PUBLISHED[task][c] for c in classes]
        x = np.arange(len(classes))
        ax.bar(x, actual, width=0.56, color="#4a7ba7" if task == "leaf" else "#8aa9c1", edgecolor="black", linewidth=0.5)
        ax.scatter(x, paper, marker="_", s=260, linewidth=2.0, color="#b23a48", zorder=5, label="Reported in Data in Brief")
        for xi, v in zip(x, actual):
            ax.text(xi, v + 28, str(v), ha="center", fontsize=10.5, fontweight="bold", color="black")
        ax.set_xticks(x)
        ax.set_xticklabels([CLS_LABEL.get(c, c) for c in classes], rotation=18, ha="right", fontsize=10.5)
        ax.set_ylabel("Images", fontsize=11)
        ax.set_title("(a) Ground Foliar Subset (6 classes)" if task == "leaf" else "(b) UAV Canopy Subset (4 classes)", loc="left", fontsize=11.5, fontweight="bold")
        ax.set_ylim(0, max(max(actual), max(paper)) * 1.22)
    axes[0].legend(frameon=False, loc="upper right", fontsize=10.5)
    plt.tight_layout(h_pad=1.2)
    save(fig, "report_fig01_dataset_composition")

    # 2. Split composition
    fig, ax = plt.subplots(figsize=(5.65, 3.7))
    leaf = splits[splits.task == "leaf"]
    order = ["healthy", "frog_eye_leaf_spot", "septoria_brown_spot", "pest_attack", "mosaic_virus", "rust"]
    tab = leaf.groupby(["cls", "split"]).size().unstack(fill_value=0).reindex(order).fillna(0)[["train", "val", "test"]]
    left = np.zeros(len(tab))
    colors = {"train": "#4a7ba7", "val": "#e9b44c", "test": "#b23a48"}
    for part in ("train", "val", "test"):
        ax.barh(np.arange(len(tab)), tab[part], left=left, color=colors[part], edgecolor="black", linewidth=0.5, label=part.capitalize())
        left += tab[part].values
    for idx, tot in enumerate(left):
        ax.text(tot + 12, idx, str(int(tot)), va="center", fontsize=10.5, fontweight="bold")
    ax.set_yticks(np.arange(len(tab)))
    ax.set_yticklabels([CLS_LABEL[c] for c in tab.index], fontsize=10.8)
    ax.set_xlabel("Curated Images", fontsize=11)
    ax.set_xlim(0, 940)
    ax.invert_yaxis()
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.02), fontsize=10.8)
    ax.grid(False)
    save(fig, "report_fig02_split_composition")

    # 3. Six-class results
    fig, ax = plt.subplots(figsize=(5.30, 3.7))
    x = np.arange(2)
    w = 0.25
    for i, a in enumerate(ARCHS):
        acc = leaf6.loc[a, "accuracy"] * 100
        f1 = leaf6.loc[a, "macro_f1"] * 100
        lo, hi = ci.loc[a, "ci_lo"] * 100, ci.loc[a, "ci_hi"] * 100
        ax.bar(x + (i - 1) * w, [acc, f1], width=w, color=COLOR[a], edgecolor="black", linewidth=0.5, label=LABEL[a])
        ax.errorbar(x[1] + (i - 1) * w, f1, yerr=[[f1 - lo], [hi - f1]], fmt="none", ecolor="black", elinewidth=1.2, capsize=3.5, capthick=1.1)
        ax.text(x[0] + (i - 1) * w, acc + 0.7, f"{acc:.1f}", ha="center", fontsize=10.5, fontweight="bold")
        ax.text(x[1] + (i - 1) * w, hi + 1.1, f"{f1:.1f}", ha="center", fontsize=10.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(["Test Accuracy", "Test Macro-F1"], fontsize=11)
    ax.set_ylabel("Score (%)", fontsize=11)
    ax.set_ylim(55, 89)
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.02), columnspacing=1.0, fontsize=10.5)
    save(fig, "report_fig03_six_class_performance")

    # 4 & 5. Confusion matrices in clean 2x2 grid (top-left ConvNeXt, top-right Swin, bottom-left MobileViT, bottom-right colorbar)
    for norm, name in ((False, "report_fig04_confusion_six_class"), (True, "report_fig05_confusion_six_class_normalised")):
        fig = plt.figure(figsize=(5.65, 6.40))
        gs = GridSpec(2, 2, figure=fig, hspace=0.62, wspace=0.24)
        slots = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0])]
        cax_slot = fig.add_subplot(gs[1, 1])
        cax_slot.axis("off")

        vmax = 1.0 if norm else max(confusion_matrix(Y6, PRED[a]["p"].argmax(1), labels=range(len(CLASSES))).max() for a in ARCHS)
        for k, (ax, a) in enumerate(zip(slots, ARCHS)):
            cm = confusion_matrix(Y6, PRED[a]["p"].argmax(1), labels=range(len(CLASSES)))
            if norm:
                cm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
            im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=vmax)
            ax.set_xticks(range(len(CLASSES)))
            ax.set_yticks(range(len(CLASSES)))
            ax.set_xticklabels([SHORT[c] for c in CLASSES], rotation=35, ha="right", fontsize=10.0)
            if k in (0, 2):
                ax.set_yticklabels([SHORT[c] for c in CLASSES], fontsize=10.0)
                ax.set_ylabel("True Class", fontsize=10.5)
            else:
                ax.set_yticklabels([])
            if k >= 1:
                ax.set_xlabel("Predicted Class", fontsize=10.5)
            else:
                ax.set_xlabel("")
            ax.set_title(f"{LABEL[a]} ({leaf6.loc[a, 'macro_f1']*100:.1f}% F1)", loc="left", fontsize=10.8, fontweight="bold", pad=6)
            ax.grid(False)
            thr = vmax / 2.0
            for r in range(len(CLASSES)):
                for c_idx in range(len(CLASSES)):
                    v = cm[r, c_idx]
                    txt = f"{v:.2f}" if norm else f"{int(v)}"
                    ax.text(c_idx, r, txt, ha="center", va="center", fontsize=9.8, fontweight="bold",
                            color="white" if v > thr else "black")

        cb_ax = fig.add_axes([0.62, 0.14, 0.04, 0.28])
        cb = fig.colorbar(im, cax=cb_ax)
        cb.ax.tick_params(labelsize=10.2)
        cb.set_label("Row Recall Proportion" if norm else "Test Image Count (n=554)", fontsize=10.5)
        save(fig, name)

    # 6. Per-class F1
    fig, ax = plt.subplots(figsize=(5.65, 3.8))
    x = np.arange(len(CLASSES))
    w = 0.25
    for i, a in enumerate(ARCHS):
        v = per_class.loc[CLASSES, a].values * 100
        ax.bar(x + (i - 1) * w, v, width=w, color=COLOR[a], edgecolor="black", linewidth=0.5, label=LABEL[a])
    ax.set_xticks(x)
    ax.set_xticklabels([CLS_LABEL[c] for c in CLASSES], rotation=22, ha="right", fontsize=10.5)
    ax.set_ylabel("F1 Score (%)", fontsize=11)
    ax.set_ylim(40, 110)
    ax.set_yticks([40, 50, 60, 70, 80, 90, 100])
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.02), fontsize=10.5)
    ax.axhline(100, color="grey", linewidth=0.7, linestyle=":")
    save(fig, "report_fig06_per_class_f1")

    # 7. Six vs Four penalty
    fig, ax = plt.subplots(figsize=(5.00, 3.6))
    OFF = {"convnext_tiny": 9, "swin_t": 1, "mobilevitv2_100": -13}
    for a in ARCHS:
        v4 = leaf4.loc[a, "macro_f1"] * 100
        v6 = leaf6.loc[a, "macro_f1"] * 100
        ax.plot([0, 1], [v4, v6], marker=MARK[a], color=COLOR[a], linewidth=2.0, markersize=7, label=LABEL[a])
        ax.annotate(f"{v4:.1f}%", (0, v4), xytext=(-10, OFF[a]), textcoords="offset points", ha="right", va="center", fontsize=10.5, fontweight="bold", color=COLOR[a])
        ax.annotate(f"{v6:.1f}%", (1, v6), xytext=(10, OFF[a]), textcoords="offset points", ha="left", va="center", fontsize=10.5, fontweight="bold", color=COLOR[a])
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["4-Class\n(Spot classes dropped)", "6-Class\n(All classes retained)"], fontsize=10.8)
    ax.set_xlim(-0.48, 1.48)
    ax.set_ylabel("Macro-F1 (%)", fontsize=11)
    ax.set_ylim(68, 92)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, columnspacing=0.8, fontsize=10.5)
    save(fig, "report_fig07_six_vs_four")

    # 8. Four-class vs published
    fig, ax = plt.subplots(figsize=(5.20, 3.6))
    names = [LABEL[a] for a in ARCHS] + ["Ensemble"]
    vals = [leaf4.loc[a, "accuracy"] * 100 for a in ARCHS] + [ENS4_ACC]
    cols = [COLOR[a] for a in ARCHS] + ["#6b6b6b"]
    x = np.arange(len(vals))
    ax.bar(x, vals, width=0.54, color=cols, edgecolor="black", linewidth=0.5)
    ax.patches[-1].set_hatch("//")
    for xi, vi in zip(x, vals):
        ax.text(xi, vi + 0.35, f"{vi:.2f}%", ha="center", fontsize=10.5, fontweight="bold")
    ax.axhline(87.08, color="#b23a48", linewidth=1.4, linestyle="--")
    ax.text(-0.40, 89.8, "87.08% — Mohanty et al. (2026) 4-Class Ensemble", ha="left", va="top", fontsize=10.5, fontweight="bold", color="#b23a48")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=10, fontsize=10.5)
    ax.set_ylabel("Accuracy (%)", fontsize=11)
    ax.set_ylim(78, 90.5)
    ax.grid(axis="x", visible=False)
    save(fig, "report_fig08_four_class_vs_published")

    # 9. Edge cost (Params & GFLOPs @ 224)
    fig, axes = plt.subplots(1, 2, figsize=(5.65, 3.5))
    fig.subplots_adjust(wspace=0.35)
    for ax, col, ylabel, title in ((axes[0], "params_M", "Parameters (M)", "(a) Model Size"), (axes[1], "gflops_224", "GFLOPs @ 224x224", "(b) GFLOPs")):
        vals = [edge.loc[a, col] for a in ARCHS]
        ax.bar(range(len(ARCHS)), vals, color=[COLOR[a] for a in ARCHS], edgecolor="black", linewidth=0.5, width=0.58, zorder=3)
        for i, v in enumerate(vals):
            ax.text(i, v + max(vals) * 0.03, f"{v:.2f}", ha="center", fontsize=10.5, fontweight="bold")
        ax.set_xticks(range(len(ARCHS)))
        ax.set_xticklabels([LABEL[a] for a in ARCHS], rotation=18, ha="right", fontsize=10.2)
        ax.set_ylabel(ylabel, fontsize=10.8)
        ax.set_ylim(0, max(vals) * 1.22)
        ax.grid(axis="x", visible=False)
        ax.set_title(title, loc="left", fontsize=11.0, fontweight="bold")
    save(fig, "report_fig09_edge_cost")

    # 10. Training curves (2x1 stacked for clean 11pt labels)
    fig, axes = plt.subplots(2, 1, figsize=(5.65, 5.4), sharex=True)
    for ax, tag, title in ((axes[0], "leaf6", "(a) 6-Class Foliar Validation Macro-F1"), (axes[1], "leaf4", "(b) 4-Class Foliar Validation Macro-F1")):
        for a in ARCHS:
            h = pd.read_csv(RUNS / f"{tag}_{a}_history.csv")
            val_col = "val_f1" if "val_f1" in h.columns else ("val_macro_f1" if "val_macro_f1" in h.columns else "val_acc")
            mult = 100 if h[val_col].max() <= 1.0 else 1
            ax.plot(h.epoch, h[val_col] * mult, color=COLOR[a], marker=MARK[a], markersize=4.5, linewidth=1.8, label=LABEL[a])
        ax.set_ylabel("Val Macro-F1 (%)", fontsize=10.8)
        ax.set_title(title, loc="left", fontsize=11.2, fontweight="bold")
        ax.set_xticks([1, 3, 5, 7, 9, 11, 13, 15])
        ax.set_xlim(0.5, 15.5)
        ax.grid(alpha=0.25)
    axes[1].set_xlabel("Training Epoch", fontsize=11)
    axes[0].legend(frameon=False, ncol=3, loc="lower right", fontsize=10.5)
    plt.tight_layout(h_pad=1.0)
    save(fig, "report_fig10_training_curves")

    # 11. McNemar
    fig, ax = plt.subplots(figsize=(5.30, 3.6))
    pairs = list(zip(mcn.A, mcn.B))
    x = np.arange(len(pairs))
    w = 0.30
    only_a = mcn.only_A_correct.values
    only_b = mcn.only_B_correct.values
    ax.bar(x - w / 2, only_a, width=w, color="#4a7ba7", edgecolor="black", linewidth=0.5, label="Only First Model Correct")
    ax.bar(x + w / 2, only_b, width=w, color="#b23a48", edgecolor="black", linewidth=0.5, label="Only Second Model Correct")
    for xi, a_, b_, p in zip(x, only_a, only_b, mcn.mcnemar_p):
        ax.text(xi, max(a_, b_) + 2.0, f"p = {p:.4f}", ha="center", fontsize=10.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{LABEL[a]}\nvs {LABEL[b]}" for a, b in pairs], fontsize=10.5)
    ax.set_ylabel("Discordant Test Images", fontsize=11)
    ax.set_ylim(0, max(only_a.max(), only_b.max()) * 1.32)
    ax.legend(frameon=False, fontsize=10.3, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, columnspacing=1.0)
    ax.grid(axis="x", visible=False)
    save(fig, "report_fig11_mcnemar")

    # 12. Error gallery (3x3 at 5.65x6.4 in with 10.5 pt labels)
    best = leaf6.macro_f1.idxmax()
    y, p = Y6, PRED[best]["p"]
    pred = p.argmax(1)
    wrong = np.flatnonzero(pred != y)
    conf = p[wrong, pred[wrong]]
    err_order = wrong[np.argsort(-conf)][:9]
    sp = pd.read_csv(META / "splits.csv")
    fold_of = dict(zip(sp[sp.task == "leaf"].cache_rel, sp[sp.task == "leaf"].fold))
    leaf_all = audit[(audit.task == "leaf") & audit.ok].copy()
    leaf_all["fold"] = leaf_all.cache_rel.map(fold_of)
    test_rel = sorted(leaf_all.loc[leaf_all.fold == 0, "cache_rel"].tolist())

    fig, axes = plt.subplots(3, 3, figsize=(5.65, 7.35))
    for ax, k in zip(axes.ravel(), err_order):
        with Image.open(CACHE / test_rel[k]) as im:
            w_im, h_im = im.size
            s_im = min(w_im, h_im)
            sq = im.convert("RGB").crop(((w_im - s_im) // 2, (h_im - s_im) // 2, (w_im - s_im) // 2 + s_im, (h_im - s_im) // 2 + s_im))
            ax.imshow(sq)
        ax.set_title(f"True: {SHORT[CLASSES[y[k]]]}\nPred: {SHORT[CLASSES[pred[k]]]} ({conf[list(wrong).index(k)]:.2f})", fontsize=10.0, fontweight="bold", pad=4)
        ax.axis("off")
    fig.suptitle("Highest-Confidence Errors — ConvNeXt-Tiny (6-Class Test)", fontsize=11.5, fontweight="bold", y=0.995)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.88, hspace=0.42, wspace=0.08)
    save(fig, "report_fig12_error_gallery")

    # 13. Class examples: 2 columns x 3 rows of paired class strips so class labels print cleanly at 11 pt!
    samp = splits[(splits.task == "leaf") & (splits.split == "train")]

    def square(im):
        im = im.convert("RGB")
        w, h = im.size
        s = min(w, h)
        return im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))

    fig, axes = plt.subplots(3, 4, figsize=(5.65, 4.95), gridspec_kw={"wspace": 0.06, "hspace": 0.34})
    for idx, c in enumerate(CLASSES):
        row = idx // 2
        col_base = (idx % 2) * 2
        files = sorted(samp.loc[samp.cls == c, "cache_rel"].tolist())
        pick = [files[int(round(pos * (len(files) - 1)))] for pos in (0.2, 0.75)]
        for j, rel in enumerate(pick):
            ax = axes[row, col_base + j]
            with Image.open(CACHE / rel) as im:
                ax.imshow(square(im))
            ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
            for s_sp in ax.spines.values():
                s_sp.set_visible(False)
        # Centered class label spanning the pair of images
        cx = 0.25 if (idx % 2 == 0) else 0.75
        cy = 0.97 - row * 0.335
        fig.text(cx, cy, CLS_LABEL[c], ha="center", va="top", fontsize=11.2, fontweight="bold", color="#0F2C4C")
    plt.subplots_adjust(top=0.92, bottom=0.02, left=0.02, right=0.98)
    save(fig, "report_fig13_class_examples")

    # 14. Native 320px profiling (2x2 layout so latency isn't squished: top params & FLOPs, bottom full-width latency)
    if "fp32_mean_ms" in edge.columns:
        edge_ord = edge.reindex(ARCHS)
        fig = plt.figure(figsize=(5.65, 5.75))
        gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.15], hspace=0.45, wspace=0.35)
        ax0 = fig.add_subplot(gs[0, 0])
        ax1 = fig.add_subplot(gs[0, 1])
        ax2 = fig.add_subplot(gs[1, :])

        x_e = np.arange(len(edge_ord))
        cols_e = [COLOR[a] for a in edge_ord.index]
        names_e = [LABEL[a] for a in edge_ord.index]

        p_vals = edge_ord["params_M"].values
        ax0.bar(x_e, p_vals, width=0.55, color=cols_e, edgecolor="black", linewidth=0.6, zorder=3)
        for xi, v in zip(x_e, p_vals):
            ax0.text(xi, v + max(p_vals) * 0.03, f"{v:.2f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
        ax0.set_xticks(x_e); ax0.set_xticklabels(names_e, rotation=16, ha="right", fontsize=10.2)
        ax0.set_ylabel("Parameters (M)", fontsize=10.8); ax0.set_ylim(0, max(p_vals) * 1.24)
        ax0.set_title("(a) Model Size", loc="left", fontsize=11.0, fontweight="bold"); ax0.grid(axis="x", visible=False)

        f_vals = edge_ord["gflops_320"].values
        ax1.bar(x_e, f_vals, width=0.55, color=cols_e, edgecolor="black", linewidth=0.6, zorder=3)
        for xi, v in zip(x_e, f_vals):
            ax1.text(xi, v + max(f_vals) * 0.03, f"{v:.2f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
        ax1.set_xticks(x_e); ax1.set_xticklabels(names_e, rotation=16, ha="right", fontsize=10.2)
        ax1.set_ylabel("GFLOPs @ 320x320", fontsize=10.8); ax1.set_ylim(0, max(f_vals) * 1.24)
        ax1.set_title("(b) Compute Cost", loc="left", fontsize=11.0, fontweight="bold"); ax1.grid(axis="x", visible=False)

        w_l = 0.34
        fp32_v, fp32_s = edge_ord["fp32_mean_ms"].values, edge_ord["fp32_std_ms"].values
        fp16_v, fp16_s = edge_ord["fp16_mean_ms"].values, edge_ord["fp16_std_ms"].values
        ax2.bar(x_e - w_l / 2, fp32_v, width=w_l, yerr=fp32_s, capsize=3.5, color=cols_e, edgecolor="black", linewidth=0.6, label="FP32 (Full Precision)", zorder=3)
        ax2.bar(x_e + w_l / 2, fp16_v, width=w_l, yerr=fp16_s, capsize=3.5, color=cols_e, alpha=0.55, hatch="//", edgecolor="black", linewidth=0.6, label="FP16 (Mixed Precision)", zorder=3)
        for xi, v32, s32, v16, s16 in zip(x_e, fp32_v, fp32_s, fp16_v, fp16_s):
            ax2.text(xi - w_l / 2, v32 + s32 + 0.5, f"{v32:.1f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
            ax2.text(xi + w_l / 2, v16 + s16 + 0.5, f"{v16:.1f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
        ax2.set_xticks(x_e); ax2.set_xticklabels(names_e, fontsize=10.8)
        ax2.set_ylabel("Batch-1 Latency (ms)", fontsize=10.8); ax2.set_ylim(0, 26.5)
        ax2.set_title("(c) Batch-1 RTX 4050 Inference Latency @ 320x320", loc="left", fontsize=11.0, fontweight="bold")
        ax2.grid(axis="x", visible=False)
        ax2.legend(frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=10.5, loc="upper left")
        save(fig, "report_fig14_resource_320")

    # 15. Stacked vertical Web UI pair at 5.65 in wide so headers print at 11.5 pt!
    p1 = ROOT / "website" / "assets" / "screenshot_frogeye_recognized.png"
    p2 = ROOT / "website" / "assets" / "screenshot_heatmap_studio.png"
    if p1.exists() and p2.exists():
        im1 = Image.open(p1)
        im2 = Image.open(p2)
        fig, axes = plt.subplots(2, 1, figsize=(5.65, 7.2))
        axes[0].imshow(im1)
        axes[0].set_title("(a) Live Source Photo Diagnosis View (ConvNeXt-Tiny)", fontsize=11.2, fontweight="bold", pad=6)
        axes[0].axis("off")
        axes[1].imshow(im2)
        axes[1].set_title("(b) Lesion Attention Map Highlighting Cercospora Spots", fontsize=11.2, fontweight="bold", pad=6)
        axes[1].axis("off")
        plt.tight_layout(h_pad=1.0)
        save(fig, "report_fig_app_ui")


if __name__ == "__main__":
    build_all()
