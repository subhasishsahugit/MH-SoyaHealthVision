r"""Build publication figures for the MH-SoyaHealthVision 6-class leaf benchmark.

Every figure is generated from the saved artifacts in D:\MHsoy2\runs (no retraining, no
recomputation of a different run). Output: D:\MHsoy2\paper\figures\ as both 300 dpi PNG
(for Word/Google Docs) and vector PDF (for LaTeX).

Usage: python make_paper_figures.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
META = ROOT / "data" / "meta"
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "paper" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- style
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

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
LABEL = {"convnext_tiny": "ConvNeXt-T", "swin_t": "Swin-T", "mobilevitv2_100": "MobileViT-v2"}
COLOR = {"convnext_tiny": "#1f5f8b", "swin_t": "#b23a48", "mobilevitv2_100": "#2a9d8f"}
MARK = {"convnext_tiny": "o", "swin_t": "s", "mobilevitv2_100": "^"}

CLS_LABEL = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic virus",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria brown spot",
    "frog_eye_leaf_spot": "Frog eye leaf spot",
    "pest_attack": "Pest attack",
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

# Four-class predictions and the probability-average ensemble (the matched
# comparison with the published four-class ensemble).
PRED4 = {a: np.load(RUNS / f"preds_leaf4_{a}.npz", allow_pickle=True) for a in ARCHS}
Y4 = PRED4["convnext_tiny"]["y"]
ENS4_ACC = float((np.mean([PRED4[a]["p"] for a in ARCHS], axis=0).argmax(1) == Y4).mean() * 100)


def save(fig, name, note=""):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", format=ext)
    plt.close(fig)
    print(f"  {name}.png / .pdf   {note}")


print("building figures ->", OUT)

# ---------------------------------------------------------------- 1 composition
PUBLISHED = {"leaf": {"healthy": 204, "mosaic_virus": 707, "rust": 852,
                      "septoria_brown_spot": 268, "frog_eye_leaf_spot": 222,
                      "pest_attack": 582},
             "uav": {"healthy": 281, "mosaic_virus": 773, "rust": 1001, "pest_attack": 790}}

COUNT = {
    t: {
        c: int(splits[(splits.task == t) & (splits.cls == c)].shape[0])
        for c in PUBLISHED[t]
    }
    for t in ("leaf", "uav")
}

fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), gridspec_kw={"width_ratios": [6, 4]})
for ax, task in zip(axes, ("leaf", "uav")):
    classes = list(COUNT[task])
    actual = [COUNT[task][c] for c in classes]
    paper = [PUBLISHED[task][c] for c in classes]
    x = np.arange(len(classes))
    ax.bar(x, actual, width=0.62, color="#4a7ba7" if task == "leaf" else "#8aa9c1",
           edgecolor="black", linewidth=0.5)
    ax.scatter(x, paper, marker="_", s=180, linewidth=1.6, color="#b23a48", zorder=5,
               label="reported in Data in Brief")
    for xi, v in zip(x, actual):
        ax.text(xi, v + 22, str(v), ha="center", fontsize=7, color="black")
    ax.set_xticks(x)
    ax.set_xticklabels([CLS_LABEL.get(c, c.replace("_", " ").title()) for c in classes],
                       rotation=30, ha="right")
    ax.set_ylabel("images")
    ax.set_title(("(a) Leaf close-ups — 6 classes" if task == "leaf"
                  else "(b) UAV frames — 4 classes"), loc="left", fontsize=9)
    ax.set_ylim(0, max(max(actual), max(paper)) * 1.18)
axes[0].legend(frameon=False, loc="upper right", handletextpad=0.2)
save(fig, "fig01_dataset_composition",
     f"leaf {sum(COUNT['leaf'].values())} / uav {sum(COUNT['uav'].values())} images")

# ---------------------------------------------------------------- 2 split composition
fig, ax = plt.subplots(figsize=(4.6, 2.6))
leaf = splits[splits.task == "leaf"]
order = ["healthy", "frog_eye_leaf_spot", "septoria_brown_spot", "pest_attack",
         "mosaic_virus", "rust"]
tab = (leaf.groupby(["cls", "split"]).size().unstack(fill_value=0)
       .reindex(order).fillna(0)[["train", "val", "test"]])
left = np.zeros(len(tab))
colors = {"train": "#4a7ba7", "val": "#e9b44c", "test": "#b23a48"}
for part in ("train", "val", "test"):
    ax.barh(np.arange(len(tab)), tab[part], left=left, color=colors[part],
            edgecolor="black", linewidth=0.4, label=part)
    left += tab[part].values
ax.set_yticks(np.arange(len(tab)))
ax.set_yticklabels([CLS_LABEL[c] for c in tab.index])
ax.set_xlabel("images")
ax.invert_yaxis()
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
ax.grid(False)
save(fig, "fig02_split_composition",
     f"train {int(tab.train.sum())}, val {int(tab.val.sum())}, test {int(tab.test.sum())}")

# ---------------------------------------------------------------- 3 six-class results
fig, ax = plt.subplots(figsize=(4.4, 2.7))
x = np.arange(2)
w = 0.26
for i, a in enumerate(ARCHS):
    acc = leaf6.loc[a, "accuracy"] * 100
    f1 = leaf6.loc[a, "macro_f1"] * 100
    lo, hi = ci.loc[a, "ci_lo"] * 100, ci.loc[a, "ci_hi"] * 100
    ax.bar(x + (i - 1) * w, [acc, f1], width=w, color=COLOR[a], edgecolor="black",
           linewidth=0.4, label=LABEL[a])
    ax.errorbar(x[1] + (i - 1) * w, f1, yerr=[[f1 - lo], [hi - f1]], fmt="none",
                ecolor="black", elinewidth=0.9, capsize=2.5, capthick=0.9)
    ax.text(x[0] + (i - 1) * w, acc + 0.6, f"{acc:.1f}", ha="center", fontsize=7)
    ax.text(x[1] + (i - 1) * w, hi + 1.2, f"{f1:.1f}", ha="center", fontsize=7)
ax.set_xticks(x)
ax.set_xticklabels(["Accuracy", "Macro-F1"])
ax.set_ylabel("score (%)")
ax.set_ylim(55, 88)
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0),
          columnspacing=1.0, handlelength=1.2)
save(fig, "fig03_six_class_performance",
     "bars = held-out test, whiskers = 95% bootstrap CI on macro-F1")


# ---------------------------------------------------------------- 4/5 confusion
SHORT = {"healthy": "Healthy", "mosaic_virus": "Mosaic", "rust": "Rust",
         "septoria_brown_spot": "Septoria", "frog_eye_leaf_spot": "Frog eye",
         "pest_attack": "Pest"}


def draw_conf(ax, cm, classes, normalize=False, title="", ylabel=None, xlabel=None):
    if normalize:
        cm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.max())
    ax.set_xticks(range(len(classes)))
    ax.set_yticks(range(len(classes)))
    ax.set_xticklabels([SHORT.get(c, c) for c in classes], rotation=45, ha="right",
                       fontsize=7)
    if ylabel:
        ax.set_yticklabels([SHORT.get(c, c) for c in classes], fontsize=7)
    else:
        ax.set_yticklabels([])
    if ylabel:
        ax.set_ylabel("true label", fontsize=8)
    if xlabel:
        ax.set_xlabel("predicted", fontsize=8)
    ax.set_title(title, loc="left", fontsize=8.5)
    ax.grid(False)
    thr = cm.max() / 2
    for i in range(len(classes)):
        for j in range(len(classes)):
            v = cm[i, j]
            txt = f"{v:.2f}" if normalize else f"{int(v)}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=6.5,
                    color="white" if v > thr else "black")
    return im


for norm, name, note in ((False, "fig04_confusion_six_class", "raw counts, n = 554"),
                         (True, "fig05_confusion_six_class_normalised",
                          "row-normalised (recall per class)")):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7))
    fig.subplots_adjust(wspace=0.10, bottom=0.26)
    for k, (ax, a) in enumerate(zip(axes, ARCHS)):
        cm = confusion_matrix(Y6, PRED[a]["p"].argmax(1), labels=range(len(CLASSES)))
        im = draw_conf(ax, cm, CLASSES, normalize=norm, ylabel=(k == 0), xlabel=True,
                       title=f"{LABEL[a]}  (macro-F1 {leaf6.loc[a, 'macro_f1']:.3f})")
    cb = fig.colorbar(im, ax=axes, fraction=0.020, pad=0.015)
    cb.ax.tick_params(labelsize=7)
    save(fig, name, note)

# ---------------------------------------------------------------- 6 per-class F1
fig, ax = plt.subplots(figsize=(7.0, 2.9))
x = np.arange(len(CLASSES))
w = 0.26
for i, a in enumerate(ARCHS):
    v = per_class.loc[CLASSES, a].values * 100
    ax.bar(x + (i - 1) * w, v, width=w, color=COLOR[a], edgecolor="black",
           linewidth=0.4, label=LABEL[a])
ax.set_xticks(x)
ax.set_xticklabels([CLS_LABEL[c] for c in CLASSES], rotation=18, ha="right")
ax.set_ylabel("F1 (%)")
ax.set_ylim(40, 108)
ax.set_yticks([40, 50, 60, 70, 80, 90, 100])
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
ax.axhline(100, color="grey", linewidth=0.5, linestyle=":")
save(fig, "fig06_per_class_f1", "6-class leaf, held-out test fold")

# ---------------------------------------------------------------- 7 six vs four
fig, ax = plt.subplots(figsize=(3.9, 2.6))
OFF = {"convnext_tiny": 9, "mobilevitv2_100": 0, "swin_t": -11}
for a in ARCHS:
    v4 = leaf4.loc[a, "macro_f1"] * 100
    v6 = leaf6.loc[a, "macro_f1"] * 100
    ax.plot([0, 1], [v4, v6], marker=MARK[a], color=COLOR[a], linewidth=1.5,
            markersize=5, label=LABEL[a])
    ax.annotate(f"{v4:.1f}", (0, v4), xytext=(-10, OFF[a]), textcoords="offset points",
                ha="right", va="center", fontsize=7.5, color=COLOR[a])
    ax.annotate(f"{v6:.1f}", (1, v6), xytext=(10, OFF[a]), textcoords="offset points",
                ha="left", va="center", fontsize=7.5, color=COLOR[a])
ax.set_xticks([0, 1])
ax.set_xticklabels(["4-class\n(septoria + frog eye dropped)", "6-class\n(all classes)"])
ax.set_xlim(-0.45, 1.45)
ax.set_ylabel("macro-F1 (%)")
ax.set_ylim(70, 90)
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3,
          columnspacing=0.8, handlelength=1.2)
save(fig, "fig07_six_vs_four", "cost of the two hardest classes, per architecture")

# ---------------------------------------------------------------- 8 vs published
fig, ax = plt.subplots(figsize=(4.4, 2.6))
names = [LABEL[a] for a in ARCHS] + ["Ensemble"]
vals = [leaf4.loc[a, "accuracy"] * 100 for a in ARCHS] + [ENS4_ACC]
cols = [COLOR[a] for a in ARCHS] + ["#6b6b6b"]
x = np.arange(len(vals))
ax.bar(x, vals, width=0.58, color=cols, edgecolor="black", linewidth=0.5)
ax.patches[-1].set_hatch("//")
for xi, vi in zip(x, vals):
    ax.text(xi, vi + 0.25, f"{vi:.2f}", ha="center", fontsize=7.5)
ax.axhline(87.08, color="#b23a48", linewidth=1.1, linestyle="--")
ax.text(-0.42, 89.7, "87.08% — Mohanty et al. 2026\n(4-class ensemble)",
        ha="left", va="top", fontsize=7, color="#b23a48")
ax.set_xticks(x)
ax.set_xticklabels(names, rotation=12)
ax.set_ylabel("accuracy (%)")
ax.set_ylim(78, 90)
ax.grid(axis="x", visible=False)
save(fig, "fig08_four_class_vs_published",
     "four-class leaf: singles and the matched three-model ensemble")

# ---------------------------------------------------------------- 9 model size
fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.7))
fig.subplots_adjust(wspace=0.30)
for ax, col, ylabel, title in (
        (axes[0], "params_M", "parameters (M)", "(a)"),
        (axes[1], "gflops_224", "GFLOPs @ 224$^2$", "(b)")):
    vals = [edge.loc[a, col] for a in ARCHS]
    ax.bar(range(len(ARCHS)), vals, color=[COLOR[a] for a in ARCHS],
           edgecolor="black", linewidth=0.5, width=0.62, zorder=3)
    for i, v in enumerate(vals):
        ax.text(i, v + max(vals) * 0.02, f"{v:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(range(len(ARCHS)))
    ax.set_xticklabels([LABEL[a] for a in ARCHS], rotation=12)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.grid(axis="x", visible=False)
    ax.set_title(title, loc="left")
save(fig, "fig09_edge_cost", "model-size descriptors; no latency")

# ---------------------------------------------------------------- 10 training curves
fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.6), sharey=True)
for ax, tag, title in ((axes[0], "leaf6", "(a) 6-class leaf"),
                       (axes[1], "leaf4", "(b) 4-class leaf")):
    for a in ARCHS:
        h = pd.read_csv(RUNS / f"{tag}_{a}_history.csv")
        val_col = "val_f1" if "val_f1" in h.columns else ("val_macro_f1" if "val_macro_f1" in h.columns else "val_acc")
        mult = 100 if h[val_col].max() <= 1.0 else 1
        ax.plot(h.epoch, h[val_col] * mult, color=COLOR[a], marker=MARK[a], markersize=2.6,
                linewidth=1.3, label=LABEL[a])
    ax.set_xlabel("epoch")
    ax.set_title(title, loc="left")
    ax.set_xticks([1, 3, 5, 7, 9, 11, 13, 15])
    ax.set_xlim(0.5, 15.5)
    ax.grid(alpha=0.25)
axes[0].set_ylabel("validation macro-F1 (%)")
axes[0].legend(frameon=False, fontsize=7.5)
save(fig, "fig10_training_curves", "checkpoint selection signal (fold 1)")

# ---------------------------------------------------------------- 11 McNemar
fig, ax = plt.subplots(figsize=(4.2, 2.4))
pairs = list(zip(mcn.A, mcn.B))
x = np.arange(len(pairs))
w = 0.3
only_a = mcn.only_A_correct.values
only_b = mcn.only_B_correct.values
ax.bar(x - w / 2, only_a, width=w, color="#4a7ba7", edgecolor="black", linewidth=0.4,
       label="only first model correct")
ax.bar(x + w / 2, only_b, width=w, color="#b23a48", edgecolor="black", linewidth=0.4,
       label="only second model correct")
for xi, a_, b_, p in zip(x, only_a, only_b, mcn.mcnemar_p):
    ax.text(xi, max(a_, b_) + 1.5, f"p = {p:.4f}", ha="center", fontsize=7)
ax.set_xticks(x)
ax.set_xticklabels([f"{LABEL[a]}\nvs {LABEL[b]}" for a, b in pairs], fontsize=7)
ax.set_ylabel("discordant test images")
ax.set_ylim(0, max(only_a.max(), only_b.max()) * 1.30)
ax.legend(frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2,
          columnspacing=1.0, handlelength=1.2)
ax.grid(axis="x", visible=False)
save(fig, "fig11_mcnemar", "paired comparison on identical 554 test images")

# ---------------------------------------------------------------- 12 error gallery
best = leaf6.macro_f1.idxmax()
y, p = Y6, PRED[best]["p"]
pred = p.argmax(1)
wrong = np.flatnonzero(pred != y)
conf = p[wrong, pred[wrong]]
order = wrong[np.argsort(-conf)][:9]

sp = pd.read_csv(META / "splits.csv")
fold_of = dict(zip(sp[sp.task == "leaf"].cache_rel, sp[sp.task == "leaf"].fold))
leaf_all = audit[(audit.task == "leaf") & audit.ok].copy()
leaf_all["fold"] = leaf_all.cache_rel.map(fold_of)
test_rel = sorted(leaf_all.loc[leaf_all.fold == 0, "cache_rel"].tolist())
assert len(test_rel) == len(y), f"{len(test_rel)} vs {len(y)}"
# the cached path encodes the class directory; verify the row order matches the saved labels
path_cls = [r.split("/")[1] for r in test_rel]
assert [CLASSES[v] for v in y] == path_cls, "error-gallery row order does not match the predictions"

fig, axes = plt.subplots(3, 3, figsize=(6.6, 7.0))
for ax, k in zip(axes.ravel(), order):
    with Image.open(CACHE / test_rel[k]) as im:
        ax.imshow(im.convert("RGB"))
    ax.set_title(f"true: {CLS_LABEL[CLASSES[y[k]]]}\n"
                 f"pred: {CLS_LABEL[CLASSES[pred[k]]]}  (p = {conf[list(wrong).index(k)]:.2f})",
                 fontsize=7)
    ax.axis("off")
    ax.grid(False)
fig.suptitle(f"Most confident errors — {LABEL[best]}, 6-class held-out test fold",
             fontsize=9, y=0.995)
save(fig, "fig12_error_gallery", f"top-9 confident mistakes of {LABEL[best]}")

# ---------------------------------------------------------------- 13 class examples
samp = splits[(splits.task == "leaf") & (splits.split == "train")]

def square(im):
    im = im.convert("RGB")
    w, h = im.size
    s = min(w, h)
    return im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))

fig, axes = plt.subplots(3, len(CLASSES), figsize=(7.2, 4.0),
                         gridspec_kw={"wspace": 0.03, "hspace": 0.05})
for j, c in enumerate(CLASSES):
    files = sorted(samp.loc[samp.cls == c, "cache_rel"].tolist())
    pick = [files[i] for i in np.linspace(0, len(files) - 1, 3).astype(int)]
    for i, rel in enumerate(pick):
        ax = axes[i, j]
        with Image.open(CACHE / rel) as im:
            ax.imshow(square(im))
        ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0, j].set_title(CLS_LABEL[c], fontsize=7.5, pad=3)
save(fig, "fig13_class_examples", "three training images per class, centre-cropped to 320 px")

# ---------------------------------------------------------------- 14 native 320px resource profiling
if "fp32_mean_ms" in edge.columns:
    edge_ord = edge.reindex(ARCHS)
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7))
    fig.subplots_adjust(wspace=0.32, bottom=0.20)
    x_e = np.arange(len(edge_ord))
    cols_e = [COLOR[a] for a in edge_ord.index]
    names_e = [LABEL[a] for a in edge_ord.index]

    p_vals = edge_ord["params_M"].values
    axes[0].bar(x_e, p_vals, width=0.55, color=cols_e, edgecolor="black", linewidth=0.6, zorder=3)
    for xi, v in zip(x_e, p_vals):
        axes[0].text(xi, v + max(p_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    axes[0].set_xticks(x_e); axes[0].set_xticklabels(names_e, rotation=15)
    axes[0].set_ylabel("Parameters (M)"); axes[0].set_ylim(0, max(p_vals) * 1.18)
    axes[0].set_title("(a) Model Parameters", loc="left"); axes[0].grid(axis="x", visible=False)

    f_vals = edge_ord["gflops_320"].values
    axes[1].bar(x_e, f_vals, width=0.55, color=cols_e, edgecolor="black", linewidth=0.6, zorder=3)
    for xi, v in zip(x_e, f_vals):
        axes[1].text(xi, v + max(f_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    axes[1].set_xticks(x_e); axes[1].set_xticklabels(names_e, rotation=15)
    axes[1].set_ylabel("GFLOPs @ 320×320"); axes[1].set_ylim(0, max(f_vals) * 1.18)
    axes[1].set_title("(b) Computation (320×320)", loc="left"); axes[1].grid(axis="x", visible=False)

    w_l = 0.35
    fp32_v, fp32_s = edge_ord["fp32_mean_ms"].values, edge_ord["fp32_std_ms"].values
    fp16_v, fp16_s = edge_ord["fp16_mean_ms"].values, edge_ord["fp16_std_ms"].values
    axes[2].bar(x_e - w_l / 2, fp32_v, width=w_l, yerr=fp32_s, capsize=2.5, color=cols_e, edgecolor="black", linewidth=0.6, label="FP32", zorder=3)
    axes[2].bar(x_e + w_l / 2, fp16_v, width=w_l, yerr=fp16_s, capsize=2.5, color=cols_e, alpha=0.55, hatch="//", edgecolor="black", linewidth=0.6, label="FP16", zorder=3)
    for xi, v32, s32, v16, s16 in zip(x_e, fp32_v, fp32_s, fp16_v, fp16_s):
        axes[2].text(xi - w_l / 2, v32 + s32 + 0.45, f"{v32:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
        axes[2].text(xi + w_l / 2, v16 + s16 + 0.45, f"{v16:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    axes[2].set_xticks(x_e); axes[2].set_xticklabels(names_e, rotation=15)
    axes[2].set_ylabel("Inference Latency (ms)")
    axes[2].set_ylim(0, 25.5)
    axes[2].set_title("(c) Latency (RTX 4050)", loc="left")
    axes[2].grid(axis="x", visible=False)
    axes[2].legend(frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=7.5, loc="upper left")
    save(fig, "fig14_resource_320", "native 320x320 parameters, FLOPs, and RTX 4050 latency")

# ---------------------------------------------------------------- captions
captions = """# Figure list and suggested captions

