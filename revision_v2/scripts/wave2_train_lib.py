import os, sys, gc, json, time, math, random
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.amp import GradScaler, autocast
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from torchvision import transforms
import timm
from PIL import Image
from sklearn.metrics import (
    accuracy_score, f1_score, matthews_corrcoef, cohen_kappa_score, roc_auc_score
)

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
from src.models import build_backbone, replace_linear_head, get_parameter_groups

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def get_transforms(resolution=320, acq_inv=False):
    aug_list = [
        transforms.RandomResizedCrop(resolution, scale=(0.55, 1.0), ratio=(0.8, 1.25)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(25),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),
    ]
    if acq_inv:
        aug_list.extend([
            transforms.RandomGrayscale(p=0.20),
            transforms.RandomApply([transforms.GaussianBlur(kernel_size=5, sigma=(0.1, 2.5))], p=0.30),
        ])
    aug_list.extend([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
    train_tf = transforms.Compose(aug_list)

    eval_resize = 512 if resolution == 448 else int(resolution * 1.14)
    eval_tf = transforms.Compose([
        transforms.Resize(eval_resize, interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.CenterCrop(resolution),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return train_tf, eval_tf

class SoyDS(Dataset):
    def __init__(self, df, cls_to_idx, transform=None, use_raw_only=False):
        self.records = df.to_dict(orient="records")
        self.cls_to_idx = cls_to_idx
        self.transform = transform
        self.use_raw_only = use_raw_only

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        rec = self.records[idx]
        if self.use_raw_only:
            p = ROOT / "data" / "images" / str(rec["relpath"])
        else:
            p = ROOT / "data" / "cache" / str(rec["cache_rel"])
            if not p.exists():
                p = ROOT / "data" / "images" / str(rec["relpath"])
        with Image.open(p) as im:
            im = im.convert("RGB")
            if self.transform:
                im = self.transform(im)
        return im, self.cls_to_idx[rec["cls"]]

class ClassBalancedFocalLoss(nn.Module):
    def __init__(self, class_counts, beta=0.999, gamma=2.0):
        super().__init__()
        eff = 1.0 - np.power(beta, class_counts)
        w = (1.0 - beta) / np.maximum(eff, 1e-12)
        w = w / np.mean(w)
        self.register_buffer("weights", torch.tensor(w, dtype=torch.float32))
        self.gamma = gamma

    def forward(self, logits, targets):
        ce = F.cross_entropy(logits, targets, reduction="none")
        pt = torch.exp(-ce)
        w = self.weights[targets]
        return (w * ((1.0 - pt) ** self.gamma) * ce).mean()

def build_any_model(arch, num_classes, pretrained=True):
    if arch in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
        return build_backbone(arch, num_classes, pretrained=pretrained)
    m = timm.create_model(arch, pretrained=pretrained, num_classes=num_classes)
    head = None
    if hasattr(m, "head") and hasattr(m.head, "fc") and isinstance(m.head.fc, nn.Linear):
        head = m.head.fc
    elif hasattr(m, "head") and isinstance(m.head, nn.Linear):
        head = m.head
    elif hasattr(m, "fc") and isinstance(m.fc, nn.Linear):
        head = m.fc
    elif hasattr(m, "classifier") and isinstance(m.classifier, nn.Linear):
        head = m.classifier
    if head is None:
        head = replace_linear_head(m, num_classes)
    return m, head

def ece_15(probs, y_true, n_bins=15):
    conf = np.max(probs, axis=1)
    pred = np.argmax(probs, axis=1)
    acc = (pred == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        m = (conf > bins[i]) & (conf <= bins[i + 1]) if i > 0 else (conf >= bins[i]) & (conf <= bins[i + 1])
        if np.any(m):
            ece += (np.sum(m) / len(y_true)) * abs(np.mean(acc[m]) - np.mean(conf[m]))
    return float(ece)

def fit_temperature(logits_val, y_val):
    lv = torch.tensor(logits_val, dtype=torch.float32, device=DEVICE)
    yv = torch.tensor(y_val, dtype=torch.long, device=DEVICE)
    T = nn.Parameter(torch.ones(1, device=DEVICE))
    opt = torch.optim.LBFGS([T], lr=0.01, max_iter=100)
    crit = nn.CrossEntropyLoss()
    def closure():
        opt.zero_grad()
        loss = crit(lv / T.clamp(min=0.05, max=10.0), yv)
        loss.backward()
        return loss
    opt.step(closure)
    return float(T.clamp(min=0.05, max=10.0).item())

def mcnemar_exact(y_true, pred_a, pred_b):
    from scipy.stats import binomtest
    ca = (pred_a == y_true)
    cb = (pred_b == y_true)
    n01 = int(np.sum((~ca) & cb))
    n10 = int(np.sum(ca & (~cb)))
    n = n01 + n10
    if n == 0:
        return 1.0, n01, n10
    p = float(binomtest(min(n01, n10), n, 0.5, alternative="two-sided").pvalue)
    return p, n01, n10

@torch.inference_mode()
def eval_logits(model, loader):
    model.eval()
    ls, ys = [], []
    for x, y in loader:
        x = x.to(DEVICE, non_blocking=True)
        with autocast("cuda", enabled=True):
            out = model(x)
        ls.append(out.float().cpu().numpy())
        ys.append(y.numpy())
    return np.concatenate(ls, axis=0), np.concatenate(ys, axis=0)

def run_training_job(
    run_name, arch, df_task, classes, fold_col, out_dir,
    resolution=320, batch_size=16, grad_accum=1, epochs=15,
    use_cb_focal=False, acq_inv=False, use_raw_only=False, seed=42, reuse=True
):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_p = out_dir / f"{run_name}_best.pt"
    npz_p = out_dir / f"preds_{run_name}.npz"
    hist_p = out_dir / f"{run_name}_history.csv"
    json_p = out_dir / f"run_{run_name}.json"

    if reuse and ckpt_p.exists() and npz_p.exists() and json_p.exists():
        print(f"[REUSE] Skipping {run_name} (already on disk)")
        return json.loads(json_p.read_text(encoding="utf-8"))

    set_seed(seed)
    cls_to_idx = {c: i for i, c in enumerate(classes)}
    sub = df_task[df_task["cls"].isin(classes)].copy()
    tr_df = sub[sub[fold_col].isin([2, 3, 4])].reset_index(drop=True)
    va_df = sub[sub[fold_col] == 1].reset_index(drop=True)
    te_df = sub[sub[fold_col] == 0].reset_index(drop=True)

    train_tf, eval_tf = get_transforms(resolution, acq_inv=acq_inv)
    tr_ds = SoyDS(tr_df, cls_to_idx, transform=train_tf, use_raw_only=use_raw_only)
    va_ds = SoyDS(va_df, cls_to_idx, transform=eval_tf, use_raw_only=use_raw_only)
    te_ds = SoyDS(te_df, cls_to_idx, transform=eval_tf, use_raw_only=use_raw_only)

    counts = np.array([int((tr_df["cls"] == c).sum()) for c in classes])
    if use_cb_focal:
        tr_loader = DataLoader(tr_ds, batch_size=batch_size, shuffle=True, num_workers=0, pin_memory=True)
        criterion = ClassBalancedFocalLoss(counts, beta=0.999, gamma=2.0).to(DEVICE)
    else:
        w_map = {cls_to_idx[c]: 1.0 / max(1, int((tr_df["cls"] == c).sum())) for c in classes}
        weights = [w_map[cls_to_idx[c]] for c in tr_df["cls"]]
        sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)
        tr_loader = DataLoader(tr_ds, batch_size=batch_size, sampler=sampler, num_workers=0, pin_memory=True)
        criterion = nn.CrossEntropyLoss(label_smoothing=0.1)

    va_loader = DataLoader(va_ds, batch_size=batch_size, shuffle=False, num_workers=0, pin_memory=True)
    te_loader = DataLoader(te_ds, batch_size=batch_size, shuffle=False, num_workers=0, pin_memory=True)

    model, head = build_any_model(arch, len(classes), pretrained=True)
    model = model.to(DEVICE)
    params_m = sum(p.numel() for p in model.parameters()) / 1e6

    # Stage 1: 2 frozen-head warmup epochs at lr=3e-3
    for p in model.parameters():
        p.requires_grad = False
    for p in head.parameters():
        p.requires_grad = True
    opt = torch.optim.AdamW(head.parameters(), lr=3e-3, weight_decay=0.05)
    scaler = GradScaler("cuda")

    torch.cuda.reset_peak_memory_stats(DEVICE)
    t0 = time.perf_counter()
    best_val_f1 = -1.0
    hist_rows = []

    for ep in range(1, epochs + 1):
        if ep == 3:
            for p in model.parameters():
                p.requires_grad = True
            pg = get_parameter_groups(model, head, base_lr=3e-3, backbone_lr_ratio=0.1)
            opt = torch.optim.AdamW(pg, weight_decay=0.05)
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs - 2, eta_min=0.0)

        model.train()
        opt.zero_grad()
        tr_loss = 0.0
        for step, (x, y) in enumerate(tr_loader):
            x, y = x.to(DEVICE, non_blocking=True), y.to(DEVICE, non_blocking=True)
            with autocast("cuda", enabled=True):
                loss = criterion(model(x), y) / grad_accum
            scaler.scale(loss).backward()
            if (step + 1) % grad_accum == 0 or (step + 1) == len(tr_loader):
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad()
            tr_loss += loss.item() * grad_accum

        if ep >= 3:
            sched.step()

        lv, yv = eval_logits(model, va_loader)
        pv = np.argmax(lv, axis=1)
        vf1 = f1_score(yv, pv, average="macro") * 100.0
        vacc = accuracy_score(yv, pv) * 100.0
        hist_rows.append({"epoch": ep, "train_loss": tr_loss / max(1, len(tr_loader)), "val_acc": vacc, "val_f1": vf1})
        if vf1 > best_val_f1:
            best_val_f1 = vf1
            torch.save({"model": model.state_dict(), "arch": arch, "classes": classes, "epoch": ep, "val_f1": vf1}, ckpt_p)

    train_s = time.perf_counter() - t0
    peak_vram_gb = torch.cuda.max_memory_allocated(DEVICE) / (1024 ** 3)
    pd.DataFrame(hist_rows).to_csv(hist_p, index=False)

    # Load best checkpoint and evaluate ONCE on Val & Test
    best_sd = torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"]
    model.load_state_dict(best_sd, strict=True)
    lv, yv = eval_logits(model, va_loader)
    lt, yt = eval_logits(model, te_loader)

    T = fit_temperature(lv, yv)
    pr_raw = torch.softmax(torch.tensor(lt), dim=1).numpy()
    pr_cal = torch.softmax(torch.tensor(lt / T), dim=1).numpy()
    yp = np.argmax(pr_raw, axis=1)

    np.savez(npz_p, y=yt, p=pr_raw, p_cal=pr_cal, logits_test=lt, logits_val=lv, y_val=yv, T=T, classes=classes)

    acc = accuracy_score(yt, yp) * 100.0
    f1 = f1_score(yt, yp, average="macro") * 100.0
    per_cls_f1 = f1_score(yt, yp, average=None, zero_division=0) * 100.0
    per_cls_dict = {c: float(per_cls_f1[i]) for i, c in enumerate(classes)}
    mcc = float(matthews_corrcoef(yt, yp))
    kappa = float(cohen_kappa_score(yt, yp))
    try:
        auc = float(roc_auc_score(yt, pr_raw, multi_class="ovr", average="macro"))
    except Exception:
        auc = float("nan")
    ece_r, ece_c = ece_15(pr_raw, yt), ece_15(pr_cal, yt)

    f1_5dis = None
    if "healthy" in classes and len(classes) == 6:
        hi = classes.index("healthy")
        dis_idx = [i for i in range(6) if i != hi]
        md = yt != hi
        f1_5dis = float(f1_score(yt[md], yp[md], labels=dis_idx, average="macro", zero_division=0) * 100.0)

    res = {
        "run_name": run_name, "arch": arch, "resolution": resolution,
        "params_M": float(params_m), "train_s": float(train_s), "peak_vram_gb": float(peak_vram_gb),
        "val_f1": float(best_val_f1), "test_acc": float(acc), "test_f1": float(f1),
        "test_5dis_f1": f1_5dis, "per_cls_f1": per_cls_dict,
        "mcc": mcc, "kappa": kappa, "auc": auc, "T": float(T),
        "ece_raw": float(ece_r), "ece_cal": float(ece_c),
        "n_test": int(len(yt)), "errors": int(np.sum(yt != yp)),
    }
    json_p.write_text(json.dumps(res, indent=2), encoding="utf-8")

    del model, opt, scaler
    gc.collect()
    torch.cuda.empty_cache()
    print(f"[DONE] {run_name}: Acc={acc:.2f}%, F1={f1:.2f}%, ValF1={best_val_f1:.2f}%, {train_s:.1f}s")
    return res
