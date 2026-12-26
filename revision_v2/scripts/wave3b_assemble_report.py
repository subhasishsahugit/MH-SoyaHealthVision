import json
from pathlib import Path
import pandas as pd

ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
OUT = ROOT / "WAVE3B_REVIEWER_KILLER_REPORT.txt"

p1 = json.loads((RES / "wave3b_part1_summary.json").read_text(encoding="utf-8"))
p2 = json.loads((RES / "wave3b_part2_summary.json").read_text(encoding="utf-8"))
sess_df = pd.read_csv(RES / "cv_session_all_runs.csv")
sess_st = json.loads((RES / "cv_session_stats.json").read_text(encoding="utf-8"))

lines = []
def add(s=""):
    lines.append(str(s))

n_reused = int(sess_df["Reused"].sum())
n_new = int((~sess_df["Reused"]).sum())
tot_min = (sess_df["Train_s"].sum() + sum(r["train_s"] for r in p2["runs"])) / 60.0

add("=" * 80)
add("WAVE 3B: REVIEWER-KILLER EXPERIMENTS REPORT")
add("=" * 80)
add(f"Runtime_Summary: Total_Train_Minutes={tot_min:.2f}m | SessionCV_Reused={n_reused}, Newly_Trained={n_new} | Part2_Runs=6")
add("")

add("SECTION 1: CROSS-CLASS DUPLICATE & NEAR-DUPLICATE LABEL-CONFLICT AUDIT (ALL RAW IMAGES)")
for tkey in ["dup_leaf", "dup_uav"]:
    d = p1[tkey]
    add(f"  {d['task']} (N={d['n_images']}): Exact_SHA256_Groups={d['exact_groups']} (pairs={d['exact_pairs']}), SameCls={d['exact_same_cls_groups']}, Conflicting={len(d['exact_conflict_groups'])}")
    if d["exact_conflict_groups"]:
        for cg in d["exact_conflict_groups"][:10]:
            add(f"    SHA_CONFLICT: {cg}")
    add(f"    dHash<=4 Clusters={d['dhash4_clusters']} (Same={d['dhash4_same']}, Conflicting={len(d['dhash4_conflicts'])})")
    for c in d["dhash4_conflicts"][:8]:
        add(f"      dHash<=4 Conflict: {c}")
    add(f"    dHash<=8 Clusters={d['dhash8_clusters']} (Same={d['dhash8_same']}, Conflicting={len(d['dhash8_conflicts'])})")
    for c in d["dhash8_conflicts"][:8]:
        add(f"      dHash<=8 Conflict: {c}")
add("")

add("SECTION 2: 5-FOLD CALIBRATED RESIDUAL-HNSR FUSION RESULTS (N=2,769 OOF + MCNEMAR + NADEAU-BENGIO)")
for arch, st in p1["res_hnsr"].items():
    b = st["5fold_base"]
    rn = st["5fold_res_nll"]
    rf = st["5fold_res_f1"]
    add(f"  {arch}:")
    add(f"    Baseline 5-Fold: Acc={b['acc']:.2f}+/-{b['acc_sd']:.2f}%, F1={b['f1']:.2f}+/-{b['f1_sd']:.2f}%, ECE={b['ece']:.4f}")
    add(f"    ResHNSR (Val-NLL opt) 5-Fold: Acc={rn['acc']:.2f}+/-{rn['acc_sd']:.2f}%, F1={rn['f1']:.2f}+/-{rn['f1_sd']:.2f}%, Rust={rn['rust']:.2f}%, Sept={rn['sept']:.2f}%, Frog={rn['frog']:.2f}%, ECE={rn['ece']:.4f}")
    add(f"    ResHNSR (Val-F1 opt)  5-Fold: Acc={rf['acc']:.2f}+/-{rf['acc_sd']:.2f}%, F1={rf['f1']:.2f}+/-{rf['f1_sd']:.2f}%, Rust={rf['rust']:.2f}%, Sept={rf['sept']:.2f}%, Frog={rf['frog']:.2f}%, ECE={rf['ece']:.4f}")
    add(f"    Pooled OOF (N={st['oof_n']}): BaseF1={st['oof_base']['f1']:.2f}% | ResNLL_F1={st['oof_res_nll']['f1']:.2f}% (McNemar p={st['oof_res_nll']['mcnemar_p']:.4g}, n01={st['oof_res_nll']['n01']}, n10={st['oof_res_nll']['n10']}) | ResF1_F1={st['oof_res_f1']['f1']:.2f}% (McNemar p={st['oof_res_f1']['mcnemar_p']:.4g}, n01={st['oof_res_f1']['n01']}, n10={st['oof_res_f1']['n10']})")
    add(f"    Nadeau-Bengio 5-Fold (df=4): NLL-opt={st['nb_nll_opt']} | F1-opt={st['nb_f1_opt']}")
