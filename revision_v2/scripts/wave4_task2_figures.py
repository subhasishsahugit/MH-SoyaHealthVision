import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\MHsoy2")
RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FIG_DIR = ROOT / "final_submission" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.0,
    "xtick.labelsize": 8.3,
    "ytick.labelsize": 8.3,
})

C_BLUE = "#1f5f8b"
C_RED = "#b23a48"
C_TEAL = "#2a9d8f"
C_GOLD = "#e9b44c"
C_GRAY = "#5c677d"

def save_both(fig, stem):
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)

# ------------------------------------------------------------------------------
# Fig 1: Class Examples (6 classes, 320x320 centre-cropped from data/cache/leaf)
# ------------------------------------------------------------------------------
splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
CLASSES = ["healthy", "mosaic_virus", "rust", "pest_attack", "septoria_brown_spot", "frog_eye_leaf_spot"]
NICE = {
    "healthy": "Healthy (n=204)",
    "mosaic_virus": "Mosaic Virus (n=706)",
    "rust": "Rust (n=845)",
    "pest_attack": "Pest Attack (n=577)",
    "septoria_brown_spot": "Septoria Brown Spot (n=268)",
    "frog_eye_leaf_spot": "Frog-eye Leaf Spot (n=169)",
}

fig, axes = plt.subplots(2, 3, figsize=(9.5, 6.2), dpi=300)
for ax, c in zip(axes.ravel(), CLASSES):
    row = leaf_df[(leaf_df["cls"] == c) & (leaf_df["fold_group"] == 0)].iloc[0]
    p = ROOT / "data" / "cache" / str(row["cache_rel"])
    if not p.exists():
        p = ROOT / "data" / "images" / str(row["relpath"])
    with Image.open(p) as im:
        im = im.convert("RGB")
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s)//2, (h - s)//2, (w + s)//2, (h + s)//2)).resize((320, 320))
        ax.imshow(im)
    ax.set_title(NICE[c], fontweight="bold")
    ax.axis("off")
plt.tight_layout()
save_both(fig, "fig01_class_examples")

# ------------------------------------------------------------------------------
# Fig 2: Dataset, EXIF Camera Separation & Split Protocols
# ------------------------------------------------------------------------------
exif_df = pd.read_csv(RES / "leaf_full_exif_census.csv")
fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.3), dpi=300)
dib_counts = {"healthy": 204, "mosaic_virus": 706, "rust": 845, "pest_attack": 577, "septoria_brown_spot": 268, "frog_eye_leaf_spot": 222}
cur_counts = leaf_df["cls"].value_counts().to_dict()
x = np.arange(len(CLASSES))

axes[0].bar(x - 0.18, [dib_counts[c] for c in CLASSES], width=0.35, color=C_GRAY, alpha=0.65, label="Descriptor (DiB 2025)")
axes[0].bar(x + 0.18, [cur_counts[c] for c in CLASSES], width=0.35, color=C_BLUE, label="Curated (13 exact dups removed)")
axes[0].set_xticks(x)
axes[0].set_xticklabels(["Healthy", "Mosaic", "Rust", "Pest", "Septoria", "Frog-eye"], rotation=25, ha="right")
axes[0].set_ylabel("Image Count")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=1, frameon=False)
axes[0].set_title("(a) Leaf Class Counts (N = 2,769)", pad=32)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

sm_a13 = [int(((exif_df["cls"] == c) & (exif_df["model"] == "SM-A135F")).sum()) for c in CLASSES]
f34 = [int(((exif_df["cls"] == c) & (exif_df["model"] == "Galaxy F34 5G")).sum()) for c in CLASSES]
axes[1].bar(x, sm_a13, color=C_RED, label="Samsung SM-A135F (2023)")
axes[1].bar(x, f34, bottom=sm_a13, color=C_TEAL, label="Samsung Galaxy F34 5G (2024)")
axes[1].set_xticks(x)
axes[1].set_xticklabels(["Healthy", "Mosaic", "Rust", "Pest", "Septoria", "Frog-eye"], rotation=25, ha="right")
axes[1].set_ylabel("EXIF-Verified Images")
axes[1].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=1, frameon=False)
axes[1].set_title("(b) 100% Hardware Confound & 13/13 SHA Conflicts", pad=32)
axes[1].grid(True, axis="y", ls="--", alpha=0.35)

