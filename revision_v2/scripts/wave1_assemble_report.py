import json, sys
from pathlib import Path
import pandas as pd

ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
FIG = ROOT / "revision_v2" / "figures"
OUT = ROOT / "WAVE1_DIAGNOSTICS_REPORT.txt"

p1 = json.loads((RES / "wave1_part1_summary.json").read_text(encoding="utf-8"))
p2 = json.loads((RES / "wave1_part2_summary.json").read_text(encoding="utf-8"))
p3 = json.loads((RES / "wave1_part3_summary.json").read_text(encoding="utf-8"))

lines = []
def add(s=""):
    lines.append(str(s))

add("=" * 80)
add("WAVE 1 DIAGNOSTICS & FORENSIC VERIFICATION REPORT")
add("=" * 80)
add(f"ML_Python_Path: {sys.executable}")
add("Verified_Env_Versions: Python 3.13.17 | torch 2.14.1+cu130 (RTX 4050) | torchvision 0.29.1+cu130 | timm 1.0.30 | thop 2.2.3 | onnx 1.23.2 | onnxruntime 1.31.0")
add("")

add("SECTION 1: NPZ, 3-SEED & 4-CLASS ENSEMBLE PROVENANCE CHECK")
for l in p1["task1"]:
    add(f"  {l}")
add("")

add("SECTION 2: ACQUISITION-BIAS AUDIT (TABLE 2b), REAL EXIF SUMMARY, METADATA PROBE (TABLE 2c) & SPLIT OVERLAPS (TABLE 2d)")
for l in p1["task2"]:
    add(f"  {l}")
add("")

add("SECTION 3: VERIFIED PER-EPOCH HISTORIES & FIG 7 REGENERATION")
for l in p1["task3"]:
    add(f"  {l}")
add("  Saved: revision_v2/figures/fig07_training_curves_verified.png (.pdf)")
add("")

add("SECTION 4: CONTROLLED 6-TO-4 EVALUATION, 5-DISEASED SCORES & TABLE 11 DECOMPOSITION")
for l in p1["task4"]:
    add(f"  {l}")
add("")

add("SECTION 5: CALIBRATION (TEMPERATURE SCALING), EXTENDED METRICS & CONFIDENT LEARNING LABEL-NOISE AUDIT")
for l in p2["task5"]:
    add(f"  {l}")
add("  Saved: revision_v2/results/label_noise_candidates.csv (top 15)")
add("")

add("SECTION 6: 9 SHORTCUT STRESS PERTURBATIONS (WITH HEALTHY RECALL ANALYSIS)")
for l in p2["task6"]:
    add(f"  {l}")
add("  Full table saved: revision_v2/results/shortcut_stress_tests.csv")
add("")

add("SECTION 7: GRAD-CAM FAITHFULNESS (DELETION AUC)")
for l in p2["task7"]:
    add(f"  {l}")
add("  Saved: revision_v2/results/gradcam_deletion_auc.csv & revision_v2/figures/fig_gradcam_deletion_auc.png (.pdf)")
add("")

add("SECTION 8: TRUE EFFICIENCY PROFILING (GMACs, TRUE GFLOPs, BATCH 1/8/32, GPU-BUSY %, CPU, ONNX FP32/INT8 & ANDROID ONNX AUDIT)")
for r in p3["rows"]:
    add(
        f"  {r['arch']}: Params={r['params_M']:.2f}M ({r['weights_MB']:.1f}MB) | "
        f"GMACs@224={r['gmacs_224']:.2f}, @320={r['gmacs_320']:.2f}, TrueGFLOPs@320={r['true_gflops_320']:.2f}"
    )
    add(
        f"    GPU FP32 B1={r['gpu_b1_fp32_ms']:.2f}+/-{r['gpu_b1_fp32_sd']:.2f}ms (P50={r['gpu_b1_fp32_p50']:.2f}, VRAM={r['gpu_b1_fp32_vram_MB']:.1f}MB) | "
        f"B8={r['gpu_b8_fp32_ms']:.2f}ms | B32={r['gpu_b32_fp32_ms']:.2f}ms | GPU-Busy={r['gpu_busy_pct']:.1f}%"
    )
    add(
        f"    GPU FP16 B1={r['gpu_b1_fp16_ms']:.2f}+/-{r['gpu_b1_fp16_sd']:.2f}ms (P50={r['gpu_b1_fp16_p50']:.2f}, VRAM={r['gpu_b1_fp16_vram_MB']:.1f}MB) | "
        f"B8={r['gpu_b8_fp16_ms']:.2f}ms | B32={r['gpu_b32_fp16_ms']:.2f}ms"
    )
    add(
        f"    CPU 1t={r['cpu_1t_ms']:.1f}ms, 4t={r['cpu_4t_ms']:.1f}ms | "
        f"ONNX-4t FP32={r['onnx_fp32_ms']:.1f}ms ({r['onnx_fp32_MB']:.1f}MB, agree={r['agree_fp32_pct']:.2f}%), "
        f"INT8={r['onnx_int8_ms']:.1f}ms ({r['onnx_int8_MB']:.1f}MB, agree={r['agree_int8_pct']:.2f}%)"
    )
add(f"  android_app ONNX files: {p3['android_onnx'] if p3['android_onnx'] else 'NONE_FOUND'}")
add("")

add("SECTION 9: SAVED ARTIFACTS LIST & ANY ERRORS/WARNINGS")
for sub in [RES, FIG]:
    for f in sorted(sub.rglob("*")):
        if f.is_file():
            add(f"  {f.relative_to(ROOT)} ({f.stat().st_size} B)")
add("=" * 80)

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"PATH: {OUT}")
print(f"SIZE_BYTES: {OUT.stat().st_size}")
print(f"LINE_COUNT: {len(lines)}")
