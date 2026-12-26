import json, gc
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import timm

from wave2_train_lib import (
    ROOT, DEVICE, run_training_job, build_any_model, mcnemar_exact
)

RES = ROOT / "revision_v2" / "results"
OUT_DIR = ROOT / "revision_v2" / "wave2_runs" / "partD"

splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]

# Reference primary convnext_tiny Fold-0 predictions from Wave 1
d_ref = np.load(RES / "logits_cal_leaf6_convnext_tiny.npz", allow_pickle=True)
yt_ref = d_ref["y_true"]
yp_ref = np.argmax(d_ref["probs_raw"], axis=1)

# 6 baselines: (short_name, timm_candidates, resolution)
BASELINES = [
    ("resnet50", ["resnet50"], 320),
    ("efficientnet_b0", ["efficientnet_b0"], 320),
    ("vit_small_patch16_224", ["vit_small_patch16_224"], 224),
    ("deit_small_patch16_224", ["deit_small_patch16_224"], 224),
    ("convnextv2_tiny", ["convnextv2_tiny.fcmae_ft_in1k", "convnextv2_tiny"], 320),
    ("maxvit_tiny_tf_224", ["maxvit_tiny_tf_224"], 224),
]

def bench_fp16_b1(arch, res_px):
    ckpt = torch.load(OUT_DIR / f"base_{arch}_best.pt", map_location="cpu", weights_only=False)["model"]
    m, _ = build_any_model(arch, len(LEAF6_CLASSES), pretrained=False)
    m.load_state_dict(ckpt, strict=True)
    m = m.to(DEVICE).half().eval()
    x = torch.randn(1, 3, res_px, res_px, device=DEVICE, dtype=torch.float16)
    with torch.inference_mode():
        for _ in range(30):
            _ = m(x)
        torch.cuda.synchronize()
        ts = []
        for _ in range(150):
            s = torch.cuda.Event(enable_timing=True)
            e = torch.cuda.Event(enable_timing=True)
            s.record(); _ = m(x); e.record()
            torch.cuda.synchronize()
            ts.append(s.elapsed_time(e))
    del m; gc.collect(); torch.cuda.empty_cache()
    return float(np.mean(ts))

results = []
for short_name, cands, res_px in BASELINES:
    chosen_timm = None
    for cand in cands:
        try:
            _ = timm.create_model(cand, pretrained=False, num_classes=6)
            chosen_timm = cand
            break
        except Exception:
            continue
    if chosen_timm is None:
        raise RuntimeError(f"None of {cands} available in timm")

    res = run_training_job(
        run_name=f"base_{short_name}", arch=chosen_timm, df_task=leaf_df, classes=LEAF6_CLASSES,
        fold_col="fold_group", out_dir=OUT_DIR, resolution=res_px, batch_size=16, epochs=15,
        seed=42, reuse=True
    )
    # Rename checkpoint/npz if needed or load using short_name
    d_base = np.load(OUT_DIR / f"preds_base_{short_name}.npz", allow_pickle=True)
    yp_b = np.argmax(d_base["p"], axis=1)
    p_mcn, n01, n10 = mcnemar_exact(yt_ref, yp_ref, yp_b)

    # Measure B1 FP16 latency
    ckpt_p = OUT_DIR / f"base_{short_name}_best.pt"
    ckpt = torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"]
    m, _ = build_any_model(chosen_timm, len(LEAF6_CLASSES), pretrained=False)
    m.load_state_dict(ckpt, strict=True)
    m = m.to(DEVICE).half().eval()
    x = torch.randn(1, 3, res_px, res_px, device=DEVICE, dtype=torch.float16)
    with torch.inference_mode():
        for _ in range(30): _ = m(x)
        torch.cuda.synchronize()
        ts = []
        for _ in range(150):
            s = torch.cuda.Event(enable_timing=True); e = torch.cuda.Event(enable_timing=True)
            s.record(); _ = m(x); e.record()
            torch.cuda.synchronize()
            ts.append(s.elapsed_time(e))
    lat_ms = float(np.mean(ts))
    del m; gc.collect(); torch.cuda.empty_cache()

    res["short_name"] = short_name
    res["timm_name"] = chosen_timm
    res["fp16_b1_ms"] = lat_ms
    res["mcnemar_p_vs_convnext"] = p_mcn
    res["mcnemar_n01"] = n01
    res["mcnemar_n10"] = n10
    res["healthy_f1"] = res["per_cls_f1"]["healthy"]
    res["septoria_f1"] = res["per_cls_f1"]["septoria_brown_spot"]
    res["frogeye_f1"] = res["per_cls_f1"]["frog_eye_leaf_spot"]
    results.append(res)

pd.DataFrame(results).to_csv(RES / "wave2_partD_baselines.csv", index=False)
(RES / "wave2_partD_summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("PART D COMPLETE")
