import os, sys, gc, json, time, math
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.amp import GradScaler, autocast
from torch.utils.data import DataLoader, WeightedRandomSampler
from sklearn.metrics import (
    accuracy_score, f1_score, matthews_corrcoef, cohen_kappa_score, roc_auc_score, log_loss
)
from scipy.stats import friedmanchisquare, t as t_dist, ttest_rel

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, set_seed, get_transforms, SoyDS, build_any_model,
    get_parameter_groups, eval_logits, fit_temperature, ece_15, mcnemar_exact
)

RES = ROOT / "revision_v2" / "results"
PARTB_DIR = ROOT / "revision_v2" / "wave2_runs" / "partB"
CV3A_DIR = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"
OUT_DIR = ROOT / "revision_v2" / "wave3b_runs" / "cv_session"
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
        "NLL_Raw": float(log_loss(yt, pr_raw)),
        "NLL_Cal": float(log_loss(yt, pr_cal)),
        "Train_s": float(train_s),
        "Reused": bool(reused),
    }, pr_raw, pr_cal

def run_or_reuse_session_fold(fold, seed, arch, leaf_df):
    rname = f"sess_f{fold}_s{seed}_{arch}"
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
    tr_df = leaf_df[leaf_df["fold_session"].isin(tr_folds)].reset_index(drop=True)
    va_df = leaf_df[leaf_df["fold_session"] == val_fold].reset_index(drop=True)
    te_df = leaf_df[leaf_df["fold_session"] == fold].reset_index(drop=True)

    train_tf, eval_tf = get_transforms(320)
    va_loader = DataLoader(SoyDS(va_df, cls_to_idx, transform=eval_tf), batch_size=32, shuffle=False, num_workers=0, pin_memory=True)
    te_loader = DataLoader(SoyDS(te_df, cls_to_idx, transform=eval_tf), batch_size=32, shuffle=False, num_workers=0, pin_memory=True)

    # Reuse Fold 0 Seed 42 from wave2_runs/partB
    partb_ckpt = PARTB_DIR / f"leaf6_session_{arch}_best.pt"
    if fold == 0 and seed == 42 and partb_ckpt.exists():
        print(f"[REUSE_PARTB_F0_S42] {rname}")
        sd = torch.load(partb_ckpt, map_location="cpu", weights_only=False)["model"]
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

    # Verify 0.00% session overlap on every fold
    fold_checks = []
    for f in FOLDS:
        vf = (f + 1) % 5
        trf = [x for x in FOLDS if x not in (f, vf)]
        tr_d = leaf_df[leaf_df["fold_session"].isin(trf)]
        va_d = leaf_df[leaf_df["fold_session"] == vf]
        te_d = leaf_df[leaf_df["fold_session"] == f]
        tr_sess = set(tr_d["session"])
        ov = sum(1 for s in te_d["session"] if s in tr_sess)
        fold_checks.append({
            "fold": f, "n_train": len(tr_d), "n_val": len(va_d), "n_test": len(te_d),
            "overlap_pct": float(100.0 * ov / max(1, len(te_d)))
        })

    all_rows = []
    for fold in FOLDS:
        for seed in SEEDS:
            for arch in ARCHS:
                all_rows.append(run_or_reuse_session_fold(fold, seed, arch, leaf_df))

    df_sess = pd.DataFrame(all_rows)
    df_sess.to_csv(RES / "cv_session_all_runs.csv", index=False)

    stats = {"fold_checks": fold_checks, "per_model_5fold": {}, "oof_bootstrap": {}, "friedman_nemenyi": {}, "nadeau_bengio": {}, "group_vs_session_rq2": {}}

    fold_means = df_sess.groupby(["Arch", "Fold"])[["Test_Acc", "Test_MacroF1_6", "Test_MacroF1_5Dis", "Healthy_F1", "ECE_Raw", "ECE_Cal", "NLL_Raw", "NLL_Cal"]].mean().reset_index()
    for arch in ARCHS:
        sf = fold_means[fold_means["Arch"] == arch]
        s15 = df_sess[df_sess["Arch"] == arch]
        stats["per_model_5fold"][arch] = {
            "acc_5fold_mean": float(sf["Test_Acc"].mean()), "acc_5fold_sd": float(sf["Test_Acc"].std(ddof=1)),
            "f1_5fold_mean": float(sf["Test_MacroF1_6"].mean()), "f1_5fold_sd": float(sf["Test_MacroF1_6"].std(ddof=1)),
            "f1_5dis_5fold_mean": float(sf["Test_MacroF1_5Dis"].mean()), "f1_5dis_5fold_sd": float(sf["Test_MacroF1_5Dis"].std(ddof=1)),
            "healthy_f1_5fold_mean": float(sf["Healthy_F1"].mean()), "healthy_f1_5fold_sd": float(sf["Healthy_F1"].std(ddof=1)),
            "f1_15run_mean": float(s15["Test_MacroF1_6"].mean()), "f1_15run_sd": float(s15["Test_MacroF1_6"].std(ddof=1)),
            "ece_raw_mean": float(s15["ECE_Raw"].mean()), "ece_cal_mean": float(s15["ECE_Cal"].mean()),
        }

    # Friedman + Nemenyi
    fc = fold_means[fold_means["Arch"] == "convnext_tiny"].sort_values("Fold")["Test_MacroF1_6"].values
    fs = fold_means[fold_means["Arch"] == "swin_t"].sort_values("Fold")["Test_MacroF1_6"].values
    fm = fold_means[fold_means["Arch"] == "mobilevitv2_100"].sort_values("Fold")["Test_MacroF1_6"].values
    chi2, pf = friedmanchisquare(fc, fs, fm)
    mat = np.vstack([fc, fs, fm]).T
    ranks = np.argsort(np.argsort(-mat, axis=1), axis=1) + 1
    mr = ranks.mean(axis=0)
    stats["friedman_nemenyi"] = {
        "chi2": float(chi2), "p_value": float(pf),
        "mean_ranks": {"convnext_tiny": float(mr[0]), "swin_t": float(mr[1]), "mobilevitv2_100": float(mr[2])},
        "nemenyi_CD_005": float(2.343 * math.sqrt(3 * 4 / (6 * 5)))
    }

    # Nadeau-Bengio J=15
    pairs = [("convnext_tiny", "mobilevitv2_100"), ("convnext_tiny", "swin_t"), ("mobilevitv2_100", "swin_t")]
    nb_raw = []
    for a1, a2 in pairs:
        s1 = df_sess[df_sess["Arch"] == a1].sort_values(["Fold", "Seed"])["Test_MacroF1_6"].values
        s2 = df_sess[df_sess["Arch"] == a2].sort_values(["Fold", "Seed"])["Test_MacroF1_6"].values
        diff = s1 - s2
        se = math.sqrt((1.0 / 15.0 + 1.0 / 3.0) * np.var(diff, ddof=1))
        t_st = float(np.mean(diff) / max(1e-12, se))
        p_v = float(2.0 * t_dist.sf(abs(t_st), df=14))
        nb_raw.append({"pair": f"{a1}_vs_{a2}", "mean_diff": float(np.mean(diff)), "t_stat": t_st, "p_raw": p_v})
    nb_raw.sort(key=lambda x: x["p_raw"])
    for idx, it in enumerate(nb_raw):
        it["p_holm"] = min(1.0, it["p_raw"] * (len(nb_raw) - idx))
    stats["nadeau_bengio"] = nb_raw

    # Pooled OOF Bootstrap (N=2,769) & Group vs Session Alignment (RQ2 Proof)
    df_grp = pd.read_csv(RES / "cv_core_all_runs.csv")
    grp_means = df_grp.groupby(["Arch", "Fold"])[["Test_Acc", "Test_MacroF1_6", "Test_MacroF1_5Dis", "Healthy_F1"]].mean().reset_index()

    rng = np.random.default_rng(42)
    sess_oof_map = {}  # (seed, arch) -> dict relpath -> (y, yp)
    grp_oof_map = {}

    for seed in SEEDS:
        for arch in ARCHS:
            # Load session OOF
            ys, yps, rels = [], [], []
            for fold in FOLDS:
                d = np.load(OUT_DIR / f"preds_sess_f{fold}_s{seed}_{arch}.npz", allow_pickle=True)
                ys.append(d["y"]); yps.append(np.argmax(d["p"], axis=1)); rels.append(d["relpath"])
            y_oof = np.concatenate(ys); yp_oof = np.concatenate(yps); r_oof = np.concatenate(rels)
            sess_oof_map[(seed, arch)] = {str(r_oof[i]): (int(y_oof[i]), int(yp_oof[i])) for i in range(len(r_oof))}

            b_accs, b_f1s = [], []
            n_oof = len(y_oof)
            for _ in range(2000):
                bi = rng.integers(0, n_oof, size=n_oof)
                b_accs.append(accuracy_score(y_oof[bi], yp_oof[bi]) * 100.0)
                b_f1s.append(f1_score(y_oof[bi], yp_oof[bi], average="macro") * 100.0)
            stats["oof_bootstrap"][f"s{seed}_{arch}"] = {
                "n": int(n_oof),
                "acc": float(accuracy_score(y_oof, yp_oof) * 100.0),
                "f1": float(f1_score(y_oof, yp_oof, average="macro") * 100.0),
                "acc_ci95": [float(np.percentile(b_accs, 2.5)), float(np.percentile(b_accs, 97.5))],
                "f1_ci95": [float(np.percentile(b_f1s, 2.5)), float(np.percentile(b_f1s, 97.5))],
            }

            # Load Wave 3A Group OOF
            yg_s, ypg_s, rg_s = [], [], []
            for fold in FOLDS:
                dg = np.load(CV3A_DIR / f"preds_f{fold}_s{seed}_{arch}.npz", allow_pickle=True)
                yg_s.append(dg["y"]); ypg_s.append(np.argmax(dg["p"], axis=1)); rg_s.append(dg["relpath"])
            yg_o = np.concatenate(yg_s); ypg_o = np.concatenate(ypg_s); rg_o = np.concatenate(rg_s)
            grp_oof_map[(seed, arch)] = {str(rg_o[i]): (int(yg_o[i]), int(ypg_o[i])) for i in range(len(rg_o))}

    # RQ2 Group vs Session Comparison per Architecture
    for arch in ARCHS:
        gf = grp_means[grp_means["Arch"] == arch].sort_values("Fold")
        sf = fold_means[fold_means["Arch"] == arch].sort_values("Fold")
        g15 = df_grp[df_grp["Arch"] == arch]
        s15 = df_sess[df_sess["Arch"] == arch]

        t_f1, p_f1 = ttest_rel(gf["Test_MacroF1_6"].values, sf["Test_MacroF1_6"].values)
        t_d5, p_d5 = ttest_rel(gf["Test_MacroF1_5Dis"].values, sf["Test_MacroF1_5Dis"].values)
        t_h, p_h = ttest_rel(gf["Healthy_F1"].values, sf["Healthy_F1"].values)

        mcn_by_seed = {}
        for seed in SEEDS:
            gm = grp_oof_map[(seed, arch)]
            sm = sess_oof_map[(seed, arch)]
            common = sorted(gm.keys())
            y_c = np.array([gm[k][0] for k in common])
            pg_c = np.array([gm[k][1] for k in common])
            ps_c = np.array([sm[k][1] for k in common])
            pm, n01, n10 = mcnemar_exact(y_c, pg_c, ps_c)
            mcn_by_seed[f"s{seed}"] = {"p": pm, "n01_sess_only": n01, "n10_grp_only": n10}

        stats["group_vs_session_rq2"][arch] = {
            "group_5fold_f1": float(gf["Test_MacroF1_6"].mean()),
            "session_5fold_f1": float(sf["Test_MacroF1_6"].mean()),
            "drop_f1_pp": float(gf["Test_MacroF1_6"].mean() - sf["Test_MacroF1_6"].mean()),
            "group_5fold_5dis": float(gf["Test_MacroF1_5Dis"].mean()),
            "session_5fold_5dis": float(sf["Test_MacroF1_5Dis"].mean()),
            "drop_5dis_pp": float(gf["Test_MacroF1_5Dis"].mean() - sf["Test_MacroF1_5Dis"].mean()),
            "group_5fold_healthy": float(gf["Healthy_F1"].mean()),
            "session_5fold_healthy": float(sf["Healthy_F1"].mean()),
            "drop_healthy_pp": float(gf["Healthy_F1"].mean() - sf["Healthy_F1"].mean()),
            "fold_paired_p_f1": float(p_f1),
            "fold_paired_p_5dis": float(p_d5),
            "fold_paired_p_healthy": float(p_h),
            "oof_mcnemar_per_seed": mcn_by_seed,
        }

    (RES / "cv_session_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("WAVE 3B PART 3 COMPLETE")

if __name__ == "__main__":
    main()