All figures are in this folder as 300 dpi PNG (Word / Google Docs) and vector PDF (LaTeX).
Generated from the saved runs in `runs/`; no figure uses a different run from the reported tables.

**fig01_dataset_composition** — (a) Class distribution of the ground-level leaf subset and (b) the
UAV subset of MH-SoyaHealthVision after exact SHA-256 duplicate removal. Bars show the curated counts
(2,769 leaf and 2,835 UAV); red dashes mark the raw counts reported in Shinde & Attar (2025). The
frog-eye leaf class is 53 images short of the published figure (2,782 raw vs 2,835 reported), and
SHA-256 deduplication removes 13 leaf and 7 UAV exact clones.

**fig02_split_composition** — Train/validation/test composition of the 6-class leaf subset after
exact-duplicate removal and near-duplicate clustering. Whole duplicate clusters are assigned to a
single fold, so no burst frame appears in more than one split. Checkpoint selection uses the
validation fold; every reported score is from the held-out test fold.

**fig03_six_class_performance** — Accuracy and macro-F1 of the three architectures on the 6-class
leaf task. Whiskers are 95% bootstrap confidence intervals (2,000 resamples) for macro-F1. The
intervals overlap, so the results support an ordering rather than a decisive ranking.

**fig04_confusion_six_class** — Confusion matrices on the held-out test fold (n = 554).
**fig05_confusion_six_class_normalised** — The same matrices row-normalised, i.e. per-class recall.
The dominant confusion is between the three necrotic-spot classes (rust, septoria, frog eye).

