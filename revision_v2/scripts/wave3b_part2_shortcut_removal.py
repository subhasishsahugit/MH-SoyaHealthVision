import os, sys, gc, json, time
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import cv2
import torch
import torch.nn as nn
from torch.amp import GradScaler, autocast
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from torchvision import transforms
from PIL import Image
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, MEAN, STD, set_seed, build_any_model, get_parameter_groups, eval_logits
)

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FIG = ROOT / "revision_v2" / "figures"
WB = ROOT / "revision_v2" / "wave3b_runs"
CACHE_RE = WB / "cache_reencode"
CACHE_LO = WB / "cache_leafonly"
CACHE_BG = WB / "cache_bgonly"
OUT_DIR = WB / "part2"
for d in [FIG, CACHE_RE, CACHE_LO, CACHE_BG, OUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
CLS_TO_IDX = {c: i for i, c in enumerate(LEAF6_CLASSES)}

def make_leaf_mask(rgb_320):
    hsv = cv2.cvtColor(rgb_320, cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    r = rgb_320[:, :, 0].astype(np.float32)
    g = rgb_320[:, :, 1].astype(np.float32)
    b = rgb_320[:, :, 2].astype(np.float32)
    exg = 2.0 * g - r - b

    # Leaf hues: green, yellow-green, and rust/brown necrotic hues (H 8..95), with sufficient saturation and brightness
    hsv_leaf = (H >= 8) & (H <= 95) & (S >= 28) & (V >= 28)
    exg_leaf = (exg > 12.0) & (V >= 25)
    # Exclude bright neutral glare/sky
    not_glare = ~((S < 22) & (V > 205))
    mask = ((hsv_leaf | exg_leaf) & not_glare).astype(np.uint8)

    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    k9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k5)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k9)

    # Keep connected components >= 1.5% of image area
    num_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    clean_mask = np.zeros_like(mask)
    min_area = 0.015 * 320 * 320
    for idx in range(1, num_lbl):
        if stats[idx, cv2.CC_STAT_AREA] >= min_area:
            clean_mask[labels == idx] = 1

    # Fill interior holes using floodfill
    ff = clean_mask.copy()
    h, w = ff.shape
    ff_mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(ff, ff_mask, (0, 0), 2)
    holes = (ff == 0).astype(np.uint8)
    clean_mask = (clean_mask | holes).astype(np.uint8)

    cov = float(clean_mask.mean())
    used_fallback = False
    if cov < 0.15 or cov > 0.95:
        used_fallback = True
        clean_mask = np.zeros((320, 320), dtype=np.uint8)
        cv2.ellipse(clean_mask, (160, 160), (128, 128), 0, 0, 360, 1, -1)
        cov = float(clean_mask.mean())
    return clean_mask, cov, used_fallback

