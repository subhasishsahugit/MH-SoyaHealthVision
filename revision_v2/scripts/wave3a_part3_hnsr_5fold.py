import os, sys, gc, json, time, math
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.amp import GradScaler, autocast
from torch.utils.data import Dataset, DataLoader
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score, matthews_corrcoef, log_loss
from scipy.stats import t as t_dist

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, set_seed, get_transforms, SoyDS, ClassBalancedFocalLoss,
    build_any_model, get_parameter_groups, eval_logits, fit_temperature, ece_15, mcnemar_exact
)

RES = ROOT / "revision_v2" / "results"
PARTC_DIR = ROOT / "revision_v2" / "wave2_runs" / "partC"
CV_DIR = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"
OUT_DIR = ROOT / "revision_v2" / "wave3a_runs" / "hnsr_5fold"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
S_CLASSES = ["frog_eye_leaf_spot", "rust", "septoria_brown_spot"]
FOLDS = [0, 1, 2, 3, 4]
ARCHS = ["convnext_tiny", "mobilevitv2_100"]

class RawAllDS448(Dataset):
    def __init__(self, df, tf):
        self.paths = [ROOT / "data" / "images" / str(r["relpath"]) for _, r in df.iterrows()]
        self.tf = tf
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            return self.tf(im.convert("RGB")), 0