prots = ["Leaf\nGroup", "Leaf\nRandom", "Leaf\nSession", "UAV\nGroup", "UAV\nRandom", "UAV\nSession"]
ovs = [95.67, 94.95, 0.00, 0.00, 5.64, 0.00]
cols_p = [C_RED, C_RED, C_TEAL, C_TEAL, C_GOLD, C_TEAL]
bars = axes[2].bar(np.arange(len(prots)), ovs, color=cols_p)
for b, v in zip(bars, ovs):
    axes[2].text(b.get_x() + b.get_width()/2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontsize=8)
axes[2].set_xticks(np.arange(len(prots)))
axes[2].set_xticklabels(prots)
axes[2].set_ylim(0, 115)
axes[2].set_ylabel("Train–Test Session/Cluster Overlap (%)")
axes[2].set_title("(c) Split Protocol Overlap (Fold 0)", pad=32)
axes[2].grid(True, axis="y", ls="--", alpha=0.35)

plt.tight_layout()
save_both(fig, "fig02_dataset_exif_splits")

# ------------------------------------------------------------------------------
# Fig 3 (Manuscript Fig 4): 5-Fold x 3-Seed Group vs Session-Blocked CV
# ------------------------------------------------------------------------------
grp_st = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))["per_model_5fold"]
sess_st_all = json.loads((RES / "cv_session_stats.json").read_text(encoding="utf-8"))
sess_st = sess_st_all["per_model_5fold"]
rq2 = sess_st_all["group_vs_session_rq2"]

archs = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
alabels = ["ConvNeXt-Tiny", "Swin-Tiny", "MobileViT-v2"]
xa = np.arange(3)

fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.6), dpi=300)
g_f1 = [grp_st[a]["f1_5fold_mean"] for a in archs]
g_sd = [grp_st[a]["f1_5fold_sd"] for a in archs]
s_f1 = [sess_st[a]["f1_5fold_mean"] for a in archs]
s_sd = [sess_st[a]["f1_5fold_sd"] for a in archs]
axes[0].bar(xa - 0.18, g_f1, yerr=g_sd, capsize=4, width=0.35, color=C_BLUE, label="Group Split (95.7% overlap)")
axes[0].bar(xa + 0.18, s_f1, yerr=s_sd, capsize=4, width=0.35, color=C_RED, label="Session-Blocked (0.0% overlap)")
for i, a in enumerate(archs):
    axes[0].text(i, max(g_f1[i]+g_sd[i], s_f1[i]+s_sd[i]) + 1.0, f"−{rq2[a]['drop_f1_pp']:.2f} pp\n(p = {rq2[a]['fold_paired_p_f1']:.2f})", ha="center", fontsize=7.8)