add("")

add("SECTION 3: ZERO-SHOT EXTERNAL VALIDATION")
add(f"  C:\\Users\\NITRO\\MHsoy2_assets: {p1['mhsoy2_assets_count']} files (pre-rendered PNG figures/slide_previews only)")
ext = p1["external"]
for ds, m in ext["meta"].items():
    add(f"  Dataset {ds}: {m}")
for ds, ex in ext["exif"].items():
    add(f"  EXIF {ds}: {ex}")
for ds, models_res in ext["eval"].items():
    add(f"  --- Eval on {ds} ---")
    for mname, r in models_res.items():
        add(
            f"    {mname} (n={r['n']}): UnconAcc={r['unconstrained_acc']:.2f}%, ExtHealthyRec={r['ext_healthy_recall']}, "
            f"MapAcc={r['mapped_acc']:.2f}%, MapF1={r['mapped_macro_f1']:.2f}%, ECE={r['mapped_ece_raw']:.4f}->{r['mapped_ece_cal']:.4f}, NLL={r['mapped_nll_cal']:.4f}"
        )
        add(f"      HealthyPredBreakdown={r['healthy_pred_breakdown']} | PerClassRec={r['mapped_per_class_recall']}")
add("")

add("SECTION 4: SHORTCUT-REMOVAL & BACKGROUND-ONLY PROBE RESULTS")
add(f"  Metadata GBDT on 1:1 Re-encoded 320x320 (w,h,ar,bytes,bpp): {p2['gbdt_reencode']}")
add("  Leaf Mask Coverage % per class:")
for c, cv in p2["mask_coverage"].items():
    add(f"    {c} (n={cv['n']}): mean_cov={cv['mean_cov_pct']:.1f}%, fallbacks={cv['fallback_count']}")
add("  Zero-shot Clean Checkpoints on Leaf-Only Test:")
for arch, r in p2["zeroshot_clean_on_leafonly"].items():
    add(f"    {arch}: Acc={r['acc']:.2f}%, F1_6={r['macro_f1_6']:.2f}%, F1_5D={r['macro_f1_5dis']:.2f}%, H_F1={r['healthy_f1']:.2f}% (P={r['healthy_prec']:.2f}%, R={r['healthy_rec']:.2f}%)")
add("  Freshly Trained Models (Re-encode 1:1 vs Leaf-Only vs BG-Only):")
for r in p2["runs"]:
    add(f"    {r['run_name']}: Acc={r['acc']:.2f}%, F1_6={r['macro_f1_6']:.2f}%, F1_5D={r['macro_f1_5dis']:.2f}%, H_F1={r['healthy_f1']:.2f}% (P={r['healthy_prec']:.2f}%, R={r['healthy_rec']:.2f}%) | ValF1={r['val_f1']:.2f}%")
add("")

add("SECTION 5: FULL 5-FOLD x 3-SEED SESSION-BLOCKED CV SUMMARY")
add("  Fold Split & 0.00% Overlap Verification:")
for fc in sess_st["fold_checks"]:
    add(f"    Fold {fc['fold']}: Train={fc['n_train']}, Val={fc['n_val']}, Test={fc['n_test']}, Overlap={fc['overlap_pct']:.2f}%")
add("  Per-Fold Seed-Averaged (Mean across 3 seeds):")
f_grp = sess_df.groupby(["Fold", "Arch"])[["Test_Acc", "Test_MacroF1_6", "Test_MacroF1_5Dis", "Healthy_F1", "Septoria_F1", "FrogEye_F1"]].mean().reset_index()
for _, r in f_grp.iterrows():
    add(f"    F{int(r['Fold'])} | {r['Arch']} | Acc={r['Test_Acc']:.2f}% | F1_6={r['Test_MacroF1_6']:.2f}% | F1_5D={r['Test_MacroF1_5Dis']:.2f}% | H_F1={r['Healthy_F1']:.2f}% | Sept={r['Septoria_F1']:.2f}% | Frog={r['FrogEye_F1']:.2f}%")
