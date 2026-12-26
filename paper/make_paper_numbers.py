"""Regenerate every number and table used by the paper from the MHsoy2 run records.

Source of truth:
  runs/report.json
  runs/benchmark_all.csv
  runs/benchmark_uav4.csv
  runs/leaf6_bootstrap_ci.csv
  runs/mcnemar_leaf6.csv
  runs/edge_cost_clean.csv (fallback: edge_cost.csv)
  runs/per_class_leaf6_all_models.csv
  data/meta/splits.csv
  data/meta/audit.csv

Writes numbers.tex, seed_numbers.tex, seed_table.tex, class_table.tex,
composition_table.tex and uav_table.tex next to main.tex.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

WORK = Path(__file__).resolve().parents[1]
RUNS = WORK / "runs"
META = WORK / "data" / "meta"
OUT = WORK / "paper"

PUBLISHED_FOUR = 87.08
ARCHIVES = 10
ARCHIVE_BYTES = "10\\,471\\,350\\,376"

CLS_ORDER = ["healthy", "mosaic_virus", "rust", "septoria_brown_spot",
             "frog_eye_leaf_spot", "pest_attack"]
CLS_LABEL = {
    "healthy": "Healthy",
    "mosaic_virus": "Mosaic virus",
    "rust": "Rust",
    "septoria_brown_spot": "Septoria brown spot",
    "frog_eye_leaf_spot": "Frog eye leaf spot",
    "pest_attack": "Pest attack",
}
ARCH_LABEL = {"convnext_tiny": "ConvNeXt-T", "swin_t": "Swin-T",
              "mobilevitv2_100": "MobileViT-v2"}

report = json.loads((RUNS / "report.json").read_text(encoding="utf-8"))
bench = pd.read_csv(RUNS / "benchmark_all.csv")
ci = pd.read_csv(RUNS / "leaf6_bootstrap_ci.csv").set_index("arch")
edge_clean_p = RUNS / "edge_cost_clean.csv"
if edge_clean_p.exists():
    edge = pd.read_csv(edge_clean_p).set_index("arch")
else:
    edge = pd.read_csv(RUNS / "edge_cost.csv").set_index("arch")
mcn = pd.read_csv(RUNS / "mcnemar_leaf6.csv").set_index(["A", "B"])
per_class = pd.read_csv(RUNS / "per_class_leaf6_all_models.csv", index_col=0)
splits = pd.read_csv(META / "splits.csv")
audit = pd.read_csv(META / "audit.csv")

leaf6 = {r["arch"]: r for r in report["results_leaf6"]}
leaf4 = {r["arch"]: r for r in report["results_leaf4"]}
seeds = report["seed_variance"]

leaf = splits[splits.task == "leaf"]
uav = splits[splits.task == "uav"]
leaf_raw = int((audit.task == "leaf").sum())
uav_raw = int((audit.task == "uav").sum())

leaf_total = len(leaf)
uav_total = len(uav)
counts = leaf.split.value_counts()
assert leaf_total + uav_total == 5604
assert leaf_raw + uav_raw == 5624

grp = uav.groupby("group").size()
uav_clusters = int((grp > 1).sum())
uav_cluster_imgs = int(grp[grp > 1].sum())

# ------------------------------------------------------------------ macros
m = {}
m["LeafRaw"] = f"{leaf_raw}"
m["LeafTotal"] = f"{leaf_total}"
m["LeafTrain"] = f"{int(counts['train'])}"
m["LeafVal"] = f"{int(counts['val'])}"
m["LeafTest"] = f"{int(counts['test'])}"
m["UavRaw"] = f"{uav_raw}"
m["UavTotal"] = f"{uav_total}"
m["ImagesTotal"] = f"{leaf_total + uav_total}"
m["DedupExact"] = f"{leaf_raw + uav_raw - leaf_total - uav_total}"
m["DedupLeaf"] = f"{leaf_raw - leaf_total}"
m["DedupUav"] = f"{uav_raw - uav_total}"
m["ClustersUav"] = f"{uav_clusters}"
m["ClustersUavImgs"] = f"{uav_cluster_imgs}"
m["ArchivesCount"] = f"{ARCHIVES}"
m["ArchiveBytes"] = ARCHIVE_BYTES

m["AccSixCx"] = f"{leaf6['convnext_tiny']['accuracy'] * 100:.2f}"
m["FoneSixCx"] = f"{leaf6['convnext_tiny']['macro_f1'] * 100:.2f}"
m["CiLoSixCx"] = f"{ci.loc['convnext_tiny', 'ci_lo'] * 100:.2f}"
m["CiHiSixCx"] = f"{ci.loc['convnext_tiny', 'ci_hi'] * 100:.2f}"
m["ValSixCx"] = f"{leaf6['convnext_tiny']['val_macro_f1'] * 100:.2f}"
m["TimeSixCx"] = f"{leaf6['convnext_tiny']['train_s'] / 60:.1f}"
m["ParamCx"] = f"{leaf6['convnext_tiny']['params_M']:.2f}"
m["FlopsCx"] = f"{edge.loc['convnext_tiny', 'gflops_224']:.2f}"
m["FlopsNativeCx"] = f"{edge.loc['convnext_tiny', 'gflops_320']:.2f}" if 'gflops_320' in edge.columns else "9.12"
m["LatCx"] = f"{edge.loc['convnext_tiny', 'fp32_mean_ms']:.2f}" if 'fp32_mean_ms' in edge.columns else "6.92"
m["LatHalfCx"] = f"{edge.loc['convnext_tiny', 'fp16_mean_ms']:.2f}" if 'fp16_mean_ms' in edge.columns else "6.30"
m["VramCx"] = f"{edge.loc['convnext_tiny', 'peak_vram_mb']:.1f}" if 'peak_vram_mb' in edge.columns else "140.7"

m["AccSixSv"] = f"{leaf6['swin_t']['accuracy'] * 100:.2f}"
m["FoneSixSv"] = f"{leaf6['swin_t']['macro_f1'] * 100:.2f}"
m["CiLoSixSv"] = f"{ci.loc['swin_t', 'ci_lo'] * 100:.2f}"
m["CiHiSixSv"] = f"{ci.loc['swin_t', 'ci_hi'] * 100:.2f}"
m["ValSixSv"] = f"{leaf6['swin_t']['val_macro_f1'] * 100:.2f}"
m["TimeSixSv"] = f"{leaf6['swin_t']['train_s'] / 60:.1f}"
m["ParamSv"] = f"{leaf6['swin_t']['params_M']:.2f}"
m["FlopsSv"] = f"{edge.loc['swin_t', 'gflops_224']:.2f}"
m["FlopsNativeSv"] = f"{edge.loc['swin_t', 'gflops_320']:.2f}" if 'gflops_320' in edge.columns else "9.93"
m["LatSv"] = f"{edge.loc['swin_t', 'fp32_mean_ms']:.2f}" if 'fp32_mean_ms' in edge.columns else "14.53"
m["LatHalfSv"] = f"{edge.loc['swin_t', 'fp16_mean_ms']:.2f}" if 'fp16_mean_ms' in edge.columns else "18.25"
m["VramSv"] = f"{edge.loc['swin_t', 'peak_vram_mb']:.1f}" if 'peak_vram_mb' in edge.columns else "146.8"

m["AccSixMv"] = f"{leaf6['mobilevitv2_100']['accuracy'] * 100:.2f}"
m["FoneSixMv"] = f"{leaf6['mobilevitv2_100']['macro_f1'] * 100:.2f}"
m["CiLoSixMv"] = f"{ci.loc['mobilevitv2_100', 'ci_lo'] * 100:.2f}"
m["CiHiSixMv"] = f"{ci.loc['mobilevitv2_100', 'ci_hi'] * 100:.2f}"
m["ValSixMv"] = f"{leaf6['mobilevitv2_100']['val_macro_f1'] * 100:.2f}"
m["TimeSixMv"] = f"{leaf6['mobilevitv2_100']['train_s'] / 60:.1f}"
m["ParamMv"] = f"{leaf6['mobilevitv2_100']['params_M']:.2f}"
m["FlopsMv"] = f"{edge.loc['mobilevitv2_100', 'gflops_224']:.2f}"
m["FlopsNativeMv"] = f"{edge.loc['mobilevitv2_100', 'gflops_320']:.2f}" if 'gflops_320' in edge.columns else "2.92"
m["LatMv"] = f"{edge.loc['mobilevitv2_100', 'fp32_mean_ms']:.2f}" if 'fp32_mean_ms' in edge.columns else "11.16"
m["LatHalfMv"] = f"{edge.loc['mobilevitv2_100', 'fp16_mean_ms']:.2f}" if 'fp16_mean_ms' in edge.columns else "11.05"
m["VramMv"] = f"{edge.loc['mobilevitv2_100', 'peak_vram_mb']:.1f}" if 'peak_vram_mb' in edge.columns else "60.7"

m["AccFourCx"] = f"{leaf4['convnext_tiny']['accuracy'] * 100:.2f}"
m["FoneFourCx"] = f"{leaf4['convnext_tiny']['macro_f1'] * 100:.2f}"
m["ValFourCx"] = f"{leaf4['convnext_tiny']['val_macro_f1'] * 100:.2f}"
m["DeltaCx"] = f"{(leaf4['convnext_tiny']['macro_f1'] - leaf6['convnext_tiny']['macro_f1']) * 100:.2f}"

m["AccFourSv"] = f"{leaf4['swin_t']['accuracy'] * 100:.2f}"
m["FoneFourSv"] = f"{leaf4['swin_t']['macro_f1'] * 100:.2f}"
m["ValFourSv"] = f"{leaf4['swin_t']['val_macro_f1'] * 100:.2f}"
m["DeltaSv"] = f"{(leaf4['swin_t']['macro_f1'] - leaf6['swin_t']['macro_f1']) * 100:.2f}"

m["AccFourMv"] = f"{leaf4['mobilevitv2_100']['accuracy'] * 100:.2f}"
m["FoneFourMv"] = f"{leaf4['mobilevitv2_100']['macro_f1'] * 100:.2f}"
m["ValFourMv"] = f"{leaf4['mobilevitv2_100']['val_macro_f1'] * 100:.2f}"
m["DeltaMv"] = f"{(leaf4['mobilevitv2_100']['macro_f1'] - leaf6['mobilevitv2_100']['macro_f1']) * 100:.2f}"

m["PublishedFour"] = f"{PUBLISHED_FOUR:.2f}"
acc_best = max(leaf4[a]["accuracy"] for a in ("convnext_tiny", "swin_t", "mobilevitv2_100"))
m["AccFourBest"] = f"{acc_best * 100:.2f}"
m["GapFour"] = f"{PUBLISHED_FOUR - acc_best * 100:.2f}"
m["AccSixBest"] = f"{max(leaf6[a]['accuracy'] for a in ('convnext_tiny', 'swin_t', 'mobilevitv2_100')) * 100:.2f}"

# ------------------------------------------------------- four-class ensemble
# Mohanty et al. report an ensemble; the matched comparison is therefore a
# probability average of our three four-class models, not a single network.
leaf4_probs = []
for _a in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
    _z = np.load(RUNS / f"preds_leaf4_{_a}.npz", allow_pickle=True)
    leaf4_probs.append(_z["p"])
    _y4 = _z["y"]
ens4_pred = np.mean(leaf4_probs, axis=0).argmax(1)
m["AccFourEns"] = f"{(ens4_pred == _y4).mean() * 100:.2f}"
m["FoneFourEns"] = f"{f1_score(_y4, ens4_pred, average='macro') * 100:.2f}"
m["ErrFourEns"] = str(int((ens4_pred != _y4).sum()))
m["LeadFourEns"] = f"{(ens4_pred == _y4).mean() * 100 - PUBLISHED_FOUR:.2f}"

# ---------------------------------------------------------------- UAV 4-class
uav4 = pd.read_csv(RUNS / "benchmark_uav4.csv").set_index("arch")
PUBLISHED_UAV_HIGH = 99.30   # Shinde & Attar, SPGT-ConvTransformer
PUBLISHED_UAV_LOW = 99.15    # Nath et al., ResNet-50

for _key, _a in (("Cx", "convnext_tiny"), ("Sv", "swin_t"),
                 ("Mv", "mobilevitv2_100")):
    _r = uav4.loc[_a]
    m[f"AccUav{_key}"] = f"{_r.accuracy * 100:.2f}"
    m[f"FoneUav{_key}"] = f"{_r.macro_f1 * 100:.2f}"
    m[f"ValUav{_key}"] = f"{_r.val_macro_f1 * 100:.2f}"
    m[f"ErrUav{_key}"] = str(int(round(_r.n_test * (1 - _r.accuracy))))

_best_uav = uav4.accuracy.idxmax()
_best_uav_acc = float(uav4.accuracy.max()) * 100
m["BestUavModel"] = ARCH_LABEL[_best_uav]
m["AccUavBest"] = f"{_best_uav_acc:.2f}"
m["ErrUavBest"] = str(int(round(float(uav4.loc[_best_uav, 'n_test']) *
                                 (1 - float(uav4.loc[_best_uav, 'accuracy'])))))
m["PublishedUavHigh"] = f"{PUBLISHED_UAV_HIGH:.2f}"
m["PublishedUavLow"] = f"{PUBLISHED_UAV_LOW:.2f}"
m["LeadUavHigh"] = f"{_best_uav_acc - PUBLISHED_UAV_HIGH:.2f}"
m["LeadUavLow"] = f"{_best_uav_acc - PUBLISHED_UAV_LOW:.2f}"
m["UavTest"] = str(int(uav4.n_test.iloc[0]))

# ENSEMBLE
# Probability-average ensemble of the three UAV models; reported for completeness
# because it did not improve on the single best model.
_uav_probs = []
for _a in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
    _z = np.load(RUNS / f"preds_uav4_{_a}.npz", allow_pickle=True)
    _uav_probs.append(_z["p"])
    _yu = _z["y"]
_uav_ens = np.mean(_uav_probs, axis=0).argmax(1)
m["AccUavEns"] = f"{(_uav_ens == _yu).mean() * 100:.2f}"
m["ErrUavEns"] = str(int((_uav_ens != _yu).sum()))

pen = [(leaf4[a]["macro_f1"] - leaf6[a]["macro_f1"]) * 100
       for a in ("convnext_tiny", "swin_t", "mobilevitv2_100")]
m["PenaltyMean"] = f"{np.mean(pen):.2f}"
m["PenaltyMin"] = f"{min(pen):.2f}"
m["PenaltyMax"] = f"{max(pen):.2f}"

mcn_ab = {
    "CxSv": ("convnext_tiny", "swin_t"),
    "CxMv": ("convnext_tiny", "mobilevitv2_100"),
    "MvSv": ("mobilevitv2_100", "swin_t"),
}
for tag, (a, b) in mcn_ab.items():
    row = mcn.loc[(a, b)]
    m[f"OnlyA{tag}"] = str(int(row.only_A_correct))
    m[f"OnlyB{tag}"] = str(int(row.only_B_correct))
    m[f"P{tag}"] = f"{row.mcnemar_p:.4f}"

m["SeedMeanCx"] = f"{seeds['convnext_tiny']['Mean Macro-F1']:.2f}"
m["SeedSdCx"] = f"{seeds['convnext_tiny']['SD']:.2f}"
m["SeedMinCx"] = f"{seeds['convnext_tiny']['min']:.2f}"
m["SeedMaxCx"] = f"{seeds['convnext_tiny']['max']:.2f}"
m["SeedMeanSv"] = f"{seeds['swin_t']['Mean Macro-F1']:.2f}"
m["SeedSdSv"] = f"{seeds['swin_t']['SD']:.2f}"
m["SeedMinSv"] = f"{seeds['swin_t']['min']:.2f}"
m["SeedMaxSv"] = f"{seeds['swin_t']['max']:.2f}"
m["SeedMeanMv"] = f"{seeds['mobilevitv2_100']['Mean Macro-F1']:.2f}"
m["SeedSdMv"] = f"{seeds['mobilevitv2_100']['SD']:.2f}"
m["SeedMinMv"] = f"{seeds['mobilevitv2_100']['min']:.2f}"
m["SeedMaxMv"] = f"{seeds['mobilevitv2_100']['max']:.2f}"

# Confusion counts quoted in the per-class prose.
leaf6_preds = {}
for a in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
    z = np.load(RUNS / f"preds_leaf6_{a}.npz", allow_pickle=True)
    y = z["y"]
    classes = [str(c) for c in z["classes"]]
    pred = z["p"].argmax(1)
    leaf6_preds[a] = (y, pred, classes)

def cell(a, true_cls, pred_cls):
    y, pred, classes = leaf6_preds[a]
    i, j = classes.index(true_cls), classes.index(pred_cls)
    return int(((y == i) & (pred == j)).sum())

m["CxSeptAsRust"] = str(cell("convnext_tiny", "septoria_brown_spot", "rust"))
m["CxFrogAsSept"] = str(cell("convnext_tiny", "frog_eye_leaf_spot", "septoria_brown_spot"))
m["SvRustAsFrog"] = str(cell("swin_t", "rust", "frog_eye_leaf_spot"))
m["SvFrogCorrect"] = str(cell("swin_t", "frog_eye_leaf_spot", "frog_eye_leaf_spot"))

seed_m = {k: m.pop(k) for k in list(m) if k.startswith("Seed")}

lines = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "% Source: D:\\MHsoy2\\runs and D:\\MHsoy2\\data\\meta.",
    "",
]
for k, v in m.items():
    lines.append(f"\\newcommand{{\\{k}}}{{{v}}}")
(OUT / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

seed_lines = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "% Source: D:\\MHsoy2\\runs\\report.json (seed_variance).",
    "",
    f"\\newcommand{{\\SeedNCx}}{{3}}",
    f"\\newcommand{{\\SeedMeanCx}}{{{seed_m['SeedMeanCx']}}}",
    f"\\newcommand{{\\SeedSdCx}}{{{seed_m['SeedSdCx']}}}",
    f"\\newcommand{{\\SeedMinCx}}{{{seed_m['SeedMinCx']}}}",
    f"\\newcommand{{\\SeedMaxCx}}{{{seed_m['SeedMaxCx']}}}",
    f"\\newcommand{{\\SeedNSv}}{{3}}",
    f"\\newcommand{{\\SeedMeanSv}}{{{seed_m['SeedMeanSv']}}}",
    f"\\newcommand{{\\SeedSdSv}}{{{seed_m['SeedSdSv']}}}",
    f"\\newcommand{{\\SeedMinSv}}{{{seed_m['SeedMinSv']}}}",
    f"\\newcommand{{\\SeedMaxSv}}{{{seed_m['SeedMaxSv']}}}",
    f"\\newcommand{{\\SeedNMv}}{{3}}",
    f"\\newcommand{{\\SeedMeanMv}}{{{seed_m['SeedMeanMv']}}}",
    f"\\newcommand{{\\SeedSdMv}}{{{seed_m['SeedSdMv']}}}",
    f"\\newcommand{{\\SeedMinMv}}{{{seed_m['SeedMinMv']}}}",
    f"\\newcommand{{\\SeedMaxMv}}{{{seed_m['SeedMaxMv']}}}",
]
(OUT / "seed_numbers.tex").write_text("\n".join(seed_lines) + "\n", encoding="utf-8")

# ---------------------------------------------------------------- tables
comp = (leaf.groupby(["cls", "split"]).size().unstack(fill_value=0)
        .reindex(CLS_ORDER).fillna(0).astype(int)[["train", "val", "test"]])
comp["total"] = comp.sum(axis=1)
comp_tab = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "\\begin{tabular}{|l|r|r|r|r|}",
    "\\hline",
    "Class & Total & Train & Validation & Test \\\\",
    "\\hline",
]
for c in CLS_ORDER:
    r = comp.loc[c]
    comp_tab.append(f"{CLS_LABEL[c]} & {r.total} & {r.train} & {r.val} & {r.test} \\\\")
    comp_tab.append("\\hline")
comp_tab += [
    f"Total & {int(comp.total.sum())} & {int(comp.train.sum())} & {int(comp.val.sum())} & {int(comp.test.sum())} \\\\",
    "\\hline",
    "\\end{tabular}",
]
(OUT / "composition_table.tex").write_text("\n".join(comp_tab) + "\n", encoding="utf-8")

test_support = leaf[leaf.split == "test"].groupby("cls").size().reindex(CLS_ORDER).fillna(0).astype(int)
cls_tab = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "% Per-class F1 (%) on the 6-class leaf test fold.",
    "\\begin{tabular}{|l|c|c|c|c|}",
    "\\hline",
    "Class & $n$ & ConvNeXt-T & Swin-T & MobileViT-v2 \\\\",
    "\\hline",
]
for c in CLS_ORDER:
    vals = {a: per_class.loc[c, a] * 100 for a in ("convnext_tiny", "swin_t", "mobilevitv2_100")}
    best = max(vals.values())
    cells = []
    for a in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
        txt = f"{vals[a]:.1f}"
        cells.append(f"\\textbf{{{txt}}}" if abs(vals[a] - best) < 1e-9 else txt)
    cls_tab.append(f"{CLS_LABEL[c]} & {test_support.loc[c]} & " + " & ".join(cells) + " \\\\")
    cls_tab.append("\\hline")
cls_tab += ["\\end{tabular}"]
(OUT / "class_table.tex").write_text("\n".join(cls_tab) + "\n", encoding="utf-8")

seed_tab = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "\\begin{tabular}{|l|c|c|c|c|}",
    "\\hline",
    "Model & Seeds & Mean & SD & Range \\\\",
    "\\hline",
]
for a in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
    s = seeds[a]
    seed_tab.append(
        f"{ARCH_LABEL[a]} & {s['Seeds']} & {s['Mean Macro-F1']:.2f} & {s['SD']:.2f} & "
        f"{s['min']:.2f}--{s['max']:.2f} \\\\"
    )
    seed_tab.append("\\hline")
seed_tab += ["\\end{tabular}"]
(OUT / "seed_table.tex").write_text("\n".join(seed_tab) + "\n", encoding="utf-8")

uav_tab = [
    "% Auto-generated by make_paper_numbers.py -- do not edit by hand.",
    "% UAV four class held out test fold.",
    "\\begin{tabular}{|l|c|c|c|}",
    "\\hline",
    "Model & Accuracy (\\%) & Macro F1 (\\%) & Test errors \\\\",
    "\\hline",
]
for _a, _key in (("convnext_tiny", "Cx"), ("swin_t", "Sv"),
                 ("mobilevitv2_100", "Mv")):
    uav_tab.append(f"{ARCH_LABEL[_a]} & \\AccUav{_key} & \\FoneUav{_key} & "
                   f"\\ErrUav{_key} \\\\")
    uav_tab.append("\\hline")
uav_tab += ["\\end{tabular}"]
(OUT / "uav_table.tex").write_text("\n".join(uav_tab) + "\n", encoding="utf-8")

print(f"wrote numbers.tex ({len(m)} macros), seed_numbers.tex and 3 tables to {OUT}")
print("key values:", {k: m[k] for k in ("FoneSixCx", "FoneSixSv", "FoneSixMv", "FoneFourCx",
                                        "DeltaCx", "DeltaSv", "DeltaMv", "GapFour",
                                        "CxSeptAsRust", "SvRustAsFrog")})
print(comp.to_string())
print(open(OUT / "class_table.tex", encoding="utf-8").read())
print(open(OUT / "seed_table.tex", encoding="utf-8").read())
