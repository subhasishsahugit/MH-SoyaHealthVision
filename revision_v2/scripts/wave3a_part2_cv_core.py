import os, sys, gc, json, time, math
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.amp import GradScaler, autocast
from torch.utils.data import DataLoader, WeightedRandomSampler
from sklearn.metrics import (
    accuracy_score, f1_score, matthews_corrcoef, cohen_kappa_score, roc_auc_score, log_loss
)
from scipy.stats import friedmanchisquare, t as t_dist, binomtest

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, set_seed, get_transforms, SoyDS, build_any_model,
    get_parameter_groups, eval_logits, fit_temperature, ece_15, mcnemar_exact
)

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
OUT_DIR = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
SEEDS = [42, 43, 44]
FOLDS = [0, 1, 2, 3, 4]
LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]

def brier_mc(probs, y_true, n_cls=6):
    oh = np.eye(n_cls)[y_true]
    return float(np.mean(np.sum((probs - oh) ** 2, axis=1)))

def compute_run_metrics(fold, seed, arch, lv, yv, lt, yt, val_f1_hist, train_s, reused):
    T = fit_temperature(lv, yv)
    pr_raw = torch.softmax(torch.tensor(lt), dim=1).numpy()
    pr_cal = torch.softmax(torch.tensor(lt / T), dim=1).numpy()
    yp = np.argmax(pr_raw, axis=1)

    acc = accuracy_score(yt, yp) * 100.0
    f1_6 = f1_score(yt, yp, average="macro") * 100.0
    per_cls = f1_score(yt, yp, average=None, zero_division=0) * 100.0
    hi = LEAF6_CLASSES.index("healthy")
    dis_idx = [i for i in range(6) if i != hi]
    md = yt != hi
    f1_5dis = f1_score(yt[md], yp[md], labels=dis_idx, average="macro", zero_division=0) * 100.0

    return {
        "Fold": fold, "Seed": seed, "Arch": arch,
        "Val_MacroF1": float(val_f1_hist),
        "Test_Acc": float(acc), "Test_MacroF1_6": float(f1_6), "Test_MacroF1_5Dis": float(f1_5dis),
        "Healthy_F1": float(per_cls[hi]),
        "Rust_F1": float(per_cls[LEAF6_CLASSES.index("rust")]),
        "Septoria_F1": float(per_cls[LEAF6_CLASSES.index("septoria_brown_spot")]),
        "FrogEye_F1": float(per_cls[LEAF6_CLASSES.index("frog_eye_leaf_spot")]),
        "MCC": float(matthews_corrcoef(yt, yp)),
        "Kappa": float(cohen_kappa_score(yt, yp)),
        "OVR_AUC": float(roc_auc_score(yt, pr_raw, multi_class="ovr", average="macro")),
        "Opt_Temp": float(T),
        "ECE_Raw": float(ece_15(pr_raw, yt)),
        "ECE_Cal": float(ece_15(pr_cal, yt)),
        "Brier_Raw": float(brier_mc(pr_raw, yt)),
        "Brier_Cal": float(brier_mc(pr_cal, yt)),
        "NLL_Raw": float(log_loss(yt, pr_raw)),
        "NLL_Cal": float(log_loss(yt, pr_cal)),
        "Train_s": float(train_s),
        "Reused": bool(reused),
    }, pr_raw, pr_cal