def run_or_reuse_hnsr_fold(fold, arch, leaf_df):
    rname = f"hnsr_f{fold}_{arch}"
    ckpt_p = OUT_DIR / f"{rname}_best.pt"
    npz_p = OUT_DIR / f"preds_{rname}.npz"
    json_p = OUT_DIR / f"run_{rname}.json"

    val_fold = (fold + 1) % 5
    tr_folds = [x for x in FOLDS if x not in (fold, val_fold)]
    _, eval_tf_448 = get_transforms(448)

    va6_df = leaf_df[leaf_df["fold_group"] == val_fold].reset_index(drop=True)
    te6_df = leaf_df[leaf_df["fold_group"] == fold].reset_index(drop=True)
    va6_loader = DataLoader(RawAllDS448(va6_df, eval_tf_448), batch_size=16, shuffle=False, num_workers=0, pin_memory=True)
    te6_loader = DataLoader(RawAllDS448(te6_df, eval_tf_448), batch_size=16, shuffle=False, num_workers=0, pin_memory=True)

    # Check if already computed in wave3a
    if npz_p.exists() and json_p.exists():
        print(f"[REUSE] {rname}")
        return json.loads(json_p.read_text(encoding="utf-8")), np.load(npz_p, allow_pickle=True)

    # Check Fold 0 reuse from Part C
    orig_f0 = PARTC_DIR / f"hnsr_spec448_{arch}_best.pt"
    if fold == 0 and orig_f0.exists():
        print(f"[REUSE_FOLD0_HNSR] {rname}")
        ckpt_use = orig_f0
        train_s = 0.0
    elif ckpt_p.exists():
        ckpt_use = ckpt_p
        train_s = 0.0
    else:
        set_seed(42)
        cls_to_idx = {c: i for i, c in enumerate(S_CLASSES)}
        sub_s = leaf_df[leaf_df["cls"].isin(S_CLASSES)].copy()
        tr_df = sub_s[sub_s["fold_group"].isin(tr_folds)].reset_index(drop=True)
        va_df = sub_s[sub_s["fold_group"] == val_fold].reset_index(drop=True)
        train_tf_448, _ = get_transforms(448)

        tr_ds = SoyDS(tr_df, cls_to_idx, transform=train_tf_448, use_raw_only=True)
        va_ds = SoyDS(va_df, cls_to_idx, transform=eval_tf_448, use_raw_only=True)
        tr_loader = DataLoader(tr_ds, batch_size=8, shuffle=True, num_workers=0, pin_memory=True)
        va_loader = DataLoader(va_ds, batch_size=8, shuffle=False, num_workers=0, pin_memory=True)

        counts = np.array([int((tr_df["cls"] == c).sum()) for c in S_CLASSES])
        criterion = ClassBalancedFocalLoss(counts, beta=0.999, gamma=2.0).to(DEVICE)
        model, head = build_any_model(arch, 3, pretrained=True)
        model = model.to(DEVICE)

        for p in model.parameters(): p.requires_grad = False
        for p in head.parameters(): p.requires_grad = True
        opt = torch.optim.AdamW(head.parameters(), lr=3e-3, weight_decay=0.05)
        scaler = GradScaler("cuda")

        t0 = time.perf_counter()
        best_vf1 = -1.0
        for ep in range(1, 16):
            if ep == 3:
                for p in model.parameters(): p.requires_grad = True
                pg = get_parameter_groups(model, head, base_lr=3e-3, backbone_lr_ratio=0.1)
                opt = torch.optim.AdamW(pg, weight_decay=0.05)
                sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=13, eta_min=0.0)
            model.train()
            opt.zero_grad()
            for step, (x, y) in enumerate(tr_loader):
                x, y = x.to(DEVICE, non_blocking=True), y.to(DEVICE, non_blocking=True)
                with autocast("cuda", enabled=True):
                    loss = criterion(model(x), y) / 2.0
                scaler.scale(loss).backward()
                if (step + 1) % 2 == 0 or (step + 1) == len(tr_loader):
                    scaler.unscale_(opt)
                    nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    scaler.step(opt); scaler.update()
                    opt.zero_grad()
            if ep >= 3: sched.step()
            lv, yv = eval_logits(model, va_loader)
            vf1 = f1_score(yv, np.argmax(lv, axis=1), average="macro") * 100.0
            if vf1 > best_vf1:
                best_vf1 = vf1
                torch.save({"model": model.state_dict(), "arch": arch, "fold": fold, "val_f1": vf1}, ckpt_p)

        train_s = time.perf_counter() - t0
        del model, opt, scaler; gc.collect(); torch.cuda.empty_cache()
        ckpt_use = ckpt_p

    # Load specialist & evaluate on all Val6 + Test6 images
    sd_b = torch.load(ckpt_use, map_location="cpu", weights_only=False)["model"]
    m_b, _ = build_any_model(arch, 3, pretrained=False)
    m_b.load_state_dict(sd_b, strict=True)
    m_b = m_b.to(DEVICE).eval()
    lb_val, _ = eval_logits(m_b, va6_loader)
    lb_test, _ = eval_logits(m_b, te6_loader)
    del m_b; gc.collect(); torch.cuda.empty_cache()

    pb_val = torch.softmax(torch.tensor(lb_val), dim=1).numpy()
    pb_test = torch.softmax(torch.tensor(lb_test), dim=1).numpy()

    # Load matched Fold's Seed-42 6-class generalist
    da = np.load(CV_DIR / f"preds_f{fold}_s42_{arch}.npz", allow_pickle=True)
    yt = da["y"]
    yv = da["y_val"]
    pa_val_raw = torch.softmax(torch.tensor(da["logits_val"]), dim=1).numpy()
    pa_test_raw = da["p"]
    pa_test_cal = da["p_cal"]

    s_idx = [LEAF6_CLASSES.index(c) for c in S_CLASSES]
    def compose(pa, pb):
        pc = pa.copy()
        sm = np.sum(pa[:, s_idx], axis=1, keepdims=True)
        for j, ai in enumerate(s_idx):
            pc[:, ai] = sm[:, 0] * pb[:, j]
        return pc

    pc_val_raw = compose(pa_val_raw, pb_val)
    pc_test_raw = compose(pa_test_raw, pb_test)

    # Fit temperature on composed val probs (via log-probs)
    T_comp = fit_temperature(np.log(np.clip(pc_val_raw, 1e-12, 1.0)), yv)
    pc_test_cal = torch.softmax(torch.tensor(np.log(np.clip(pc_test_raw, 1e-12, 1.0)) / T_comp), dim=1).numpy()

    yp_base = np.argmax(pa_test_raw, axis=1)
    yp_hnsr = np.argmax(pc_test_raw, axis=1)

    hi = LEAF6_CLASSES.index("healthy")
    dis_idx = [i for i in range(6) if i != hi]
    md = yt != hi

    f1_b = f1_score(yt, yp_base, average=None, zero_division=0) * 100.0
    f1_h = f1_score(yt, yp_hnsr, average=None, zero_division=0) * 100.0

    row = {
        "Fold": fold, "Arch": arch, "Train_s": float(train_s),
        "Base_Acc": float(accuracy_score(yt, yp_base) * 100.0),
        "Base_MacroF1": float(f1_score(yt, yp_base, average="macro") * 100.0),
        "Base_5Dis_F1": float(f1_score(yt[md], yp_base[md], labels=dis_idx, average="macro", zero_division=0) * 100.0),
        "Base_Rust_F1": float(f1_b[LEAF6_CLASSES.index("rust")]),
        "Base_Septoria_F1": float(f1_b[LEAF6_CLASSES.index("septoria_brown_spot")]),
        "Base_FrogEye_F1": float(f1_b[LEAF6_CLASSES.index("frog_eye_leaf_spot")]),
        "Base_MCC": float(matthews_corrcoef(yt, yp_base)),
        "Base_ECE_Raw": float(ece_15(pa_test_raw, yt)),
        "Base_ECE_Cal": float(ece_15(pa_test_cal, yt)),
        "Base_NLL_Cal": float(log_loss(yt, pa_test_cal)),
        "HNSR_Acc": float(accuracy_score(yt, yp_hnsr) * 100.0),
        "HNSR_MacroF1": float(f1_score(yt, yp_hnsr, average="macro") * 100.0),
        "HNSR_5Dis_F1": float(f1_score(yt[md], yp_hnsr[md], labels=dis_idx, average="macro", zero_division=0) * 100.0),
        "HNSR_Rust_F1": float(f1_h[LEAF6_CLASSES.index("rust")]),
        "HNSR_Septoria_F1": float(f1_h[LEAF6_CLASSES.index("septoria_brown_spot")]),
        "HNSR_FrogEye_F1": float(f1_h[LEAF6_CLASSES.index("frog_eye_leaf_spot")]),
        "HNSR_MCC": float(matthews_corrcoef(yt, yp_hnsr)),
        "HNSR_ECE_Raw": float(ece_15(pc_test_raw, yt)),
        "HNSR_ECE_Cal": float(ece_15(pc_test_cal, yt)),
        "HNSR_NLL_Cal": float(log_loss(yt, pc_test_cal)),
    }
    np.savez(npz_p, y=yt, yp_base=yp_base, yp_hnsr=yp_hnsr, p_hnsr_raw=pc_test_raw, p_hnsr_cal=pc_test_cal)
    json_p.write_text(json.dumps(row, indent=2), encoding="utf-8")
    print(f"[HNSR] {rname}: BaseF1={row['Base_MacroF1']:.2f}% -> HNSR_F1={row['HNSR_MacroF1']:.2f}%")
    return row, np.load(npz_p, allow_pickle=True)