axes[0].set_xticks(xa); axes[0].set_xticklabels(alabels)
axes[0].set_ylim(60, 82)
axes[0].set_ylabel("6-Class Macro-F1 (%)")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[0].set_title("(a) 6-Class Macro-F1 (5-Fold × 3-Seed Mean ± SD)", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

g_5d = [grp_st[a]["f1_5dis_5fold_mean"] for a in archs]
g_5dsd = [grp_st[a]["f1_5dis_5fold_sd"] for a in archs]
s_5d = [sess_st[a]["f1_5dis_5fold_mean"] for a in archs]
s_5dsd = [sess_st[a]["f1_5dis_5fold_sd"] for a in archs]
axes[1].bar(xa - 0.18, g_5d, yerr=g_5dsd, capsize=4, width=0.35, color=C_BLUE, label="Group Split")
axes[1].bar(xa + 0.18, s_5d, yerr=s_5dsd, capsize=4, width=0.35, color=C_RED, label="Session-Blocked")
for i, a in enumerate(archs):
    axes[1].text(i, max(g_5d[i]+g_5dsd[i], s_5d[i]+s_5dsd[i]) + 1.0, f"−{rq2[a]['drop_5dis_pp']:.2f} pp\n(p = {rq2[a]['fold_paired_p_5dis']:.2f})", ha="center", fontsize=7.8)
axes[1].set_xticks(xa); axes[1].set_xticklabels(alabels)
axes[1].set_ylim(55, 78)
axes[1].set_ylabel("5-Diseased Macro-F1 (%)")
axes[1].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[1].set_title("(b) 5-Diseased Macro-F1 (Excluding Healthy)", pad=24)
axes[1].grid(True, axis="y", ls="--", alpha=0.35)

plt.tight_layout()
save_both(fig, "fig03_cv_group_vs_session")

# ------------------------------------------------------------------------------
# Fig 4 (Manuscript Fig 5): Pooled OOF Per-Class F1 & Normalized Confusion Matrix
# ------------------------------------------------------------------------------
cv3a_dir = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"
LEAF6_ORDER = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
DISP_ORDER = ["healthy", "mosaic_virus", "rust", "pest_attack", "septoria_brown_spot", "frog_eye_leaf_spot"]
DISP_SHORT = ["Healthy", "Mosaic", "Rust", "Pest", "Septoria", "Frog-eye"]
reidx = [LEAF6_ORDER.index(c) for c in DISP_ORDER]

fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.7), dpi=300)
oof_f1_by_arch = {}
cm_conv = None
for a in archs:
    ys, yps = [], []
    for f in range(5):
        d = np.load(cv3a_dir / f"preds_f{f}_s42_{a}.npz", allow_pickle=True)
        ys.append(d["y"]); yps.append(np.argmax(d["p"], axis=1))
    y_all = np.concatenate(ys); yp_all = np.concatenate(yps)
    f1s = f1_score(y_all, yp_all, average=None) * 100.0
    oof_f1_by_arch[a] = [f1s[i] for i in reidx]
    if a == "convnext_tiny":
        cm = confusion_matrix(y_all, yp_all, labels=reidx).astype(float)
        cm_conv = cm / cm.sum(axis=1, keepdims=True) * 100.0

