import os, re, json, csv
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, StratifiedGroupKFold
from sklearn.ensemble import HistGradientBoostingClassifier
from PIL import Image, ExifTags
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\MHsoy2")
RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FIG = ROOT / "revision_v2" / "figures"
RES.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

report = {"task1": [], "task2": [], "task3": [], "task4": []}

# ==============================================================================
# TASK 1: FULL ARTIFACT & .NPZ / 3-SEED PROVENANCE VERIFICATION
# ==============================================================================
npz_files = sorted(RUNS.glob("preds_*.npz"))
npz_records = {}
for p in npz_files:
    d = np.load(p, allow_pickle=True)
    y_true = d["y"] if "y" in d else d["y_true"]
    probs = d["p"] if "p" in d else d["probs"]
    y_pred = d["y_pred"] if "y_pred" in d else np.argmax(probs, axis=1)
    acc = accuracy_score(y_true, y_pred) * 100.0
    f1 = f1_score(y_true, y_pred, average="macro") * 100.0
    npz_records[p.name] = {"n": len(y_true), "acc": acc, "f1": f1, "keys": list(d.keys())}
    report["task1"].append(f"NPZ {p.name}: N={len(y_true)}, Acc={acc:.2f}%, MacroF1={f1:.2f}%")

# 3-seed means & SDs
for arch in ["convnext_tiny", "swin_t", "mobilevitv2_100"]:
    accs, f1s = [], []
    for s in ["s42", "s43", "s44"]:
        fn = f"preds_leaf6_{s}_{arch}.npz"
        if fn in npz_records:
            accs.append(npz_records[fn]["acc"])
            f1s.append(npz_records[fn]["f1"])
    if accs:
        report["task1"].append(
            f"3-Seed leaf6 {arch} (n={len(accs)}): Acc={np.mean(accs):.2f}+/-{np.std(accs, ddof=1):.2f}%, "
            f"MacroF1={np.mean(f1s):.2f}+/-{np.std(f1s, ddof=1):.2f}%"
        )

# 4-class 3-model probability-average ensemble
probs_list = []
y_true_4 = None
for arch in ["convnext_tiny", "swin_t", "mobilevitv2_100"]:
    p4 = RUNS / f"preds_leaf4_{arch}.npz"
    if p4.exists():
        d = np.load(p4, allow_pickle=True)
        if y_true_4 is None:
            y_true_4 = d["y"] if "y" in d else d["y_true"]
        probs_list.append(d["p"] if "p" in d else d["probs"])
if len(probs_list) == 3 and y_true_4 is not None:
    ens_prob = np.mean(probs_list, axis=0)
    ens_pred = np.argmax(ens_prob, axis=1)
    ens_acc = accuracy_score(y_true_4, ens_pred) * 100.0
    ens_f1 = f1_score(y_true_4, ens_pred, average="macro") * 100.0
    report["task1"].append(f"4-Class 3-Model Ensemble (from preds_leaf4_*.npz): N={len(y_true_4)}, Acc={ens_acc:.2f}%, MacroF1={ens_f1:.2f}%")
    ens_json = ROOT / "experiments" / "ensemble_leaf4_v2.json"
    if ens_json.exists():
        ej = json.loads(ens_json.read_text(encoding="utf-8"))
        report["task1"].append(f"  Compare experiments/ensemble_leaf4_v2.json: {ej}")

# ==============================================================================
# TASK 2: REAL EXIF + ACQUISITION-BIAS AUDIT + MULTI-PROTOCOL SPLITS
# ==============================================================================
splits_df = pd.read_csv(ROOT / "data" / "meta" / "splits.csv")
if "label" not in splits_df.columns:
    splits_df["label"] = splits_df["cls"] if "cls" in splits_df.columns else splits_df["class"]
audit_df = pd.read_csv(ROOT / "data" / "meta" / "audit.csv")
merged = splits_df.merge(audit_df, on="relpath", how="left", suffixes=("", "_audit"))

leaf_df = merged[merged["task"].isin(["leaf", "leaf6"])].copy()
uav_df = merged[merged["task"].isin(["uav", "uav4"])].copy()

def parse_year(rp):
    m = re.search(r"(202[0-9])[0-9]{4}", str(rp))
    return m.group(1) if m else "N/A"

def parse_date(rp):
    m = re.search(r"(202[0-9][0-9]{4})", str(rp))
    return m.group(1) if m else None

leaf_df["year"] = leaf_df["relpath"].apply(parse_year)
leaf_df["cap_date"] = leaf_df["relpath"].apply(parse_date)
leaf_df["session"] = leaf_df["cap_date"].fillna(leaf_df["relpath"])