**fig06_per_class_f1** — Per-class F1 for all three architectures. ConvNeXt-T is best or tied on
five classes (healthy, mosaic, rust, septoria and pest); MobileViT-v2 is nominally best only on frog
eye, by 0.3 points; Swin-T wins none.

**fig07_six_vs_four** — Macro-F1 for the same models on the 4-class and 6-class leaf tasks.
The drop is 12.3–15.5 points (mean 13.6), the measured cost of retaining septoria brown spot and
frog eye leaf spot.

**fig08_four_class_vs_published** — 4-class leaf accuracy for the three single models and for the
probability-average ensemble, against the 87.08% reported by Mohanty et al. (2026). This is the only
like-for-like leaf comparison in the paper; the present split is cluster-grouped rather than random,
which is stricter.

**fig09_edge_cost** — Parameter counts and 224×224 GFLOPs descriptors for the three architectures (superseded for native 320×320 profiling by fig14_resource_320).

**fig14_resource_320** — Batch-1 complexity and RTX 4050 inference latency at native 320×320 resolution under `torch.inference_mode()` (FP32 vs FP16).

**fig10_training_curves** — Validation macro-F1 per epoch for the 6-class (a) and 4-class (b) runs.
The best validation epoch is the checkpoint that is then evaluated on the test fold.