def prepare_caches(leaf_df):
    cov_by_cls = defaultdict(list)
    fb_by_cls = defaultdict(int)
    sample_vis = {}
    meta_rows = []

    for _, row in leaf_df.iterrows():
        rp = str(row["relpath"])
        cls = str(row["cls"])
        stem_rel = Path(rp).with_suffix(".jpg")
        p_re = CACHE_RE / stem_rel
        p_lo = CACHE_LO / stem_rel
        p_bg = CACHE_BG / stem_rel

        if not (p_re.exists() and p_lo.exists() and p_bg.exists()):
            p_raw = ROOT / "data" / "images" / rp
            with Image.open(p_raw) as im:
                im = im.convert("RGB")
                w, h = im.size
                s = min(w, h)
                left, top = (w - s) // 2, (h - s) // 2
                sq = im.crop((left, top, left + s, top + s)).resize((320, 320), Image.Resampling.BILINEAR)
            p_re.parent.mkdir(parents=True, exist_ok=True)
            sq.save(p_re, format="JPEG", quality=85)

            arr = np.asarray(sq, dtype=np.uint8)
            mask, cov, fb = make_leaf_mask(arr)
            m3 = mask[:, :, None].astype(bool)
            gray = np.full_like(arr, 128)
            lo_arr = np.where(m3, arr, gray)
            bg_arr = np.where(~m3, arr, gray)

            p_lo.parent.mkdir(parents=True, exist_ok=True)
            p_bg.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(lo_arr).save(p_lo, format="JPEG", quality=85)
            Image.fromarray(bg_arr).save(p_bg, format="JPEG", quality=85)
        else:
            arr = np.asarray(Image.open(p_re).convert("RGB"), dtype=np.uint8)
            mask, cov, fb = make_leaf_mask(arr)

        cov_by_cls[cls].append(cov * 100.0)
        if fb:
            fb_by_cls[cls] += 1
        if cls not in sample_vis and int(row["fold_group"]) == 0:
            sample_vis[cls] = (p_re, p_lo, p_bg)

        sz = p_re.stat().st_size
        meta_rows.append({"fold": int(row["fold_group"]), "cls": cls, "w": 320, "h": 320, "ar": 1.0, "bytes": sz, "bpp": sz / (320.0 * 320.0)})

    # Visual sanity grid
    fig, axes = plt.subplots(6, 3, figsize=(9, 16), dpi=200)
    for i, c in enumerate(LEAF6_CLASSES):
        p_re, p_lo, p_bg = sample_vis[c]
        for j, (pt, ttl) in enumerate([(p_re, "1:1 Re-encode"), (p_lo, "Leaf-Only"), (p_bg, "BG-Only")]):
            axes[i, j].imshow(Image.open(pt))
            axes[i, j].axis("off")
            if i == 0:
                axes[i, j].set_title(ttl, fontsize=11)
        axes[i, 0].set_ylabel(c, fontsize=9)
    plt.tight_layout()
    fig.savefig(FIG / "fig_leaf_mask_sanity.png", dpi=200)
    plt.close(fig)

    # Metadata GBDT probe on re-encoded images
    mdf = pd.DataFrame(meta_rows)
    tr_m = mdf[mdf["fold"].isin([2, 3, 4])]
    te_m = mdf[mdf["fold"] == 0]
    cols = ["w", "h", "ar", "bytes", "bpp"]
    clf = HistGradientBoostingClassifier(random_state=42)
    clf.fit(tr_m[cols], tr_m["cls"])
    yp_m = clf.predict(te_m[cols])
    gbdt_re = {
        "acc": float(accuracy_score(te_m["cls"], yp_m) * 100.0),
        "macro_f1": float(f1_score(te_m["cls"], yp_m, average="macro") * 100.0),
        "healthy_f1": float(f1_score(te_m["cls"] == "healthy", yp_m == "healthy") * 100.0),
    }

    cov_summary = {c: {"mean_cov_pct": float(np.mean(cov_by_cls[c])), "fallback_count": int(fb_by_cls[c]), "n": len(cov_by_cls[c])} for c in LEAF6_CLASSES}
    return cov_summary, gbdt_re

class Cached320DS(Dataset):
    def __init__(self, df, cache_root, tf):
        self.paths = [cache_root / Path(str(r["relpath"])).with_suffix(".jpg") for _, r in df.iterrows()]
        self.labels = [CLS_TO_IDX[r["cls"]] for _, r in df.iterrows()]
        self.tf = tf
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            return self.tf(im.convert("RGB")), self.labels[idx]

def score_predictions(yt, yp):
    hi = LEAF6_CLASSES.index("healthy")
    dis_idx = [i for i in range(6) if i != hi]
    md = yt != hi
    return {
        "acc": float(accuracy_score(yt, yp) * 100.0),
        "macro_f1_6": float(f1_score(yt, yp, average="macro") * 100.0),
        "macro_f1_5dis": float(f1_score(yt[md], yp[md], labels=dis_idx, average="macro", zero_division=0) * 100.0),
        "healthy_f1": float(f1_score(yt == hi, yp == hi, zero_division=0) * 100.0),
        "healthy_prec": float(precision_score(yt == hi, yp == hi, zero_division=0) * 100.0),
        "healthy_rec": float(recall_score(yt == hi, yp == hi, zero_division=0) * 100.0),
    }