def main():
    splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
    leaf_df = splits_df[(splits_df["task"] == "leaf") & (splits_df["cls"].isin(LEAF6_CLASSES))].copy()

    rows = []
    stats = {}
    for arch in ARCHS:
        ys_oof, yb_oof, yh_oof = [], [], []
        arch_rows = []
        for fold in FOLDS:
            row, npz_d = run_or_reuse_hnsr_fold(fold, arch, leaf_df)
            rows.append(row); arch_rows.append(row)
            ys_oof.append(npz_d["y"]); yb_oof.append(npz_d["yp_base"]); yh_oof.append(npz_d["yp_hnsr"])

        y_all = np.concatenate(ys_oof)
        yb_all = np.concatenate(yb_oof)
        yh_all = np.concatenate(yh_oof)
        pm, n01, n10 = mcnemar_exact(y_all, yb_all, yh_all)

        # Nadeau-Bengio paired t-test across 5 folds (1/5 + 1/3, df=4)
        df_a = pd.DataFrame(arch_rows)
        nb = {}
        for mname, col_h, col_b in [
            ("MacroF1", "HNSR_MacroF1", "Base_MacroF1"),
            ("Septoria_F1", "HNSR_Septoria_F1", "Base_Septoria_F1"),
            ("FrogEye_F1", "HNSR_FrogEye_F1", "Base_FrogEye_F1"),
        ]:
            diff = df_a[col_h].values - df_a[col_b].values
            se = math.sqrt((1.0 / 5.0 + 1.0 / 3.0) * np.var(diff, ddof=1))
            t_st = float(np.mean(diff) / max(1e-12, se))
            p_v = float(2.0 * t_dist.sf(abs(t_st), df=4))
            nb[mname] = {"mean_diff": float(np.mean(diff)), "t_stat": t_st, "p_val": p_v}

        stats[arch] = {
            "oof_n": int(len(y_all)),
            "oof_base_acc": float(accuracy_score(y_all, yb_all) * 100.0),
            "oof_hnsr_acc": float(accuracy_score(y_all, yh_all) * 100.0),
            "oof_base_f1": float(f1_score(y_all, yb_all, average="macro") * 100.0),
            "oof_hnsr_f1": float(f1_score(y_all, yh_all, average="macro") * 100.0),
            "oof_mcnemar_p": pm, "n01_hnsr_only": n01, "n10_base_only": n10,
            "nadeau_bengio_5fold": nb,
        }

    pd.DataFrame(rows).to_csv(RES / "cv_hnsr_5fold.csv", index=False)
    (RES / "cv_hnsr_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("PART 3 (5-FOLD HNSR) COMPLETE")

if __name__ == "__main__":
    main()