xc = np.arange(6)
axes[0].bar(xc - 0.25, oof_f1_by_arch["convnext_tiny"], width=0.25, color=C_BLUE, label="ConvNeXt-Tiny")
axes[0].bar(xc, oof_f1_by_arch["swin_t"], width=0.25, color=C_GOLD, label="Swin-Tiny")
axes[0].bar(xc + 0.25, oof_f1_by_arch["mobilevitv2_100"], width=0.25, color=C_TEAL, label="MobileViT-v2")
axes[0].set_xticks(xc); axes[0].set_xticklabels(DISP_SHORT, rotation=20, ha="right")
axes[0].set_ylim(0, 108)
axes[0].set_ylabel("Pooled OOF F1-Score (%)")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
axes[0].set_title("(a) Pooled OOF Per-Class F1 (N = 2,769, Seed 42)", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

axes[1].imshow(cm_conv, cmap="Blues", vmin=0, vmax=100)
for i in range(6):
    for j in range(6):
        val = cm_conv[i, j]
        axes[1].text(j, i, f"{val:.1f}%", ha="center", va="center", color="white" if val > 55 else "black", fontsize=7.5)
axes[1].set_xticks(xc); axes[1].set_xticklabels(DISP_SHORT, rotation=25, ha="right")
axes[1].set_yticks(xc); axes[1].set_yticklabels(DISP_SHORT)
axes[1].set_xlabel("Predicted Class"); axes[1].set_ylabel("True Class")
axes[1].set_title("(b) ConvNeXt-Tiny Pooled OOF Confusion (%)", pad=24)
plt.tight_layout()
save_both(fig, "fig04_confusion_and_perclass")

# ------------------------------------------------------------------------------
# Fig 5 (Manuscript Fig 3): Verified Per-Epoch Training Curves
# ------------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.3), dpi=300)
for ax, tid, ttl in [(axes[0], "leaf6", "(a) 6-Class Leaf Training Curves"), (axes[1], "leaf4", "(b) 4-Class Leaf Training Curves")]:
    for a, lbl, col in [("convnext_tiny", "ConvNeXt-Tiny", C_BLUE), ("mobilevitv2_100", "MobileViT-v2", C_TEAL), ("swin_t", "Swin-Tiny", C_RED)]:
        hdf = pd.read_csv(RUNS / f"{tid}_{a}_history.csv")
        f1c = "val_f1" if "val_f1" in hdf.columns else [c for c in hdf.columns if "f1" in c.lower()][0]
        vals = hdf[f1c] * (100.0 if hdf[f1c].max() <= 1.0 else 1.0)
        ep = hdf["epoch"] if "epoch" in hdf.columns else np.arange(1, len(hdf)+1)
        ax.plot(ep, vals, marker="o", markersize=3, lw=1.7, color=col, label=lbl)
    ax.set_xlabel("Epoch"); ax.set_ylabel("Validation Macro-F1 (%)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
    ax.set_title(ttl, pad=24); ax.grid(True, ls="--", alpha=0.35)
plt.tight_layout()
save_both(fig, "fig05_training_curves_verified")

# ------------------------------------------------------------------------------
# Fig 6: Controlled 6-to-4 & 9-Architecture Fold-0 Leaderboard
# ------------------------------------------------------------------------------
partd = pd.read_csv(RES / "wave2_partD_baselines.csv")
p1_3a = json.loads((RES / "wave3a_part1_part4_summary.json").read_text(encoding="utf-8"))

fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.7), dpi=300)
x3 = np.arange(3)
hard_f1 = [86.22, 85.05, 81.47]
mask_f1 = [87.84, 86.70, 85.84]
ded4_f1 = [88.86, 86.49, 86.63]
axes[0].bar(x3 - 0.25, hard_f1, width=0.25, color=C_RED, label="6-Cls Hard")
axes[0].bar(x3, mask_f1, width=0.25, color=C_GOLD, label="6-Cls Masked")
axes[0].bar(x3 + 0.25, ded4_f1, width=0.25, color=C_BLUE, label="Dedicated 4-Cls")
axes[0].set_xticks(x3); axes[0].set_xticklabels(["ConvNeXt-Tiny", "MobileViT-v2", "Swin-Tiny"])
axes[0].set_ylim(75, 92); axes[0].set_ylabel("4-Easy-Class Macro-F1 (%)")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
axes[0].set_title("(a) Controlled 6-to-4 Evaluation (N = 467)", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

names_lb = [
    "ConvNeXt-T (320)", "ViT-Small (224)", "ResNet-50 (320)", "ConvNeXt-V2 (1e-4)",
    "MobileViT-v2 (320)", "MaxViT-T (224)", "DeiT-Small (224)", "Swin-T (320)",
    "EfficientNet-B0 (320)", "ConvNeXt-V2 (3e-4)"
]
f1s_lb = [
    75.85,
    float(partd[partd["short_name"]=="vit_small_patch16_224"]["test_f1"].iloc[0]),
    float(partd[partd["short_name"]=="resnet50"]["test_f1"].iloc[0]),
    float(p1_3a["lr1e4"]["test_f1"]),
    74.15,
    float(partd[partd["short_name"]=="maxvit_tiny_tf_224"]["test_f1"].iloc[0]),
    float(partd[partd["short_name"]=="deit_small_patch16_224"]["test_f1"].iloc[0]),
    71.13,
    float(partd[partd["short_name"]=="efficientnet_b0"]["test_f1"].iloc[0]),
    float(partd[partd["short_name"]=="convnextv2_tiny"]["test_f1"].iloc[0]),
]
cols_lb = [C_BLUE, C_TEAL, C_TEAL, C_GOLD, C_BLUE, C_TEAL, C_TEAL, C_BLUE, C_TEAL, C_RED]
y_pos = np.arange(len(names_lb))[::-1]
axes[1].barh(y_pos, f1s_lb, color=cols_lb)
for yp, v in zip(y_pos, f1s_lb):
    axes[1].text(v + 0.4, yp, f"{v:.2f}%", va="center", fontsize=8)
axes[1].set_yticks(y_pos); axes[1].set_yticklabels(names_lb)
axes[1].set_xlim(50, 83); axes[1].set_xlabel("Fold-0 6-Class Macro-F1 (%)")
axes[1].set_title("(b) 9-Architecture Fold-0 Leaderboard (Seed 42)", pad=24)
axes[1].grid(True, axis="x", ls="--", alpha=0.35)
plt.tight_layout()
save_both(fig, "fig06_controlled_6to4_and_baselines")

# ------------------------------------------------------------------------------
# Fig 7: Shortcut Stress, Background-Only Probe & Zero-Shot External Validation
# ------------------------------------------------------------------------------
st_full = pd.read_csv(RES / "shortcut_stress_full_metrics.csv")
acq_st = pd.read_csv(RES / "wave2_partC_acqinv_stress.csv")
p2_3b = json.loads((RES / "wave3b_part2_summary.json").read_text(encoding="utf-8"))
p1_3b = json.loads((RES / "wave3b_part1_summary.json").read_text(encoding="utf-8"))

fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.8), dpi=300)
perts = ["clean", "grayscale", "gaussian_blur", "jpeg_q20", "central50_crop"]
plabels = ["Clean", "Grayscale", "Blur r=2.5", "JPEG q=20", "Center 50%"]
xp = np.arange(len(perts))
base_c = [float(st_full[(st_full["perturbation"]==p)&(st_full["arch"]=="convnext_tiny")]["macro_f1_6"].iloc[0]) for p in perts]
acq_c = [float(acq_st[acq_st["perturbation"]==p]["macro_f1_6"].iloc[0]) for p in perts]
axes[0].bar(xp - 0.18, base_c, width=0.35, color=C_RED, label="Baseline ConvNeXt-T")
axes[0].bar(xp + 0.18, acq_c, width=0.35, color=C_TEAL, label="Acq-Inv ConvNeXt-T")
axes[0].set_xticks(xp); axes[0].set_xticklabels(plabels, rotation=22, ha="right")
axes[0].set_ylim(30, 84); axes[0].set_ylabel("6-Class Macro-F1 (%)")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[0].set_title("(a) Shortcut Stress Robustness", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

probe_lbls = ["Meta GBDT\n(Raw)", "Meta GBDT\n(1:1)", "BG-Only\nConvNeXt", "Re-encode\n1:1", "Leaf-Only\nConvNeXt"]
r_map = {r["run_name"]: r for r in p2_3b["runs"]}
p_f1_6 = [30.45, p2_3b["gbdt_reencode"]["macro_f1"], r_map["leaf6_bgonly_convnext_tiny"]["macro_f1_6"], r_map["leaf6_reencode_convnext_tiny"]["macro_f1_6"], r_map["leaf6_leafonly_convnext_tiny"]["macro_f1_6"]]
p_hf1 = [88.17, p2_3b["gbdt_reencode"]["healthy_f1"], r_map["leaf6_bgonly_convnext_tiny"]["healthy_f1"], r_map["leaf6_reencode_convnext_tiny"]["healthy_f1"], r_map["leaf6_leafonly_convnext_tiny"]["healthy_f1"]]
xpr = np.arange(len(probe_lbls))
axes[1].bar(xpr - 0.18, p_f1_6, width=0.35, color=C_BLUE, label="6-Cls Macro-F1")
axes[1].bar(xpr + 0.18, p_hf1, width=0.35, color=C_GOLD, label="Healthy F1")
axes[1].set_xticks(xpr); axes[1].set_xticklabels(probe_lbls, rotation=20, ha="right", fontsize=7.8)
axes[1].set_ylim(0, 110); axes[1].set_ylabel("Score (%)")
axes[1].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[1].set_title("(b) Background-Only & Re-encode Probes", pad=24)
axes[1].grid(True, axis="y", ls="--", alpha=0.35)

ext_ev = p1_3b["external"]["eval"]
ext_names = ["In-Domain\n(n = 41 H)", "PlantDoc\n(n = 56 H)", "Mendeley 6fh\n(n = 96 H)", "Mendeley byc\n(n = 383 H)"]
xe = np.arange(len(ext_names))
hrec_cx = [100.0, ext_ev["PlantDoc_Soyabean"]["convnext_tiny"]["ext_healthy_recall"], ext_ev["Mendeley_6fhphxg297_HR"]["convnext_tiny"]["ext_healthy_recall"], ext_ev["Mendeley_bycbh73438_HP"]["convnext_tiny"]["ext_healthy_recall"]]
hrec_sw = [100.0, ext_ev["PlantDoc_Soyabean"]["swin_t"]["ext_healthy_recall"], ext_ev["Mendeley_6fhphxg297_HR"]["swin_t"]["ext_healthy_recall"], ext_ev["Mendeley_bycbh73438_HP"]["swin_t"]["ext_healthy_recall"]]
hrec_mv = [100.0, ext_ev["PlantDoc_Soyabean"]["mobilevitv2_100"]["ext_healthy_recall"], ext_ev["Mendeley_6fhphxg297_HR"]["mobilevitv2_100"]["ext_healthy_recall"], ext_ev["Mendeley_bycbh73438_HP"]["mobilevitv2_100"]["ext_healthy_recall"]]
axes[2].bar(xe - 0.25, hrec_cx, width=0.25, color=C_BLUE, label="ConvNeXt-T")
axes[2].bar(xe, hrec_sw, width=0.25, color=C_GOLD, label="Swin-T")
axes[2].bar(xe + 0.25, hrec_mv, width=0.25, color=C_TEAL, label="MobileViT-v2")
axes[2].set_xticks(xe); axes[2].set_xticklabels(ext_names, rotation=16, ha="right", fontsize=7.8)
axes[2].set_ylim(0, 110); axes[2].set_ylabel("Unconstrained Healthy Recall (%)")
axes[2].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
axes[2].set_title("(c) Zero-Shot External Healthy Recall", pad=24)
axes[2].grid(True, axis="y", ls="--", alpha=0.35)

plt.tight_layout()
save_both(fig, "fig07_shortcut_and_external_proof")

# ------------------------------------------------------------------------------
# Fig 8: 5-Fold HNSR Comparison
# ------------------------------------------------------------------------------
hnsr_5 = pd.read_csv(RES / "cv_hnsr_5fold.csv")
res_hnsr_st = p1_3b["res_hnsr"]

fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.6), dpi=300)
cx_df = hnsr_5[hnsr_5["Arch"]=="convnext_tiny"]
rn_cx = res_hnsr_st["convnext_tiny"]["5fold_res_nll"]
metrics_lbl = ["Overall\nMacro-F1", "Rust\nF1", "Septoria\nF1", "Frog-eye\nF1"]
xm = np.arange(4)
v_base = [cx_df["Base_MacroF1"].mean(), cx_df["Base_Rust_F1"].mean(), cx_df["Base_Septoria_F1"].mean(), cx_df["Base_FrogEye_F1"].mean()]
v_hard = [cx_df["HNSR_MacroF1"].mean(), cx_df["HNSR_Rust_F1"].mean(), cx_df["HNSR_Septoria_F1"].mean(), cx_df["HNSR_FrogEye_F1"].mean()]
v_res  = [rn_cx["f1"], rn_cx["rust"], rn_cx["sept"], rn_cx["frog"]]
axes[0].bar(xm - 0.25, v_base, width=0.25, color=C_GRAY, label="Baseline")
axes[0].bar(xm, v_hard, width=0.25, color=C_GOLD, label="Hard-HNSR (448)")
axes[0].bar(xm + 0.25, v_res, width=0.25, color=C_BLUE, label="Residual-HNSR")
axes[0].set_xticks(xm); axes[0].set_xticklabels(metrics_lbl)
axes[0].set_ylim(45, 84); axes[0].set_ylabel("5-Fold Mean F1 (%)")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
axes[0].set_title("(a) ConvNeXt-Tiny 5-Fold HNSR & Residual-HNSR", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

mv_df = hnsr_5[hnsr_5["Arch"]=="mobilevitv2_100"]
rn_mv = res_hnsr_st["mobilevitv2_100"]["5fold_res_nll"]
x2 = np.arange(2)
ece_b = [cx_df["Base_ECE_Cal"].mean(), mv_df["Base_ECE_Cal"].mean()]
ece_h = [cx_df["HNSR_ECE_Cal"].mean(), mv_df["HNSR_ECE_Cal"].mean()]
ece_r = [rn_cx["ece"], rn_mv["ece"]]
axes[1].bar(x2 - 0.22, ece_b, width=0.22, color=C_GRAY, label="Baseline (Cal)")
axes[1].bar(x2, ece_h, width=0.22, color=C_GOLD, label="Hard-HNSR (Cal)")
axes[1].bar(x2 + 0.22, ece_r, width=0.22, color=C_TEAL, label="Residual-HNSR")
axes[1].set_xticks(x2); axes[1].set_xticklabels(["ConvNeXt-Tiny", "MobileViT-v2"])
axes[1].set_ylim(0, 0.068); axes[1].set_ylabel("5-Fold Mean 15-Bin ECE (lower = better)")
axes[1].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
axes[1].set_title("(b) Calibration Improvement (N = 2,769 OOF)", pad=24)
axes[1].grid(True, axis="y", ls="--", alpha=0.35)
plt.tight_layout()
save_both(fig, "fig08_hnsr_5fold_comparison")

# ------------------------------------------------------------------------------
# Fig 9: Grad-CAM Deletion AUC Faithfulness (Exact rounding: 0.3335 - 0.3308 = +0.0027)
# ------------------------------------------------------------------------------
labels_gc = ["ConvNeXt-Tiny", "MobileViT-v2", "Swin-T (features[-1])", "Swin-T (pre-LN [-2])"]
cam_auc = [0.3293, 0.2835, 0.3308, 0.3110]
rnd_auc = [0.3464, 0.3753, 0.3335, 0.3320]
xg = np.arange(len(labels_gc))
fig, ax = plt.subplots(figsize=(7.6, 4.4), dpi=300)
ax.bar(xg - 0.18, cam_auc, width=0.35, color=C_BLUE, label="Grad-CAM Deletion AUC")
ax.bar(xg + 0.18, rnd_auc, width=0.35, color=C_GRAY, alpha=0.75, label="Random Deletion AUC")
for i in range(len(xg)):
    gap = rnd_auc[i] - cam_auc[i]
    ax.text(i, max(cam_auc[i], rnd_auc[i]) + 0.012, f"Gap: {gap:+.4f}", ha="center", fontsize=8)
ax.set_xticks(xg); ax.set_xticklabels(labels_gc, rotation=15, ha="right")
ax.set_ylim(0, 0.43); ax.set_ylabel("10-Step Deletion AUC (lower = more faithful)")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
ax.set_title("Grad-CAM Faithfulness vs. Random Baseline (n = 120 Stratified)", pad=24)
ax.grid(True, axis="y", ls="--", alpha=0.35)
plt.tight_layout()
save_both(fig, "fig09_gradcam_faithfulness")

# ------------------------------------------------------------------------------
# Fig 10: Corrected Efficiency, GPU-Busy %, & ONNX FP32 vs INT8
# ------------------------------------------------------------------------------
eff_df = pd.read_csv(RES / "efficiency_verified.csv")
x3 = np.arange(3)
mnames = ["ConvNeXt-Tiny", "Swin-Tiny", "MobileViT-v2"]

fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.7), dpi=300)
axes[0].bar(x3 - 0.18, eff_df["gmacs_320"], width=0.35, color=C_GOLD, label="thop GMACs @ 320×320")
axes[0].bar(x3 + 0.18, eff_df["true_gflops_320"], width=0.35, color=C_BLUE, label="True FlopCounter GFLOPs")
for i, r in eff_df.iterrows():
    axes[0].text(i - 0.18, r["gmacs_320"] + 0.4, f"{r['gmacs_320']:.2f}", ha="center", fontsize=7.8)
    axes[0].text(i + 0.18, r["true_gflops_320"] + 0.4, f"{r['true_gflops_320']:.2f}", ha="center", fontsize=7.8)