def run_320_experiment(run_name, arch, leaf_df, cache_root):
    ckpt_p = OUT_DIR / f"{run_name}_best.pt"
    npz_p = OUT_DIR / f"preds_{run_name}.npz"
    json_p = OUT_DIR / f"run_{run_name}.json"
    if npz_p.exists() and json_p.exists():
        print(f"[REUSE] {run_name}")
        return json.loads(json_p.read_text(encoding="utf-8"))

    set_seed(42)
    tr_df = leaf_df[leaf_df["fold_group"].isin([2, 3, 4])].reset_index(drop=True)
    va_df = leaf_df[leaf_df["fold_group"] == 1].reset_index(drop=True)
    te_df = leaf_df[leaf_df["fold_group"] == 0].reset_index(drop=True)

    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(320, scale=(0.55, 1.0), ratio=(0.8, 1.25)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(25),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    eval_tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])

    tr_ds = Cached320DS(tr_df, cache_root, train_tf)
    va_ds = Cached320DS(va_df, cache_root, eval_tf)
    te_ds = Cached320DS(te_df, cache_root, eval_tf)

    w_map = {CLS_TO_IDX[c]: 1.0 / max(1, int((tr_df["cls"] == c).sum())) for c in LEAF6_CLASSES}
    sampler = WeightedRandomSampler([w_map[CLS_TO_IDX[c]] for c in tr_df["cls"]], num_samples=len(tr_df), replacement=True)
    tr_loader = DataLoader(tr_ds, batch_size=16, sampler=sampler, num_workers=0, pin_memory=True)
    va_loader = DataLoader(va_ds, batch_size=32, shuffle=False, num_workers=0, pin_memory=True)
    te_loader = DataLoader(te_ds, batch_size=32, shuffle=False, num_workers=0, pin_memory=True)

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
        for x, y in tr_loader:
            x, y = x.to(DEVICE, non_blocking=True), y.to(DEVICE, non_blocking=True)
            opt.zero_grad()
            with autocast("cuda", enabled=True):
                loss = criterion(model(x), y)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update()
        if ep >= 3: sched.step()
        lv, yv = eval_logits(model, va_loader)
        vf1 = f1_score(yv, np.argmax(lv, axis=1), average="macro") * 100.0
        hist.append({"epoch": ep, "val_f1": vf1})
        if vf1 > best_vf1:
            best_vf1 = vf1
            torch.save({"model": model.state_dict(), "val_f1": vf1}, ckpt_p)

    train_s = time.perf_counter() - t0
    pd.DataFrame(hist).to_csv(OUT_DIR / f"{run_name}_history.csv", index=False)

    model.load_state_dict(torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"], strict=True)
    lv, yv = eval_logits(model, va_loader)
    lt, yt = eval_logits(model, te_loader)
    yp = np.argmax(lt, axis=1)
    np.savez(npz_p, y=yt, logits_test=lt, logits_val=lv, y_val=yv, p=torch.softmax(torch.tensor(lt), dim=1).numpy())

    res = score_predictions(yt, yp)
    res.update({"run_name": run_name, "arch": arch, "val_f1": float(best_vf1), "train_s": float(train_s)})
    json_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    del model, opt, scaler; gc.collect(); torch.cuda.empty_cache()
    print(f"[DONE] {run_name}: Acc={res['acc']:.2f}%, F1={res['macro_f1_6']:.2f}%, H_F1={res['healthy_f1']:.2f}%, {train_s:.1f}s")
    return res

def main():
    splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
    leaf_df = splits_df[(splits_df["task"] == "leaf") & (splits_df["cls"].isin(LEAF6_CLASSES))].copy()

    print("[2] Preparing 1:1 re-encoded, leaf-only, and bg-only caches...")
    cov_summary, gbdt_re = prepare_caches(leaf_df)

    # Zero-shot eval of original clean checkpoints on leaf-only test images
    te_df = leaf_df[leaf_df["fold_group"] == 0].reset_index(drop=True)
    eval_tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
    te_lo_ld = DataLoader(Cached320DS(te_df, CACHE_LO, eval_tf), batch_size=32, shuffle=False, num_workers=0)
    zs_leafonly = {}
    for arch in ["convnext_tiny", "mobilevitv2_100"]:
        sd = torch.load(RUNS / f"leaf6_{arch}_best.pt", map_location="cpu", weights_only=False)["model"]
        m, _ = build_any_model(arch, 6, pretrained=False)
        m.load_state_dict(sd, strict=True)
        m = m.to(DEVICE).eval()
        lt, yt = eval_logits(m, te_lo_ld)
        zs_leafonly[arch] = score_predictions(yt, np.argmax(lt, axis=1))
        del m; gc.collect(); torch.cuda.empty_cache()

    runs_out = []
    for tag, croot in [("reencode", CACHE_RE), ("leafonly", CACHE_LO), ("bgonly", CACHE_BG)]:
        for arch in ["convnext_tiny", "mobilevitv2_100"]:
            r = run_320_experiment(f"leaf6_{tag}_{arch}", arch, leaf_df, croot)
            r["experiment"] = tag
            runs_out.append(r)

    pd.DataFrame(runs_out).to_csv(RES / "wave3b_part2_shortcut_removal.csv", index=False)
    (RES / "wave3b_part2_summary.json").write_text(json.dumps({
        "mask_coverage": cov_summary,
        "gbdt_reencode": gbdt_re,
        "zeroshot_clean_on_leafonly": zs_leafonly,
        "runs": runs_out,
    }, indent=2), encoding="utf-8")
    print("WAVE 3B PART 2 COMPLETE")

if __name__ == "__main__":
    main()