**fig11_mcnemar** — Discordant test images for each model pair, with exact McNemar p-values.
ConvNeXt-T vs Swin-T (p = 0.0010) and MobileViT-v2 vs Swin-T (p = 0.0298) reach p < 0.05; only the
former survives the Bonferroni threshold of 0.0167.

**fig12_error_gallery** — The nine most confident errors of the best 6-class model. All nine involve
pest attack, rust or septoria; five pest images are predicted as mosaic, which is consistent with
fig04/fig05 and points at ambiguity between feeding damage, mottling and necrotic lesions rather
than at optimisation failure.

**fig13_class_examples** — Three training images per class. Useful as an early figure; the
similarity between rust, septoria and frog-eye lesions is the reason the 6-class task is hard.

**fig_flow_clean** — Five-stage experimental workflow diagram from raw archive verification and SHA-256/dHash deduplication through RTX 4050 inference profiling.

**fig_arch_clean** — Comparative architecture diagram showing dual-modality 320×320 inputs, ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 streams, and task output heads.

**fig_app_ui** — Prototype web interface screens displaying (a) class probabilities and (b) lesion attention overlay.

## Suggested placement

| paper figure | file |
|---|---|
| Fig. 1 example images per class | fig13_class_examples |
| Fig. 2 dataset and class balance | fig01_dataset_composition |
| Fig. 3 split composition | fig02_split_composition |
| Fig. 4 pipeline workflow | fig_flow_clean |
| Fig. 5 model architecture | fig_arch_clean |
| Fig. 6 6-class accuracy / macro-F1 with CI | fig03_six_class_performance |
| Fig. 7 confusion matrices (counts) | fig04_confusion_six_class |
| Fig. 8 confusion matrices (normalised) | fig05_confusion_six_class_normalised |
| Fig. 9 per-class F1 | fig06_per_class_f1 |
| Fig. 10 McNemar | fig11_mcnemar |
| Fig. 11 training curves | fig10_training_curves |
| Fig. 12 4-class vs 6-class | fig07_six_vs_four |
| Fig. 13 vs published 87.08% | fig08_four_class_vs_published |
| Fig. 14 RTX 4050 resource profiling (320×320) | fig14_resource_320 |
| Fig. 15 error gallery | fig12_error_gallery |
| Fig. 16 prototype web interface | fig_app_ui |

Note on fig10: in the 4-class run the ConvNeXt-T test macro-F1 (88.86) is higher than its validation
score (85.30), which is unusual. The checkpoint was still selected on validation only, so the test
fold did not influence model selection; both numbers are reported for transparency.
"""
(OUT / "CAPTIONS.md").write_text(captions, encoding="utf-8")
print("  CAPTIONS.md")

print("\nfiles in", OUT)
for p in sorted(OUT.iterdir()):
    print(f"  {p.name:44s} {p.stat().st_size / 1024:8.1f} KB")