report["task2"].append(f"Merged counts: leaf6={len(leaf_df)}, uav4={len(uav_df)}")
report["task2"].append("Table 2b (Leaf6 Acquisition-Bias Cross-Tab):")
report["task2"].append("  Class | N | 3056x3056 | 4080x3060 | 6112x6112 | Other | Med_MB | Years")

for cls, grp in leaf_df.groupby("label"):
    w = grp["w"].fillna(0).astype(int)
    h = grp["h"].fillna(0).astype(int)
    c3056 = int(((w == 3056) & (h == 3056)).sum())
    c4080 = int((((w == 4080) & (h == 3060)) | ((w == 3060) & (h == 4080))).sum())
    c6112 = int(((w == 6112) & (h == 6112)).sum())
    coth = len(grp) - c3056 - c4080 - c6112
    med_mb = float(grp["bytes"].median() / (1024 * 1024))
    yrs = ",".join(sorted(set(grp["year"]) - {"N/A"})) or "N/A"
    report["task2"].append(f"  {cls} | {len(grp)} | {c3056} | {c4080} | {c6112} | {coth} | {med_mb:.2f} | {yrs}")

is_healthy = (leaf_df["label"] == "healthy").astype(int)
auc_bytes = roc_auc_score(is_healthy, leaf_df["bytes"].fillna(0))
auc_bytes = max(auc_bytes, 1.0 - auc_bytes)
report["task2"].append(f"  ROC-AUC of file size alone (Healthy vs Diseased): {auc_bytes:.4f}")