axes[0].set_xticks(x3); axes[0].set_xticklabels(mnames)
axes[0].set_ylim(0, 23); axes[0].set_ylabel("Compute Cost at 320 × 320")
axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[0].set_title("(a) GMACs vs. True GFLOPs at 320 × 320", pad=24)
axes[0].grid(True, axis="y", ls="--", alpha=0.35)

axes[1].bar(x3 - 0.18, eff_df["gpu_b1_fp16_ms"], width=0.35, color=C_RED, label="B1 FP16 Latency (ms)")
ax2 = axes[1].twinx()
ax2.plot(x3 + 0.18, eff_df["gpu_busy_pct"], marker="s", lw=2, color=C_TEAL, label="GPU-Busy % (B1)")
axes[1].set_xticks(x3); axes[1].set_xticklabels(mnames)
axes[1].set_ylabel("RTX 4050 Latency (ms)", color=C_RED)
ax2.set_ylabel("CUDA Kernel Busy Fraction (%)", color=C_TEAL)
ax2.set_ylim(0, 72)
h1, l1 = axes[1].get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
axes[1].legend(h1 + h2, l1 + l2, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[1].set_title("(b) GPU Batch-1 Latency & Launch Overhead", pad=24)
axes[1].grid(True, axis="y", ls="--", alpha=0.35)

axes[2].bar(x3 - 0.18, eff_df["onnx_fp32_ms"], width=0.35, color=C_BLUE, label="ONNX FP32 (ms)")
axes[2].bar(x3 + 0.18, eff_df["onnx_int8_ms"], width=0.35, color=C_RED, label="ONNX INT8 (ms)")
for i, r in eff_df.iterrows():
    axes[2].text(i - 0.18, r["onnx_fp32_ms"] + 10, f"{r['agree_fp32_pct']:.1f}%\nagree", ha="center", fontsize=7.2)
    axes[2].text(i + 0.18, r["onnx_int8_ms"] + 10, f"{r['agree_int8_pct']:.1f}%\nagree", ha="center", fontsize=7.2)
axes[2].set_xticks(x3); axes[2].set_xticklabels(mnames)
axes[2].set_ylim(0, 610); axes[2].set_ylabel("CPU 4-Thread Latency (ms)")
axes[2].legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
axes[2].set_title("(c) ONNX CPU FP32 vs. Dynamic INT8", pad=24)
axes[2].grid(True, axis="y", ls="--", alpha=0.35)

plt.tight_layout()
save_both(fig, "fig10_efficiency_deployment")
print("ALL 10 POLISHED FIGURES GENERATED SUCCESSFULLY")
