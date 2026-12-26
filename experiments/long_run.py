"""Controlled epoch-length experiment.

Everything here is a copy of the notebook pipeline (same splits.csv, same
transforms, same model builders, same optimiser/schedule). The ONLY change is
the epoch budget, which is passed on the command line. Results are written to
experiments/long_runs/ so the paper's runs/ directory is never overwritten.

Usage:
    python long_run.py --task leaf4 --arch convnext_tiny --epochs 40
    python long_run.py --task leaf6 --arch all --epochs 40
"""

import argparse
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.amp import autocast, GradScaler
from torch.utils.data import DataLoader, Subset, WeightedRandomSampler
from torchvision import transforms, models, datasets
from sklearn.metrics import f1_score

import timm

WORK = Path(__file__).resolve().parents[1]
CACHE = WORK / "data" / "cache"
META = WORK / "data" / "meta"
OUT = WORK / "experiments" / "long_runs"
OUT.mkdir(parents=True, exist_ok=True)

IMGSZ = 320
BATCH = 16
WORKERS = 0
TEST_FOLD = 0
VAL_FOLD = 1
SEED = 42
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

LEAF4 = ["healthy", "mosaic_virus", "rust", "pest_attack"]
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]


def seed_everything(s=SEED):
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(s)
        torch.cuda.manual_seed_all(s)


torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True
if hasattr(torch, "set_float32_matmul_precision"):
    torch.set_float32_matmul_precision("high")


