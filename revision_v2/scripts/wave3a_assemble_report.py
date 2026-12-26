import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
OUT = ROOT / "WAVE3A_CV_HNSR_REPORT.txt"

p14 = json.loads((RES / "wave3a_part1_part4_summary.json").read_text(encoding="utf-8"))
cv_df = pd.read_csv(RES / "cv_core_all_runs.csv")
cv_stats = json.loads((RES / "cv_core_stats.json").read_text(encoding="utf-8"))
hnsr_df = pd.read_csv(RES / "cv_hnsr_5fold.csv")
hnsr_stats = json.loads((RES / "cv_hnsr_stats.json").read_text(encoding="utf-8"))

lines = []
def add(s=""):
    lines.append(str(s))

n_reused = int(cv_df["Reused"].sum())
n_new = int((~cv_df["Reused"]).sum())
tot_min = (cv_df["Train_s"].sum() + hnsr_df["Train_s"].sum() + p14["lr1e4"]["train_s"]) / 60.0

add("=" * 80)
add("WAVE 3A: 5-FOLD x 3-SEED CV, FULL 5-FOLD HNSR & STATISTICAL PROOF REPORT")
add("=" * 80)
add(f"Runtime_Summary: Total_Train_Minutes={tot_min:.2f}m | CV_Runs_Reused={n_reused}, Newly_Trained={n_new} | HNSR_Runs=10 (2 reused F0, 8 new)")
add("")

add("SECTION 1: CONVNEXT-V2-TINY DIAGNOSTIC (HEAD AUDIT + LR=3e-4 vs LR=1e-4)")
ha = p14["head_audit"]
add(f"  Head_Audit: total={ha['total_params']:,}, head={ha['head_params']:,}, grn={ha['grn_params']:,}, norm={ha['norm_params']:,}")
add(f"    frozen_trainable={ha['frozen_trainable']:,}, unfrozen_trainable={ha['unfrozen_trainable']:,}, head_replacement_ok={ha['head_replacement_ok']}")
add(f"  LR=3e-4 (Wave 2): ValF1={p14['lr3e4']['val_f1']:.2f}%, TestAcc={p14['lr3e4']['test_acc']:.2f}%, TestMacroF1={p14['lr3e4']['test_f1']:.2f}%")
add(f"  LR=1e-4 (Wave 3A): ValF1={p14['lr1e4']['val_f1']:.2f}%, TestAcc={p14['lr1e4']['test_acc']:.2f}%, TestMacroF1={p14['lr1e4']['test_f1']:.2f}% ({p14['lr1e4']['train_s']:.1f}s)")
add("")

add("SECTION 2: 5-FOLD x 3-SEED CORE BENCHMARK SUMMARY")
add("  Per-Fold Seed-Averaged (Mean across 3 seeds):")
add("  Fold | Arch | Acc% | MacroF1_6% | MacroF1_5Dis% | HealthyF1% | SeptoriaF1% | FrogEyeF1%")
f_grp = cv_df.groupby(["Fold", "Arch"])[["Test_Acc", "Test_MacroF1_6", "Test_MacroF1_5Dis", "Healthy_F1", "Septoria_F1", "FrogEye_F1"]].mean().reset_index()
for _, r in f_grp.iterrows():
    add(f"  F{int(r['Fold'])} | {r['Arch']} | {r['Test_Acc']:.2f} | {r['Test_MacroF1_6']:.2f} | {r['Test_MacroF1_5Dis']:.2f} | {r['Healthy_F1']:.2f} | {r['Septoria_F1']:.2f} | {r['FrogEye_F1']:.2f}")

add("  5-Fold Mean+/-SD & 15-Run Mean+/-SD:")
for arch, d in cv_stats["per_model_5fold"].items():
    add(
        f"  {arch}: 5Fold_Acc={d['acc_5fold_mean']:.2f}+/-{d['acc_5fold_sd']:.2f}%, "
        f"5Fold_F1={d['f1_5fold_mean']:.2f}+/-{d['f1_5fold_sd']:.2f}%, "
        f"5Fold_5DisF1={d['f1_5dis_5fold_mean']:.2f}+/-{d['f1_5dis_5fold_sd']:.2f}%, "
        f"15Run_F1={d['f1_15run_mean']:.2f}+/-{d['f1_15run_sd']:.2f}%"
    )

add("  Pooled OOF (N=2,769) per Seed with 95% Bootstrap CI:")
for k, d in cv_stats["oof_bootstrap"].items():
    add(f"  {k}: Acc={d['acc']:.2f}% [{d['acc_ci95'][0]:.2f}, {d['acc_ci95'][1]:.2f}], MacroF1={d['f1']:.2f}% [{d['f1_ci95'][0]:.2f}, {d['f1_ci95'][1]:.2f}]")
add("")