def run_or_reuse_fold(fold, seed, arch, leaf_df):
    rname = f"f{fold}_s{seed}_{arch}"
    ckpt_p = OUT_DIR / f"{rname}_best.pt"
    npz_p = OUT_DIR / f"preds_{rname}.npz"
    hist_p = OUT_DIR / f"{rname}_history.csv"
    json_p = OUT_DIR / f"run_{rname}.json"

    if npz_p.exists() and json_p.exists():
        print(f"[REUSE] {rname}")
        return json.loads(json_p.read_text(encoding="utf-8"))

    cls_to_idx = {c: i for i, c in enumerate(LEAF6_CLASSES)}
    val_fold = (fold + 1) % 5
    tr_folds = [x for x in FOLDS if x not in (fold, val_fold)]
    tr_df = leaf_df[leaf_df["fold_group"].isin(tr_folds)].reset_index(drop=True)
    va_df = leaf_df[leaf_df["fold_group"] == val_fold].reset_index(drop=True)
    te_df = leaf_df[leaf_df["fold_group"] == fold].reset_index(drop=True)

    train_tf, eval_tf = get_transforms(320)
    va_ds = SoyDS(va_df, cls_to_idx, transform=eval_tf)
    te_ds = SoyDS(te_df, cls_to_idx, transform=eval_tf)
    va_loader = DataLoader(va_ds, batch_size=32, shuffle=False, num_workers=0, pin_memory=True)
    te_loader = DataLoader(te_ds, batch_size=32, shuffle=False, num_workers=0, pin_memory=True)

    # Fold 0 reuse from runs/
    orig_ckpt = RUNS / f"leaf6_s{seed}_{arch}_best.pt"
    if fold == 0 and orig_ckpt.exists():
        print(f"[REUSE_FOLD0_FROM_RUNS] {rname}")
        ckpt = torch.load(orig_ckpt, map_location="cpu", weights_only=False)
        sd = ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else ckpt
        model, _ = build_any_model(arch, 6, pretrained=False)
        model.load_state_dict(sd, strict=True)
        model = model.to(DEVICE).eval()
        lv, yv = eval_logits(model, va_loader)
        lt, yt = eval_logits(model, te_loader)
        vf1_hist = float(f1_score(yv, np.argmax(lv, axis=1), average="macro") * 100.0)
        res, pr_raw, pr_cal = compute_run_metrics(fold, seed, arch, lv, yv, lt, yt, vf1_hist, 0.0, True)
        np.savez(npz_p, y=yt, p=pr_raw, p_cal=pr_cal, logits_test=lt, logits_val=lv, y_val=yv, relpath=te_df["relpath"].values, classes=LEAF6_CLASSES)
        json_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
        del model; gc.collect(); torch.cuda.empty_cache()
        return res

    # Train new run (Folds 1..4)
    set_seed(seed)
    tr_ds = SoyDS(tr_df, cls_to_idx, transform=train_tf)
    w_map = {cls_to_idx[c]: 1.0 / max(1, int((tr_df["cls"] == c).sum())) for c in LEAF6_CLASSES}
    sampler = WeightedRandomSampler([w_map[cls_to_idx[c]] for c in tr_df["cls"]], num_samples=len(tr_df), replacement=True)
    tr_loader = DataLoader(tr_ds, batch_size=16, sampler=sampler, num_workers=0, pin_memory=True)

    model, head = build_any_model(arch, 6, pretrained=True)
    model = model.to(DEVICE)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)

    for p in model.parameters(): p.requires_grad = False
    for p in head.parameters(): p.requires_grad = True
    opt = torch.optim.AdamW(head.parameters(), lr=3e-3, weight_decay=0.05)
    scaler = GradScaler("cuda")

    t0 = time.perf_counter()
    best_vf1 = -1.0
    hist = []
    for ep in range(1, 16):
        if ep == 3:
            for p in model.parameters(): p.requires_grad = True
            pg = get_parameter_groups(model, head, base_lr=3e-3, backbone_lr_ratio=0.1)
            opt = torch.optim.AdamW(pg, weight_decay=0.05)
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=13, eta_min=0.0)
        model.train()
        tr_loss = 0.0
        for x, y in tr_loader:
            x, y = x.to(DEVICE, non_blocking=True), y.to(DEVICE, non_blocking=True)
            opt.zero_grad()
            with autocast("cuda", enabled=True):
                loss = criterion(model(x), y)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update()
            tr_loss += loss.item()
        if ep >= 3: sched.step()
        lv, yv = eval_logits(model, va_loader)
        vf1 = f1_score(yv, np.argmax(lv, axis=1), average="macro") * 100.0
        hist.append({"epoch": ep, "train_loss": tr_loss / len(tr_loader), "val_f1": vf1})
        if vf1 > best_vf1:
            best_vf1 = vf1
            torch.save({"model": model.state_dict(), "arch": arch, "fold": fold, "seed": seed, "val_f1": vf1}, ckpt_p)

    train_s = time.perf_counter() - t0
    pd.DataFrame(hist).to_csv(hist_p, index=False)

    model.load_state_dict(torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"], strict=True)
    lv, yv = eval_logits(model, va_loader)
    lt, yt = eval_logits(model, te_loader)
    res, pr_raw, pr_cal = compute_run_metrics(fold, seed, arch, lv, yv, lt, yt, best_vf1, train_s, False)
    np.savez(npz_p, y=yt, p=pr_raw, p_cal=pr_cal, logits_test=lt, logits_val=lv, y_val=yv, relpath=te_df["relpath"].values, classes=LEAF6_CLASSES)
    json_p.write_text(json.dumps(res, indent=2), encoding="utf-8")

    del model, opt, scaler; gc.collect(); torch.cuda.empty_cache()
    print(f"[DONE] {rname}: Acc={res['Test_Acc']:.2f}%, F1={res['Test_MacroF1_6']:.2f}%, {train_s:.1f}s")
    return res

def main():
    splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
    leaf_df = splits_df[(splits_df["task"] == "leaf") & (splits_df["cls"].isin(LEAF6_CLASSES))].copy()

    all_rows = []
    for fold in FOLDS:
        for seed in SEEDS:
            for arch in ARCHS:
                all_rows.append(run_or_reuse_fold(fold, seed, arch, leaf_df))

    df_runs = pd.DataFrame(all_rows)
    df_runs.to_csv(RES / "cv_core_all_runs.csv", index=False)

    # Aggregations & Statistical Tests
    stats_out = {"per_model_5fold": {}, "oof_bootstrap": {}, "friedman_nemenyi": {}, "nadeau_bengio": {}, "oof_mcnemar": {}}

    # 1. 5-fold Mean +/- SD (seed-averaged within each fold) & 15-run Mean +/- SD
    fold_means = df_runs.groupby(["Arch", "Fold"])[["Test_Acc", "Test_MacroF1_6", "Test_MacroF1_5Dis", "ECE_Raw", "ECE_Cal", "NLL_Raw", "NLL_Cal"]].mean().reset_index()
    for arch in ARCHS:
        sub_f = fold_means[fold_means["Arch"] == arch]
        sub_15 = df_runs[df_runs["Arch"] == arch]
        stats_out["per_model_5fold"][arch] = {
            "acc_5fold_mean": float(sub_f["Test_Acc"].mean()), "acc_5fold_sd": float(sub_f["Test_Acc"].std(ddof=1)),
            "f1_5fold_mean": float(sub_f["Test_MacroF1_6"].mean()), "f1_5fold_sd": float(sub_f["Test_MacroF1_6"].std(ddof=1)),
            "f1_5dis_5fold_mean": float(sub_f["Test_MacroF1_5Dis"].mean()), "f1_5dis_5fold_sd": float(sub_f["Test_MacroF1_5Dis"].std(ddof=1)),
            "f1_15run_mean": float(sub_15["Test_MacroF1_6"].mean()), "f1_15run_sd": float(sub_15["Test_MacroF1_6"].std(ddof=1)),
            "ece_raw_mean": float(sub_15["ECE_Raw"].mean()), "ece_cal_mean": float(sub_15["ECE_Cal"].mean()),
            "nll_raw_mean": float(sub_15["NLL_Raw"].mean()), "nll_cal_mean": float(sub_15["NLL_Cal"].mean()),
        }

    # 2. Friedman + Nemenyi over 5 fold blocks
    f_c = fold_means[fold_means["Arch"] == "convnext_tiny"].sort_values("Fold")["Test_MacroF1_6"].values
    f_s = fold_means[fold_means["Arch"] == "swin_t"].sort_values("Fold")["Test_MacroF1_6"].values
    f_m = fold_means[fold_means["Arch"] == "mobilevitv2_100"].sort_values("Fold")["Test_MacroF1_6"].values
    chi2, p_fried = friedmanchisquare(f_c, f_s, f_m)
    # Ranks across k=3 models, N=5 blocks
    mat = np.vstack([f_c, f_s, f_m]).T  # (5, 3)
    ranks = np.argsort(np.argsort(-mat, axis=1), axis=1) + 1  # 1 = best
    mean_ranks = ranks.mean(axis=0)
    # Nemenyi CD at alpha=0.05, k=3, N=5: q_0.05 = 2.343 -> CD = q * sqrt(k*(k+1)/(6*N))
    cd = 2.343 * math.sqrt(3 * 4 / (6 * 5))
    stats_out["friedman_nemenyi"] = {
        "chi2": float(chi2), "p_value": float(p_fried),
        "mean_ranks": {"convnext_tiny": float(mean_ranks[0]), "swin_t": float(mean_ranks[1]), "mobilevitv2_100": float(mean_ranks[2])},
        "nemenyi_CD_005": float(cd)
    }

    # 3. Nadeau & Bengio corrected t-test (J=15, 1/15 + 1/3 = 0.4, df=14) with Holm step-down
    pairs = [("convnext_tiny", "mobilevitv2_100"), ("convnext_tiny", "swin_t"), ("mobilevitv2_100", "swin_t")]
    nb_raw = []
    for a1, a2 in pairs:
        s1 = df_runs[df_runs["Arch"] == a1].sort_values(["Fold", "Seed"])["Test_MacroF1_6"].values
        s2 = df_runs[df_runs["Arch"] == a2].sort_values(["Fold", "Seed"])["Test_MacroF1_6"].values
        diff = s1 - s2
        var_d = np.var(diff, ddof=1)
        se_corr = math.sqrt((1.0 / 15.0 + 1.0 / 3.0) * var_d)
        t_stat = float(np.mean(diff) / max(1e-12, se_corr))
        p_val = float(2.0 * t_dist.sf(abs(t_stat), df=14))
        nb_raw.append({"pair": f"{a1}_vs_{a2}", "mean_diff": float(np.mean(diff)), "t_stat": t_stat, "p_raw": p_val})
    nb_raw.sort(key=lambda x: x["p_raw"])
    for idx, item in enumerate(nb_raw):
        item["p_holm"] = min(1.0, item["p_raw"] * (len(nb_raw) - idx))
    stats_out["nadeau_bengio"] = nb_raw

    # 4. Pooled OOF (N=2,769) per seed + 2,000-sample Bootstrap CI + Exact McNemar + OOF Confident Learning
    oof_probs_all = []  # collect all 9 (3 arch x 3 seed) calibrated OOF probs aligned by relpath
    oof_y_ref = None
    oof_rel_ref = None
    oof_preds_by_seed = {s: {} for s in SEEDS}

    rng = np.random.default_rng(42)
    for seed in SEEDS:
        for arch in ARCHS:
            ys, ps_raw, ps_cal, rels = [], [], [], []
            for fold in FOLDS:
                d = np.load(OUT_DIR / f"preds_f{fold}_s{seed}_{arch}.npz", allow_pickle=True)
                ys.append(d["y"]); ps_raw.append(d["p"]); ps_cal.append(d["p_cal"]); rels.append(d["relpath"])
            y_oof = np.concatenate(ys)
            p_raw_oof = np.concatenate(ps_raw)
            p_cal_oof = np.concatenate(ps_cal)
            rel_oof = np.concatenate(rels)
            if oof_y_ref is None:
                oof_y_ref = y_oof
                oof_rel_ref = rel_oof
            oof_probs_all.append(p_cal_oof)
            yp_oof = np.argmax(p_raw_oof, axis=1)
            oof_preds_by_seed[seed][arch] = yp_oof

            acc_oof = accuracy_score(y_oof, yp_oof) * 100.0
            f1_oof = f1_score(y_oof, yp_oof, average="macro") * 100.0
            # 2000-sample bootstrap CI
            b_accs, b_f1s = [], []
            n_oof = len(y_oof)
            for _ in range(2000):
                bi = rng.integers(0, n_oof, size=n_oof)
                b_accs.append(accuracy_score(y_oof[bi], yp_oof[bi]) * 100.0)
                b_f1s.append(f1_score(y_oof[bi], yp_oof[bi], average="macro") * 100.0)
            stats_out["oof_bootstrap"][f"s{seed}_{arch}"] = {
                "n": int(n_oof), "acc": float(acc_oof), "f1": float(f1_oof),
                "acc_ci95": [float(np.percentile(b_accs, 2.5)), float(np.percentile(b_accs, 97.5))],
                "f1_ci95": [float(np.percentile(b_f1s, 2.5)), float(np.percentile(b_f1s, 97.5))],
            }

        # McNemar per seed
        stats_out["oof_mcnemar"][f"s{seed}"] = {}
        for a1, a2 in pairs:
            pm, n01, n10 = mcnemar_exact(oof_y_ref, oof_preds_by_seed[seed][a1], oof_preds_by_seed[seed][a2])
            stats_out["oof_mcnemar"][f"s{seed}"][f"{a1}_vs_{a2}"] = {"p": pm, "n01": n01, "n10": n10}

    # 5. Full-Dataset OOF (N=2,769) Confident Learning Label-Noise Audit
    ens_oof_cal = np.mean(oof_probs_all, axis=0)
    thresholds = [float(np.mean(ens_oof_cal[oof_y_ref == k, k])) for k in range(6)]
    cl_rows = []
    for i in range(len(oof_y_ref)):
        g = int(oof_y_ref[i])
        p_cls = int(np.argmax(ens_oof_cal[i]))
        if p_cls != g and ens_oof_cal[i, p_cls] >= thresholds[p_cls]:
            cl_rows.append({
                "relpath": str(oof_rel_ref[i]),
                "given_label": LEAF6_CLASSES[g],
                "ensemble_pred": LEAF6_CLASSES[p_cls],
                "pred_prob": float(ens_oof_cal[i, p_cls]),
                "given_prob": float(ens_oof_cal[i, g]),
                "margin": float(ens_oof_cal[i, p_cls] - ens_oof_cal[i, g]),
            })
    cl_df = pd.DataFrame(cl_rows).sort_values("margin", ascending=False)
    cl_df.to_csv(RES / "oof_2769_label_noise_candidates.csv", index=False)

    cls_counts = Counter(LEAF6_CLASSES[g] for g in oof_y_ref)
    disp_counts = Counter(cl_df["given_label"]) if len(cl_df) else Counter()
    stats_out["oof_confident_learning"] = {
        "total_disputed": int(len(cl_df)), "n_total": int(len(oof_y_ref)),
        "pct_disputed": float(100.0 * len(cl_df) / len(oof_y_ref)),
        "per_class_rate": {c: f"{disp_counts[c]}/{cls_counts[c]} ({100*disp_counts[c]/cls_counts[c]:.1f}%)" for c in LEAF6_CLASSES},
        "top_10_pairs": [list(x) for x in Counter(zip(cl_df["given_label"], cl_df["ensemble_pred"])).most_common(10)] if len(cl_df) else []
    }

    (RES / "cv_core_stats.json").write_text(json.dumps(stats_out, indent=2), encoding="utf-8")
    print("PART 2 (5-FOLD x 3-SEED CV) COMPLETE")

if __name__ == "__main__":
    main()