def tf_train(res):
    return transforms.Compose([
        transforms.RandomResizedCrop(res, scale=(0.55, 1.0), ratio=(0.8, 1.25)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(25),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


def tf_eval(res):
    return transforms.Compose([
        transforms.Resize(int(res * 1.14)),
        transforms.CenterCrop(res),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


def _restrict(ds, keep_cls):
    if not keep_cls:
        return ds
    keep = set(keep_cls)
    old = list(ds.classes)
    new = [c for c in old if c in keep]
    remap = {old.index(c): j for j, c in enumerate(new)}
    ds.samples = [(p, remap[t]) for p, t in ds.samples if t in remap]
    ds.targets = [t for _, t in ds.samples]
    ds.classes = new
    ds.class_to_idx = {c: i for i, c in enumerate(new)}
    return ds


def make_loader(task, part="train", res=IMGSZ, bs=BATCH, workers=WORKERS,
                classes_keep=None):
    tf = tf_train(res) if part == "train" else tf_eval(res)
    ds = _restrict(datasets.ImageFolder(CACHE / task, transform=tf), classes_keep)
    sp = pd.read_csv(META / "splits.csv")
    sp = sp[sp.task == task]
    fold_of = dict(zip(sp.cache_rel, sp.fold))
    rel = [Path(p).relative_to(CACHE).as_posix() for p, _ in ds.samples]
    folds = np.array([fold_of.get(r, -1) for r in rel])

    if part == "test":
        mask = folds == TEST_FOLD
    elif part == "val":
        mask = folds == VAL_FOLD
    elif part == "train":
        mask = (folds >= 0) & (folds != TEST_FOLD) & (folds != VAL_FOLD)
    else:
        raise ValueError(part)

    idx = np.flatnonzero(mask).tolist()
    y = np.array([ds.samples[i][1] for i in idx])
    kw = dict(num_workers=workers, pin_memory=True, persistent_workers=workers > 0)

    if part == "train":
        cnt = np.bincount(y, minlength=len(ds.classes))
        w = torch.DoubleTensor((1.0 / np.maximum(cnt, 1))[y])
        sampler = WeightedRandomSampler(w, num_samples=len(y), replacement=True)
        dl = DataLoader(Subset(ds, idx), batch_size=bs, sampler=sampler,
                        drop_last=True, **kw)
    else:
        dl = DataLoader(Subset(ds, idx), batch_size=bs, shuffle=False, **kw)
    return dl, y, ds.classes


def head_of(model, n):
    if hasattr(model, "head") and isinstance(getattr(model.head, "fc", None), nn.Linear):
        model.head.fc = nn.Linear(model.head.fc.in_features, n)
        return model.head.fc
    if hasattr(model, "head") and isinstance(model.head, nn.Linear):
        model.head = nn.Linear(model.head.in_features, n)
        return model.head
    if hasattr(model, "heads") and isinstance(getattr(model.heads, "head", None), nn.Linear):
        model.heads.head = nn.Linear(model.heads.head.in_features, n)
        return model.heads.head
    if hasattr(model, "classifier"):
        c = model.classifier
        if isinstance(c, nn.Linear):
            model.classifier = nn.Linear(c.in_features, n)
            return model.classifier
        for i in reversed(range(len(c))):
            if isinstance(c[i], nn.Linear):
                c[i] = nn.Linear(c[i].in_features, n)
                return c[i]
    if hasattr(model, "fc") and isinstance(model.fc, nn.Linear):
        model.fc = nn.Linear(model.fc.in_features, n)
        return model.fc
    raise ValueError(f"No classifier head found on {type(model).__name__}")


def build_model(arch, n):
    if arch == "convnext_tiny":
        m = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT)
    elif arch == "swin_t":
        m = models.swin_t(weights=models.Swin_T_Weights.DEFAULT)
    elif arch == "mobilevitv2_100":
        m = timm.create_model("mobilevitv2_100", pretrained=True, num_classes=1000)
    else:
        raise ValueError(arch)
    return m, head_of(m, n)


def train(arch, task, classes_keep, epochs, tag, lr=3e-3, warmup=2,
          res=IMGSZ, bs=BATCH, workers=WORKERS, seed=SEED):
    seed_everything(seed)
    outdir = OUT / tag
    outdir.mkdir(parents=True, exist_ok=True)

    tr_dl, ytr, _ = make_loader(task, "train", res, bs, workers, classes_keep)
    va_dl, yva, _ = make_loader(task, "val", res, bs, workers, classes_keep)
    te_dl, yte, _ = make_loader(task, "test", res, bs, workers, classes_keep)
    classes = list(tr_dl.dataset.dataset.classes)
    n_cls = len(classes)
    print(f"[{tag}] train={len(ytr)} val={len(yva)} test={len(yte)} classes={classes}",
          flush=True)

    model, head = build_model(arch, n_cls)
    model = model.to(DEVICE)
    head_params = list(head.parameters())
    head_ids = {id(p) for p in head_params}
    backbone = [p for p in model.parameters() if id(p) not in head_ids]

    for p in backbone:
        p.requires_grad = False
    opt = torch.optim.AdamW(head_params, lr=lr, weight_decay=0.05)
    sched = None
    crit = nn.CrossEntropyLoss(label_smoothing=0.1)
    scaler = GradScaler("cuda")
    ckpt = outdir / f"{arch}_best.pt"
    best_f1, hist = -1.0, []

    def train_epoch():
        model.train()
        tot = n = 0
        for xb, yb in tr_dl:
            xb = xb.to(DEVICE, non_blocking=True)
            yb = yb.to(DEVICE, non_blocking=True)
            opt.zero_grad(set_to_none=True)
            with autocast("cuda"):
                loss = crit(model(xb), yb)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            tot += loss.item() * len(yb)
            n += len(yb)
        return tot / n

    @torch.no_grad()
    def evaluate(dl):
        model.eval()
        P, Y = [], []
        for xb, yb in dl:
            xb = xb.to(DEVICE, non_blocking=True)
            with autocast("cuda"):
                P.append(model(xb).softmax(1).float().cpu().numpy())
            Y.append(yb.numpy())
        P = np.concatenate(P)
        Y = np.concatenate(Y)
        pred = P.argmax(1)
        return f1_score(Y, pred, average="macro"), float((pred == Y).mean()), Y, P

    t_all = time.time()
    for ep in range(epochs):
        if ep == warmup:
            for p in backbone:
                p.requires_grad = True
            opt = torch.optim.AdamW([
                {"params": head_params, "lr": lr},
                {"params": backbone, "lr": lr / 10},
            ], weight_decay=0.05)
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(
                opt, T_max=max(1, epochs - warmup))
            print(f"  -> ep{ep+1:02d}: backbone unfrozen", flush=True)

        t0 = time.time()
        tr_loss = train_epoch()
        f1, vacc, _, _ = evaluate(va_dl)
        if sched:
            sched.step()

        if f1 > best_f1:
            best_f1 = f1
            torch.save({"model": model.state_dict(), "classes": classes,
                        "arch": arch}, ckpt)

        hist.append({"epoch": ep + 1, "loss": tr_loss, "val_f1": f1,
                     "val_acc": vacc, "sec": round(time.time() - t0, 1)})
        pd.DataFrame(hist).to_csv(outdir / f"{arch}_history.csv", index=False)
        print(f"  ep{ep+1:02d}/{epochs} | loss {tr_loss:.3f} | "
              f"val_macroF1 {f1:.4f} | val_acc {vacc:.4f} | "
              f"{time.time()-t0:.1f}s", flush=True)

    model.load_state_dict(torch.load(ckpt, map_location=DEVICE)["model"])
    f1_te, acc_te, Yte, Pte = evaluate(te_dl)
    secs = time.time() - t_all
    row = {
        "tag": tag, "task": task, "arch": arch, "classes": n_cls,
        "params_M": sum(p.numel() for p in model.parameters()) / 1e6,
        "val_macro_f1": best_f1, "accuracy": acc_te, "macro_f1": f1_te,
        "n_test": int(len(Yte)), "train_s": round(secs, 1),
        "peak_GB": torch.cuda.max_memory_allocated() / 1024**3 if torch.cuda.is_available() else 0,
        "epochs": epochs, "seed": seed, "warmup": warmup, "lr": lr,
        "res": res, "batch": bs,
    }
    np.savez(outdir / f"preds_{arch}.npz", y=Yte, p=Pte, classes=np.array(classes))
    (outdir / f"run_{arch}.json").write_text(json.dumps(row, indent=2), encoding="utf-8")
    print(f"[{tag}] DONE best_val {best_f1:.4f} | test_acc {acc_te:.4f} | "
          f"test_macroF1 {f1_te:.4f} | {secs/60:.1f} min", flush=True)

    del model
    torch.cuda.empty_cache()
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=["leaf4", "leaf6", "uav4"])
    ap.add_argument("--arch", default="all")
    ap.add_argument("--epochs", type=int, required=True)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    archs = ARCHS if a.arch == "all" else [a.arch]
    if a.task == "leaf4":
        task, keep = "leaf", LEAF4
    elif a.task == "uav4":
        task, keep = "uav", None
    else:
        task, keep = "leaf", None
    tag = a.tag or f"{a.task}_e{a.epochs}"
    rows = []
    for arch in archs:
        rows.append(train(arch, task, keep, a.epochs, tag, seed=a.seed))
        pd.DataFrame(rows).to_csv(OUT / tag / "summary.csv", index=False)
    print(pd.DataFrame(rows)[["arch", "val_macro_f1", "accuracy", "macro_f1",
                              "n_test", "train_s"]].to_string(index=False))


if __name__ == "__main__":
    main()
