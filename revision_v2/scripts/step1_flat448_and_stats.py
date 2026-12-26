import os, sys, gc, json, time
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader
from torchvision import transforms
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, run_training_job, build_any_model, get_transforms,
    fit_temperature, ece_15, mcnemar_exact
)

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FLAT_DIR = ROOT / "revision_v2" / "flat448_control"
FLAT_DIR.mkdir(parents=True, exist_ok=True)
LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]

def holm_adjust(pvals):
    m = len(pvals)
    indexed = sorted(enumerate(pvals), key=lambda x: x[1])
    adj = [0.0] * m
    prev = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        val = min(1.0, max(prev, p * (m - rank)))
        adj[orig_idx] = val
        prev = val
    return adj

def main():
    splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
    leaf_df = splits_df[(splits_df["task"] == "leaf") & (splits_df["cls"].isin(LEAF6_CLASSES))].copy()

    # ==========================================================================
    # 1A: FLAT 448x448 SIX-CLASS CONVNEXT-TINY CONTROL (FOLD 0, SEED 42)
    # ==========================================================================
    print("[1A] Running Flat 448x448 6-class ConvNeXt-Tiny control...")
    flat_res = run_training_job(
        run_name="flat448_convnext_tiny", arch="convnext_tiny", df_task=leaf_df,
        classes=LEAF6_CLASSES, fold_col="fold_group", out_dir=FLAT_DIR,
        resolution=448, batch_size=8, grad_accum=2, epochs=15,
        use_cb_focal=False, acq_inv=False, use_raw_only=True, seed=42, reuse=True
    )

    d_flat = np.load(FLAT_DIR / "preds_flat448_convnext_tiny.npz", allow_pickle=True)
    yt_f0 = d_flat["y"]
    yp_flat = np.argmax(d_flat["p"], axis=1)

    # Compare vs Baseline 320px ConvNeXt-Tiny (Fold 0)
    d_base320 = np.load(ROOT / "revision_v2" / "wave3a_runs" / "cv_core" / "preds_f0_s42_convnext_tiny.npz", allow_pickle=True)
    yp_base320 = np.argmax(d_base320["p"], axis=1)
    p_vs_320, n01_320, n10_320 = mcnemar_exact(yt_f0, yp_base320, yp_flat)

    # Compare vs Fold-0 Hard-HNSR ConvNeXt-Tiny
    d_hnsr_f0 = np.load(ROOT / "revision_v2" / "wave3a_runs" / "hnsr_5fold" / "preds_hnsr_f0_convnext_tiny.npz", allow_pickle=True)
    yp_hard_hnsr = d_hnsr_f0["yp_hnsr"]
    p_vs_hh, n01_hh, n10_hh = mcnemar_exact(yt_f0, yp_flat, yp_hard_hnsr)

    # Compare vs Fold-0 Calibrated Residual-HNSR (Val-NLL-opt) ConvNeXt-Tiny
    d_b_f0 = np.load(ROOT / "revision_v2" / "wave3b_runs" / "res_hnsr" / "logits_b_f0_convnext_tiny.npz", allow_pickle=True)
    rh_row0 = pd.read_csv(RES / "cv_residual_hnsr_5fold.csv")
    rh_row0 = rh_row0[(rh_row0["Fold"] == 0) & (rh_row0["Arch"] == "convnext_tiny")].iloc[0]
    alpha0, tb0, ta0 = float(rh_row0["NLL_Opt_alpha"]), float(rh_row0["NLL_Opt_TB"]), float(rh_row0["T_A"])
    pa_t = torch.softmax(torch.tensor(d_base320["logits_test"] / ta0), dim=1).numpy()
    s_idx = [LEAF6_CLASSES.index(c) for c in ["frog_eye_leaf_spot", "rust", "septoria_brown_spot"]]
    pa_s = pa_t[:, s_idx]
    sm = np.sum(pa_s, axis=1, keepdims=True)
    log_a = np.log(np.clip(pa_s / np.clip(sm, 1e-12, None), 1e-12, 1.0))
    log_b = F.log_softmax(torch.tensor(d_b_f0["lb_test"] / tb0, dtype=torch.float32), dim=1).numpy()
    fused_s = F.softmax(torch.tensor(alpha0 * log_a + (1.0 - alpha0) * log_b), dim=1).numpy()
    p_res0 = pa_t.copy()
    for j, ai in enumerate(s_idx):
        p_res0[:, ai] = sm[:, 0] * fused_s[:, j]
    yp_res_hnsr = np.argmax(p_res0, axis=1)
    p_vs_rh, n01_rh, n10_rh = mcnemar_exact(yt_f0, yp_flat, yp_res_hnsr)

    flat_comp = {
        "flat448_metrics": flat_res,
        "res_hnsr_f0_acc": float(accuracy_score(yt_f0, yp_res_hnsr) * 100.0),
        "res_hnsr_f0_f1": float(f1_score(yt_f0, yp_res_hnsr, average="macro") * 100.0),
        "mcnemar_flat448_vs_base320": {"p": p_vs_320, "n01_flat_only": n01_320, "n10_base_only": n10_320},
        "mcnemar_hard_hnsr_vs_flat448": {"p": p_vs_hh, "n01_hnsr_only": n01_hh, "n10_flat_only": n10_hh},
        "mcnemar_res_hnsr_vs_flat448": {"p": p_vs_rh, "n01_res_only": n01_rh, "n10_flat_only": n10_rh},
    }

    # ==========================================================================
    # 1B: BOTH-COPIES-DROPPED CONFLICTING-DUPLICATE SENSITIVITY CHECK (N=2,756)
    # ==========================================================================
    print("[1B] Running Both-Copies-Dropped conflicting duplicate sensitivity check...")
    dup_sum = json.loads((RES / "wave3b_part1_summary.json").read_text(encoding="utf-8"))
    conf_groups = dup_sum["dup_leaf"]["exact_conflict_groups"]
    curated_set = set(leaf_df["relpath"].astype(str))

    retained_conflicts = []
    for cg in conf_groups:
        for fitem in cg["files"]:
            cls_n, fname = fitem.split(":", 1)
            rel_cand = f"leaf/{cls_n}/{fname}"
            if rel_cand in curated_set:
                retained_conflicts.append(rel_cand)

    retained_set = set(retained_conflicts)
    f0_df = leaf_df[leaf_df["fold_group"] == 0]
    f0_conf_count = int(sum(1 for rp in f0_df["relpath"] if rp in retained_set))

    hi = LEAF6_CLASSES.index("healthy")
    dis_idx = [i for i in range(6) if i != hi]
    cv_dir = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"

    both_dropped = {"n_retained_in_curated": len(retained_conflicts), "n_in_fold0": f0_conf_count, "models": {}}
    for arch in ["convnext_tiny", "swin_t", "mobilevitv2_100"]:
        # Fold 0
        d0 = np.load(cv_dir / f"preds_f0_s42_{arch}.npz", allow_pickle=True)
        y0, yp0, r0 = d0["y"], np.argmax(d0["p"], axis=1), d0["relpath"]
        keep0 = np.array([str(r) not in retained_set for r in r0])
        md0_all = (y0 != hi)
        md0_clean = (y0[keep0] != hi)

        # Pooled OOF N=2769 -> N=2756 (Seed 42)
        ys, yps, rels = [], [], []
        for f in range(5):
            df_npz = np.load(cv_dir / f"preds_f{f}_s42_{arch}.npz", allow_pickle=True)
            ys.append(df_npz["y"]); yps.append(np.argmax(df_npz["p"], axis=1)); rels.append(df_npz["relpath"])
        y_all = np.concatenate(ys); yp_all = np.concatenate(yps); r_all = np.concatenate(rels)
        keep_all = np.array([str(r) not in retained_set for r in r_all])
        mda_all = (y_all != hi)
        mda_clean = (y_all[keep_all] != hi)

        both_dropped["models"][arch] = {
            "f0_orig_n": int(len(y0)), "f0_clean_n": int(keep0.sum()),
            "f0_acc_orig": float(accuracy_score(y0, yp0)*100), "f0_acc_clean": float(accuracy_score(y0[keep0], yp0[keep0])*100),
            "f0_5dis_orig": float(f1_score(y0[md0_all], yp0[md0_all], labels=dis_idx, average="macro")*100),
            "f0_5dis_clean": float(f1_score(y0[keep0][md0_clean], yp0[keep0][md0_clean], labels=dis_idx, average="macro")*100),
            "oof_orig_n": int(len(y_all)), "oof_clean_n": int(keep_all.sum()),
            "oof_acc_orig": float(accuracy_score(y_all, yp_all)*100), "oof_acc_clean": float(accuracy_score(y_all[keep_all], yp_all[keep_all])*100),
            "oof_5dis_orig": float(f1_score(y_all[mda_all], yp_all[mda_all], labels=dis_idx, average="macro")*100),
            "oof_5dis_clean": float(f1_score(y_all[keep_all][mda_clean], yp_all[keep_all][mda_clean], labels=dis_idx, average="macro")*100),
        }

    # ==========================================================================
    # 1C: HOLM CORRECTIONS, GRAD-CAM 95% BOOTSTRAP CIs & EXACT MiB ONNX SIZES
    # ==========================================================================
    print("[1C] Computing Holm-adjusted p-values & Grad-CAM 95% Bootstrap CIs...")
    sess_st = json.loads((RES / "cv_session_stats.json").read_text(encoding="utf-8"))
    rq2_tests = []
    for arch in ["convnext_tiny", "swin_t", "mobilevitv2_100"]:
        for seed in ["s42", "s43", "s44"]:
            rq2_tests.append((arch, seed, float(sess_st["group_vs_session_rq2"][arch]["oof_mcnemar_per_seed"][seed]["p"])))
    rq2_holm = holm_adjust([x[2] for x in rq2_tests])
    rq2_table = [{"arch": a, "seed": s, "p_raw": p, "p_holm": h} for (a, s, p), h in zip(rq2_tests, rq2_holm)]

    # Fold-0 Table 6 McNemar Holm adjustments (8 pre-specified baselines vs ConvNeXt-Tiny)
    mcn_core = pd.read_csv(RUNS / "mcnemar_leaf6.csv")
    partd = pd.read_csv(RES / "wave2_partD_baselines.csv")
    t6_tests = [
        ("swin_t", float(mcn_core[mcn_core["B"] == "swin_t"]["mcnemar_p"].iloc[0])),
        ("mobilevitv2_100", float(mcn_core[mcn_core["B"] == "mobilevitv2_100"]["mcnemar_p"].iloc[0])),
    ]
    for _, r in partd.iterrows():
        t6_tests.append((r["short_name"], float(r["mcnemar_p_vs_convnext"])))
    t6_holm = holm_adjust([x[1] for x in t6_tests])
    t6_table = [{"model": m, "p_raw": p, "p_holm": h} for (m, p), h in zip(t6_tests, t6_holm)]

    # Grad-CAM 120-image per-image deletion AUCs + 2,000-resample 95% bootstrap CI
    te_df = leaf_df[leaf_df["fold_group"] == 0].reset_index(drop=True)
    rng = np.random.default_rng(42)
    sample_idx = []
    for c in LEAF6_CLASSES:
        idxs = te_df.index[te_df["cls"] == c].tolist()
        sample_idx.extend(rng.choice(idxs, size=min(20, len(idxs)), replace=False).tolist())
    sub_df = te_df.iloc[sample_idx].reset_index(drop=True)
    _, eval_tf = get_transforms(320)

    def resolve_img(row):
        p = ROOT / "data" / "cache" / str(row["cache_rel"])
        return p if p.exists() else ROOT / "data" / "images" / str(row["relpath"])

    gradcam_ci = {}
    targets = [
        ("convnext_tiny", "convnext_tiny", lambda m: m.features[-1][-1]),
        ("mobilevitv2_100", "mobilevitv2_100", lambda m: m.stages[-1]),
        ("swin_t_last", "swin_t", lambda m: m.features[-1]),
        ("swin_t_preLN", "swin_t", lambda m: m.features[-2]),
    ]
    fracs = np.linspace(0.0, 1.0, 11)
    for tag, arch, layer_fn in targets:
        sd = torch.load(RUNS / f"leaf6_{arch}_best.pt", map_location="cpu", weights_only=False)["model"]
        m, _ = build_any_model(arch, 6, pretrained=False)
        m.load_state_dict(sd, strict=True)
        m = m.to(DEVICE).eval()
        tlayer = layer_fn(m)
        acts, grads = [], []
        h1 = tlayer.register_forward_hook(lambda mod, i, o: acts.append(o.detach()))
        h2 = tlayer.register_full_backward_hook(lambda mod, gi, go: grads.append(go[0].detach()))

        gaps = []
        aucs_c, aucs_r = [], []
        for _, row in sub_df.iterrows():
            with Image.open(resolve_img(row)) as im:
                x = eval_tf(im.convert("RGB")).unsqueeze(0).to(DEVICE)
            yt = LEAF6_CLASSES.index(row["cls"])
            acts.clear(); grads.clear()
            m.zero_grad()
            m(x)[0, yt].backward()
            A, G = acts[0], grads[0]
            if arch == "swin_t" and A.ndim == 4 and A.shape[1] == A.shape[2]:
                A = A.permute(0, 3, 1, 2); G = G.permute(0, 3, 1, 2)
            w = G.mean(dim=(2, 3), keepdim=True)
            cam = torch.relu((w * A).sum(dim=1, keepdim=True))
            cam = F.interpolate(cam, size=(320, 320), mode="bilinear", align_corners=False)[0, 0].cpu().numpy()
            o_cam = np.argsort(-cam.ravel())
            o_rnd = rng.permutation(320 * 320)
            xf = x[0].view(3, -1).clone()
            cm = xf.mean(dim=1, keepdim=True)
            def del_auc(order):
                ps = []
                with torch.inference_mode():
                    for f in fracs:
                        k = int(f * 320 * 320)
                        xm = xf.clone()
                        if k > 0: xm[:, order[:k]] = cm
                        ps.append(torch.softmax(m(xm.view(1, 3, 320, 320)), dim=1)[0, yt].item())
                return float(np.trapezoid(ps, fracs))
            ac, ar = del_auc(o_cam), del_auc(o_rnd)
            aucs_c.append(ac); aucs_r.append(ar); gaps.append(ar - ac)
        h1.remove(); h2.remove()
        del m; gc.collect(); torch.cuda.empty_cache()

        gaps_arr = np.array(gaps)
        b_means = [float(np.mean(gaps_arr[rng.integers(0, len(gaps_arr), size=len(gaps_arr))])) for _ in range(2000)]
        gradcam_ci[tag] = {
            "n": len(gaps_arr),
            "cam_auc": float(np.mean(aucs_c)),
            "rnd_auc": float(np.mean(aucs_r)),
            "gap_mean": float(np.mean(gaps_arr)),
            "gap_ci95": [float(np.percentile(b_means, 2.5)), float(np.percentile(b_means, 97.5))],
        }

    # Verify ONNX sizes in MiB
    onnx_sizes = {}
    for label, p in [
        ("exported_fp32_mobilevit", RES / "onnx" / "leaf6_mobilevitv2_100_fp32.onnx"),
        ("exported_int8_mobilevit", RES / "onnx" / "leaf6_mobilevitv2_100_int8.onnx"),
        ("android_fp32_mobilevit", ROOT / "android_app" / "app" / "src" / "main" / "assets" / "models" / "leaf6_mobilevitv2_100.onnx"),
    ]:
        if p.exists():
            b = p.stat().st_size
            onnx_sizes[label] = {"bytes": b, "MiB": b / (1024**2), "MB_dec": b / 1e6}

    out = {
        "flat448": flat_comp,
        "both_copies_dropped": both_dropped,
        "rq2_holm": rq2_table,
        "table6_holm": t6_table,
        "gradcam_ci": gradcam_ci,
        "onnx_sizes": onnx_sizes,
    }
    (RES / "critique_resolution_step1.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("STEP 1 COMPLETE")

if __name__ == "__main__":
    main()