# Real EXIF check
report["task2"].append("Real EXIF Summary (up to 30 leaf / 15 UAV per class):")
for task_name, lim in [("leaf", 30), ("uav", 15)]:
    tdir = ROOT / "data" / "images" / task_name
    if not tdir.exists():
        continue
    for cdir in sorted(tdir.iterdir()):
        if not cdir.is_dir():
            continue
        imgs = [f for f in cdir.iterdir() if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png"}][:lim]
        makes, models, dates, sws = set(), set(), set(), set()
        for ip in imgs:
            try:
                with Image.open(ip) as im:
                    ex = im.getexif()
                    if ex:
                        for k, v in ex.items():
                            tg = ExifTags.TAGS.get(k, str(k))
                            if tg == "Make": makes.add(str(v).strip())
                            elif tg == "Model": models.add(str(v).strip())
                            elif tg == "DateTimeOriginal": dates.add(str(v).strip()[:7])
                            elif tg == "Software": sws.add(str(v).strip())
            except Exception:
                pass
        report["task2"].append(f"  {task_name}/{cdir.name} (n={len(imgs)}): Make={sorted(makes)} | Model={sorted(models)} | Dates={sorted(dates)[:6]} | SW={sorted(sws)}")

# Capture-session leakage & weighted class purity
dated = leaf_df[leaf_df["cap_date"].notna()]
distinct_dates = dated["cap_date"].nunique()
purities = []
for d_val, g in dated.groupby("cap_date"):
    top_c = g["label"].value_counts().iloc[0]
    purities.append((len(g), top_c / len(g)))
w_purity = sum(n * p for n, p in purities) / max(1, sum(n for n, _ in purities))
train_sessions = set(leaf_df[leaf_df["fold"].isin([2, 3, 4])]["session"])
test_f0 = leaf_df[leaf_df["fold"] == 0]
overlap_f0 = sum(1 for s in test_f0["session"] if s in train_sessions)
report["task2"].append(
    f"Capture-Session Leakage: distinct_dates={distinct_dates}, weighted_date_purity={w_purity*100:.2f}%, "
    f"Fold0_test_sharing_session_with_train={overlap_f0}/{len(test_f0)} ({100.0*overlap_f0/len(test_f0):.2f}%)"
)

# Table 2c: HistGradientBoostingClassifier metadata probes
def run_probe(df_sub, use_ts=False, desc=""):
    df_s = df_sub.copy()
    df_s["ar"] = df_s["w"] / df_s["h"].replace(0, np.nan)
    df_s["bpp"] = df_s["bytes"] / (df_s["w"] * df_s["h"]).replace(0, np.nan)
    cols = ["w", "h", "ar", "bytes", "bpp"]
    if use_ts:
        df_s["ts_num"] = pd.to_numeric(df_s["cap_date"], errors="coerce").fillna(-1)
        cols.append("ts_num")
    tr = df_s[df_s["fold"].isin([2, 3, 4])]
    te = df_s[df_s["fold"] == 0]
    clf = HistGradientBoostingClassifier(random_state=42)
    clf.fit(tr[cols].fillna(0), tr["label"])
    yp = clf.predict(te[cols].fillna(0))
    acc = accuracy_score(te["label"], yp) * 100.0
    f1 = f1_score(te["label"], yp, average="macro") * 100.0
    maj_acc = te["label"].value_counts().iloc[0] / len(te) * 100.0
    h_f1 = "N/A"
    if "healthy" in set(te["label"]):
        h_f1 = f"{f1_score(te['label'] == 'healthy', yp == 'healthy') * 100.0:.2f}%"
    report["task2"].append(f"  Table 2c [{desc}]: N_test={len(te)}, Acc={acc:.2f}%, MacroF1={f1:.2f}%, Healthy_F1={h_f1}, Maj_Acc={maj_acc:.2f}%")

run_probe(leaf_df, use_ts=False, desc="(a) File props only (6-class)")
run_probe(leaf_df, use_ts=True, desc="(b) File props + timestamp (6-class)")
run_probe(leaf_df[leaf_df["label"] != "healthy"], use_ts=False, desc="(c) File props only (5-diseased)")

# Multi-protocol splits
def add_protocols(df_task, session_col):
    df_t = df_task.copy()
    df_t["fold_group"] = df_t["fold"]
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    df_t["fold_random"] = -1
    for f_idx, (_, te_idx) in enumerate(skf.split(df_t, df_t["label"])):
        df_t.iloc[te_idx, df_t.columns.get_loc("fold_random")] = f_idx
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    df_t["fold_session"] = -1
    for f_idx, (_, te_idx) in enumerate(sgkf.split(df_t, df_t["label"], groups=df_t[session_col])):
        df_t.iloc[te_idx, df_t.columns.get_loc("fold_session")] = f_idx
    return df_t

leaf_p = add_protocols(leaf_df, "session")
uav_df["session"] = uav_df["group"].astype(str)
uav_p = add_protocols(uav_df, "session")
all_p = pd.concat([leaf_p, uav_p], ignore_index=True)
all_p.to_csv(RES / "splits_all_protocols.csv", index=False)

report["task2"].append("Table 2d (Test-Fold-0 Session/Cluster Overlap % with Train Folds 2,3,4):")
for tname, df_t in [("leaf6", leaf_p), ("uav4", uav_p)]:
    for pcol in ["fold_group", "fold_random", "fold_session"]:
        tr_s = set(df_t[df_t[pcol].isin([2, 3, 4])]["session"])
        te_s = df_t[df_t[pcol] == 0]["session"]
        ov = sum(1 for s in te_s if s in tr_s) / max(1, len(te_s)) * 100.0
        report["task2"].append(f"  {tname} | {pcol}: {ov:.2f}% (N_test={len(te_s)})")

# ==============================================================================
# TASK 3: REGENERATE FIGURE 7 FROM REAL PER-EPOCH CSV LOGS
# ==============================================================================
plt.rcParams.update({"font.family": "serif", "font.size": 10})
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), dpi=300)
models_meta = [
    ("convnext_tiny", "ConvNeXt-Tiny", "#1f77b4"),
    ("mobilevitv2_100", "MobileViT-v2", "#2ca02c"),
    ("swin_t", "Swin-Tiny", "#d62728"),
]
for ax, task_id, title in [(axes[0], "leaf6", "(a) 6-Class Leaf"), (axes[1], "leaf4", "(b) 4-Class Leaf")]:
    for arch, label, color in models_meta:
        hp = RUNS / f"{task_id}_{arch}_history.csv"
        if hp.exists():
            hdf = pd.read_csv(hp)
            f1_col = "val_f1" if "val_f1" in hdf.columns else [c for c in hdf.columns if "f1" in c.lower()][0]
            ep_col = "epoch" if "epoch" in hdf.columns else None
            epochs = hdf[ep_col] if ep_col else np.arange(1, len(hdf) + 1)
            vals = hdf[f1_col] * (100.0 if hdf[f1_col].max() <= 1.0 else 1.0)
            ax.plot(epochs, vals, marker="o", markersize=3, linewidth=1.6, color=color, label=label)
            pk_idx = int(np.argmax(vals))
            report["task3"].append(f"{task_id} {arch}: peak_epoch={int(epochs.iloc[pk_idx])}, peak_val_f1={vals.iloc[pk_idx]:.2f}%")
    ax.set_title(title)
    ax.set_xlabel("Epoch")
    ax.set_ylabel("Validation Macro-F1 (%)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=False, fontsize=9)

plt.tight_layout()
fig.savefig(FIG / "fig07_training_curves_verified.png", dpi=300)
fig.savefig(FIG / "fig07_training_curves_verified.pdf")
plt.close(fig)

# ==============================================================================
# TASK 4: CONTROLLED 6-TO-4 EVALUATION & TABLE 11 DECOMPOSITION
# ==============================================================================
easy_classes = {"healthy", "mosaic_virus", "rust", "pest_attack"}
report["task4"].append("Table 11 / Controlled 6-to-4 Evaluation on Fold 0 (467 easy-class images):")
for arch in ["convnext_tiny", "mobilevitv2_100", "swin_t"]:
    d6 = np.load(RUNS / f"preds_leaf6_{arch}.npz", allow_pickle=True)
    d4 = np.load(RUNS / f"preds_leaf4_{arch}.npz", allow_pickle=True)
    c6 = list(d6["classes"]) if "classes" in d6 else ["frog_eye", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria"]
    c4 = list(d4["classes"]) if "classes" in d4 else ["healthy", "mosaic_virus", "pest_attack", "rust"]
    yt6 = d6["y"] if "y" in d6 else d6["y_true"]
    pr6 = d6["p"] if "p" in d6 else d6["probs"]
    yp6 = d6["y_pred"] if "y_pred" in d6 else np.argmax(pr6, axis=1)
    easy_idx6 = [i for i, c in enumerate(c6) if c in easy_classes]
    mask_easy = np.isin(yt6, easy_idx6)

    # (a) Hard 6-class outputs on 467 easy images
    acc_6_hard = accuracy_score(yt6[mask_easy], yp6[mask_easy]) * 100.0
    f1_6_hard = f1_score(yt6[mask_easy], yp6[mask_easy], labels=easy_idx6, average="macro", zero_division=0) * 100.0

    # (b) Masked & renormalized over 4 easy classes
    pr6_easy = pr6[mask_easy][:, easy_idx6]
    yp6_masked = np.array([easy_idx6[i] for i in np.argmax(pr6_easy, axis=1)])
    acc_6_mask = accuracy_score(yt6[mask_easy], yp6_masked) * 100.0
    f1_6_mask = f1_score(yt6[mask_easy], yp6_masked, labels=easy_idx6, average="macro", zero_division=0) * 100.0

    # (c) Dedicated 4-class model
    yt4 = d4["y"] if "y" in d4 else d4["y_true"]
    pr4 = d4["p"] if "p" in d4 else d4["probs"]
    yp4 = d4["y_pred"] if "y_pred" in d4 else np.argmax(pr4, axis=1)
    acc_4 = accuracy_score(yt4, yp4) * 100.0
    f1_4 = f1_score(yt4, yp4, average="macro") * 100.0

    report["task4"].append(
        f"  {arch}: (a) 6-cls hard Acc={acc_6_hard:.2f}%, F1={f1_6_hard:.2f}% | "
        f"(b) 6-cls masked Acc={acc_6_mask:.2f}%, F1={f1_6_mask:.2f}% | "
        f"(c) 4-cls Acc={acc_4:.2f}%, F1={f1_4:.2f}%"
    )

    # 5-diseased-only (excluding healthy)
    h_idx = c6.index("healthy")
    dis_idx = [i for i in range(len(c6)) if i != h_idx]
    mask_dis = yt6 != h_idx
    acc_d_hard = accuracy_score(yt6[mask_dis], yp6[mask_dis]) * 100.0
    f1_d_hard = f1_score(yt6[mask_dis], yp6[mask_dis], labels=dis_idx, average="macro", zero_division=0) * 100.0
    pr6_dis = pr6[mask_dis][:, dis_idx]
    yp6_d_mask = np.array([dis_idx[i] for i in np.argmax(pr6_dis, axis=1)])
    acc_d_mask = accuracy_score(yt6[mask_dis], yp6_d_mask) * 100.0
    f1_d_mask = f1_score(yt6[mask_dis], yp6_d_mask, labels=dis_idx, average="macro", zero_division=0) * 100.0
    report["task4"].append(
        f"    5-Diseased (n={int(mask_dis.sum())}): hard Acc={acc_d_hard:.2f}%, F1={f1_d_hard:.2f}% | "
        f"healthy-masked Acc={acc_d_mask:.2f}%, F1={f1_d_mask:.2f}%"
    )

(RES / "wave1_part1_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("PART 1 COMPLETE")