add("SECTION 3: FORMAL STATISTICAL TESTS")
fn = cv_stats["friedman_nemenyi"]
add(f"  Friedman Test (5 fold blocks, k=3): chi2={fn['chi2']:.4f}, p={fn['p_value']:.4g} | Nemenyi CD(0.05)={fn['nemenyi_CD_005']:.3f} | MeanRanks={fn['mean_ranks']}")
add("  Nadeau-Bengio Variance-Corrected Paired t-Test (J=15, df=14, Holm-adjusted):")
for item in cv_stats["nadeau_bengio"]:
    add(f"    {item['pair']}: diff={item['mean_diff']:+.2f}pp, t={item['t_stat']:.3f}, p_raw={item['p_raw']:.4g}, p_holm={item['p_holm']:.4g}")
add("  Pooled OOF (N=2,769) Exact McNemar per Seed (Bonferroni alpha=0.0167):")
for s, pairs in cv_stats["oof_mcnemar"].items():
    for pair, d in pairs.items():
        add(f"    {s} {pair}: p={d['p']:.4g} (n01={d['n01']}, n10={d['n10']})")
add("")

add("SECTION 4: FULL OOF (N=2,769) CALIBRATION & CONFIDENT LEARNING LABEL-NOISE AUDIT")
for arch, d in cv_stats["per_model_5fold"].items():
    add(f"  {arch}: ECE {d['ece_raw_mean']:.4f} -> {d['ece_cal_mean']:.4f} | NLL {d['nll_raw_mean']:.4f} -> {d['nll_cal_mean']:.4f}")
cl = cv_stats["oof_confident_learning"]
add(f"  OOF Confident Learning (3 arch x 3 seeds, N={cl['n_total']}): Disputed={cl['total_disputed']} ({cl['pct_disputed']:.2f}%)")
add(f"  Per-class dispute rate: {cl['per_class_rate']}")
add(f"  Top 10 confusion pairs: {cl['top_10_pairs']}")
add("")

add("SECTION 5: FULL 5-FOLD HNSR (448x448) RESULTS & PAIRED SIGNIFICANCE TESTS")
for arch in ["convnext_tiny", "mobilevitv2_100"]:
    sub = hnsr_df[hnsr_df["Arch"] == arch]
    st = hnsr_stats[arch]
    add(
        f"  {arch} (5-Fold Mean+/-SD): Base Acc={sub['Base_Acc'].mean():.2f}+/-{sub['Base_Acc'].std(ddof=1):.2f}%, F1={sub['Base_MacroF1'].mean():.2f}+/-{sub['Base_MacroF1'].std(ddof=1):.2f}% "
        f"-> HNSR Acc={sub['HNSR_Acc'].mean():.2f}+/-{sub['HNSR_Acc'].std(ddof=1):.2f}%, F1={sub['HNSR_MacroF1'].mean():.2f}+/-{sub['HNSR_MacroF1'].std(ddof=1):.2f}%"
    )
    add(
        f"    Necrotic F1s: Rust {sub['Base_Rust_F1'].mean():.2f}->{sub['HNSR_Rust_F1'].mean():.2f}%, "
        f"Sept {sub['Base_Septoria_F1'].mean():.2f}->{sub['HNSR_Septoria_F1'].mean():.2f}%, "
        f"Frog {sub['Base_FrogEye_F1'].mean():.2f}->{sub['HNSR_FrogEye_F1'].mean():.2f}% | "
        f"ECE_Cal {sub['Base_ECE_Cal'].mean():.4f}->{sub['HNSR_ECE_Cal'].mean():.4f}"
    )
    add(
        f"    Pooled OOF (N={st['oof_n']}): BaseAcc={st['oof_base_acc']:.2f}% -> HNSRAcc={st['oof_hnsr_acc']:.2f}%, "
        f"McNemar p={st['oof_mcnemar_p']:.4g} (n01={st['n01_hnsr_only']}, n10={st['n10_base_only']})"
    )
    add(f"    Nadeau-Bengio 5-Fold (df=4): {st['nadeau_bengio_5fold']}")
add("")

add("SECTION 6: EXTERNAL DATASET AVAILABILITY CHECK FOR WAVE 3B")
add(f"  Local_Hits: {p14['external_local_hits'] if p14['external_local_hits'] else 'NONE_FOUND'}")
add(f"  Internet_Reachability: {p14['external_internet_ok']} ({p14['external_internet_msg']})")
add("")

add("SECTION 7: SAVED ARTIFACTS LIST & ANY ERRORS/WARNINGS")
for fn in ["cv_core_all_runs.csv", "cv_core_stats.json", "oof_2769_label_noise_candidates.csv", "cv_hnsr_5fold.csv", "cv_hnsr_stats.json", "wave3a_part1_part4_summary.json"]:
    fp = RES / fn
    if fp.exists():
        add(f"  revision_v2/results/{fn} ({fp.stat().st_size} B)")
add("=" * 80)

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"PATH: {OUT}")
print(f"SIZE_BYTES: {OUT.stat().st_size}")
print(f"LINE_COUNT: {len(lines)}")