add("  5-Fold Mean+/-SD & 15-Run Mean+/-SD:")
for arch, d in sess_st["per_model_5fold"].items():
    add(f"    {arch}: 5Fold_Acc={d['acc_5fold_mean']:.2f}+/-{d['acc_5fold_sd']:.2f}%, 5Fold_F1={d['f1_5fold_mean']:.2f}+/-{d['f1_5fold_sd']:.2f}%, 5Fold_5Dis={d['f1_5dis_5fold_mean']:.2f}+/-{d['f1_5dis_5fold_sd']:.2f}%, 5Fold_HealthyF1={d['healthy_f1_5fold_mean']:.2f}+/-{d['healthy_f1_5fold_sd']:.2f}%, 15Run_F1={d['f1_15run_mean']:.2f}+/-{d['f1_15run_sd']:.2f}%, ECE={d['ece_raw_mean']:.4f}->{d['ece_cal_mean']:.4f}")
add("  Pooled OOF (N=2,769) per Seed with 95% Bootstrap CI:")
for k, d in sess_st["oof_bootstrap"].items():
    add(f"    {k}: Acc={d['acc']:.2f}% [{d['acc_ci95'][0]:.2f}, {d['acc_ci95'][1]:.2f}], F1={d['f1']:.2f}% [{d['f1_ci95'][0]:.2f}, {d['f1_ci95'][1]:.2f}]")
add("")

add("SECTION 6: SESSION-BLOCKED STATISTICAL TESTS & GROUP-vs-SESSION LEAKAGE DROP (RQ2 PROOF)")
fn = sess_st["friedman_nemenyi"]
add(f"  Session Friedman Test: chi2={fn['chi2']:.4f}, p={fn['p_value']:.4g} | CD(0.05)={fn['nemenyi_CD_005']:.3f} | MeanRanks={fn['mean_ranks']}")
add("  Session Nadeau-Bengio (J=15, df=14, Holm-adjusted):")
for it in sess_st["nadeau_bengio"]:
    add(f"    {it['pair']}: diff={it['mean_diff']:+.2f}pp, t={it['t_stat']:.3f}, p_raw={it['p_raw']:.4g}, p_holm={it['p_holm']:.4g}")
add("  Group-vs-Session RQ2 Leakage Drop across ALL 5 Folds x 3 Seeds:")
for arch, d in sess_st["group_vs_session_rq2"].items():
    add(f"    {arch}: GroupF1={d['group_5fold_f1']:.2f}% vs SessionF1={d['session_5fold_f1']:.2f}% (Drop={d['drop_f1_pp']:+.2f}pp, p={d['fold_paired_p_f1']:.4g}) | 5Dis: {d['group_5fold_5dis']:.2f}%->{d['session_5fold_5dis']:.2f}% ({d['drop_5dis_pp']:+.2f}pp, p={d['fold_paired_p_5dis']:.4g}) | HealthyF1: {d['group_5fold_healthy']:.2f}%->{d['session_5fold_healthy']:.2f}% ({d['drop_healthy_pp']:+.2f}pp, p={d['fold_paired_p_healthy']:.4g})")
    add(f"      Pooled OOF McNemar per Seed: {d['oof_mcnemar_per_seed']}")
add("")

add("SECTION 7: SAVED ARTIFACTS LIST & ANY ERRORS/WARNINGS")
for fn_r in ["wave3b_part1_summary.json", "cv_residual_hnsr_5fold.csv", "cv_residual_hnsr_stats.json", "wave3b_part2_shortcut_removal.csv", "wave3b_part2_summary.json", "cv_session_all_runs.csv", "cv_session_stats.json"]:
    fp = RES / fn_r
    if fp.exists():
        add(f"  revision_v2/results/{fn_r} ({fp.stat().st_size} B)")
if (ROOT / "revision_v2" / "figures" / "fig_leaf_mask_sanity.png").exists():
    add("  revision_v2/figures/fig_leaf_mask_sanity.png")
add("=" * 80)

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"PATH: {OUT}")
print(f"SIZE_BYTES: {OUT.stat().st_size}")
print(f"LINE_COUNT: {len(lines)}")
