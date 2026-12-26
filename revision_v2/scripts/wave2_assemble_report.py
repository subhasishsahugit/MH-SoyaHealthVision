import json
from pathlib import Path
import pandas as pd

ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
OUT = ROOT / "WAVE2_EXPERIMENTS_REPORT.txt"

pA = json.loads((RES / "wave2_partA_summary.json").read_text(encoding="utf-8"))
pB = json.loads((RES / "wave2_partB_summary.json").read_text(encoding="utf-8"))
pC = json.loads((RES / "wave2_partC_summary.json").read_text(encoding="utf-8"))
pD = json.loads((RES / "wave2_partD_summary.json").read_text(encoding="utf-8"))

lines = []
def add(s=""):
    lines.append(str(s))

total_s = sum(r.get("train_s", 0.0) for r in pB) + pC["cbfocal"].get("train_s", 0.0) + pC["acqinv"].get("train_s", 0.0) + sum(r.get("train_s", 0.0) for r in pD)

add("=" * 80)
add("WAVE 2 CORE GPU EXPERIMENTS & FORENSIC FOLLOW-UP REPORT")
add("=" * 80)
add(f"Runtime_Summary: Total_Train_Minutes={total_s/60.0:.2f}m | GPU=NVIDIA GeForce RTX 4050 Laptop GPU | Resumable=True")
add("")

add("SECTION 1: FULL 2,769-IMAGE EXIF HARDWARE & FIRMWARE CENSUS")
for l in pA["a1"]:
    add(f"  {l}")
add("")

add("SECTION 2: COMPLETE 10-ROW SHORTCUT STRESS TABLE (WITH HEALTHY PRECISION, RECALL & F1)")
st_df = pd.read_csv(RES / "shortcut_stress_full_metrics.csv")
add("  Perturbation | Arch | Acc% | MacroF1_6% | MacroF1_5Dis% | H_Rec% | H_Prec% | H_F1%")
for _, r in st_df.iterrows():
    add(f"  {r['perturbation']} | {r['arch']} | {r['acc']:.2f} | {r['macro_f1_6']:.2f} | {r['macro_f1_5dis']:.2f} | {r['healthy_recall']:.2f} | {r['healthy_precision']:.2f} | {r['healthy_f1']:.2f}")
add("")

add("SECTION 3: SWIN-TINY GRAD-CAM ORIENTATION AUDIT")
for l in pA["a3"]:
    add(f"  {l}")
add("")

add("SECTION 4: SPLIT-PROTOCOL LEAKAGE ABLATION & LEAF5 RESULTS (TABLE 13)")
add("  Protocol | Arch | Acc% | MacroF1% | 5Dis_F1% | H_F1% | MCC | ECE_Cal | Errors/N")
for r in pB:
    hf1 = f"{r['per_cls_f1'].get('healthy', 0.0):.2f}" if "healthy" in r["per_cls_f1"] else "N/A"
    d5 = f"{r['test_5dis_f1']:.2f}" if r["test_5dis_f1"] is not None else "N/A"
    add(f"  {r['task_protocol']} | {r['arch']} | {r['test_acc']:.2f} | {r['test_f1']:.2f} | {d5} | {hf1} | {r['mcc']:.4f} | {r['ece_cal']:.4f} | {r['errors']}/{r['n_test']}")
add("")

add("SECTION 5: HNSR 448x448 SPECIALIST & ABLATION RESULTS (SECTION 5.6)")
for r in pC["hnsr"]:
    add(
        f"  HNSR ({r['arch']}, A={r['model_a_mode']}): Spec3_Acc={r['spec_3cls_acc']:.2f}%, Spec3_F1={r['spec_3cls_f1']:.2f}% | "
        f"Base6 Acc={r['base_acc']:.2f}%, F1={r['base_f1']:.2f}% -> HNSR6 Acc={r['hnsr_acc']:.2f}%, F1={r['hnsr_f1']:.2f}% | "
        f"Rust={r['rust_f1']:.2f}%, Sept={r['septoria_f1']:.2f}%, Frog={r['frogeye_f1']:.2f}% | "
        f"MCC={r['mcc']:.4f}, ECE={r['ece']:.4f}, McNemar_p={r['mcnemar_p']:.4g} (n01={r['n01_improved']}, n10={r['n10_regressed']})"
    )
for tag, r in [("Ablation1_CBFocal", pC["cbfocal"]), ("Ablation2_AcqInv", pC["acqinv"])]:
    add(
        f"  {tag} ({r['arch']}): Acc={r['test_acc']:.2f}%, MacroF1={r['test_f1']:.2f}%, "
        f"5Dis_F1={r['test_5dis_f1']:.2f}%, MCC={r['mcc']:.4f}, ECE_Cal={r['ece_cal']:.4f}"
    )
add("  AcqInv Stress Test (Clean + 9 Perturbations):")
for r in pC["acq_stress"]:
    add(f"    {r['perturbation']}: Acc={r['acc']:.2f}%, F1_6={r['macro_f1_6']:.2f}%, F1_5Dis={r['macro_f1_5dis']:.2f}%, H_Rec={r['healthy_recall']:.2f}%, H_F1={r['healthy_f1']:.2f}%")
add("")

add("SECTION 6: 6 ADDITIONAL BASELINES LEADERBOARD ON FOLD 0")
add("  Model | Res | ParamsM | Train_s | VRAM_GB | ValF1% | Acc% | F1_6% | F1_5D% | H_F1% | Sept_F1% | Frog_F1% | MCC | Kappa | AUC | ECE_R | ECE_C | FP16_ms | McNemar_p")
for r in pD:
    add(
        f"  {r['short_name']} ({r['timm_name']}) | {r['resolution']} | {r['params_M']:.2f} | {r['train_s']:.1f} | {r['peak_vram_gb']:.2f} | "
        f"{r['val_f1']:.2f} | {r['test_acc']:.2f} | {r['test_f1']:.2f} | {r['test_5dis_f1']:.2f} | "
        f"{r['healthy_f1']:.2f} | {r['septoria_f1']:.2f} | {r['frogeye_f1']:.2f} | "
        f"{r['mcc']:.4f} | {r['kappa']:.4f} | {r['auc']:.4f} | {r['ece_raw']:.4f} | {r['ece_cal']:.4f} | "
        f"{r['fp16_b1_ms']:.2f} | {r['mcnemar_p_vs_convnext']:.4g}"
    )
add("")

add("SECTION 7: SAVED ARTIFACTS LIST & ANY ERRORS/WARNINGS")
for sub in [RES, ROOT / "revision_v2" / "wave2_runs"]:
    if sub.exists():
        for f in sorted(sub.rglob("*")):
            if f.is_file() and f.suffix in {".csv", ".json", ".pt", ".npz"}:
                add(f"  {f.relative_to(ROOT)} ({f.stat().st_size} B)")
add("=" * 80)

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"PATH: {OUT}")
print(f"SIZE_BYTES: {OUT.stat().st_size}")
print(f"LINE_COUNT: {len(lines)}")
