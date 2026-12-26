import os, sys, gc, json, time, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.amp import GradScaler, autocast
from torch.utils.data import DataLoader, WeightedRandomSampler
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, set_seed, get_transforms, SoyDS, build_any_model,
    get_parameter_groups, eval_logits, fit_temperature, ece_15
)

RES = ROOT / "revision_v2" / "results"
OUT_DIR = ROOT / "revision_v2" / "wave3a_runs" / "diag_convnextv2_lr1e4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]

def main():
    # 1. Inspect head_of / build_any_model on convnextv2_tiny.fcmae_ft_in1k
    m, head = build_any_model("convnextv2_tiny.fcmae_ft_in1k", 6, pretrained=False)
    total_params = sum(p.numel() for p in m.parameters())
    head_params = sum(p.numel() for p in head.parameters())
    grn_params = sum(p.numel() for n, p in m.named_parameters() if "grn" in n.lower())
    norm_params = sum(p.numel() for n, p in m.named_parameters() if "norm" in n.lower())

    # Simulate epoch 1-2 freeze and epoch 3 unfreeze
    for p in m.parameters(): p.requires_grad = False
    for p in head.parameters(): p.requires_grad = True
    frozen_trainable = sum(p.numel() for p in m.parameters() if p.requires_grad)
    for p in m.parameters(): p.requires_grad = True
    unfrozen_trainable = sum(p.numel() for p in m.parameters() if p.requires_grad)
    del m

    hist_3e4 = pd.read_csv(ROOT / "revision_v2" / "wave2_runs" / "partD" / "base_convnextv2_tiny_history.csv")
    run_3e4 = json.loads((ROOT / "revision_v2" / "wave2_runs" / "partD" / "run_base_convnextv2_tiny.json").read_text(encoding="utf-8"))

    # 2. Run diagnostic Fold-0 Seed-42 with backbone lr=1e-4, head lr=1e-3
    json_p = OUT_DIR / "run_diag_lr1e4.json"
    if json_p.exists():
        run_1e4 = json.loads(json_p.read_text(encoding="utf-8"))
    else:
        splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
        leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
        set_seed(42)
        cls_to_idx = {c: i for i, c in enumerate(LEAF6_CLASSES)}
        sub = leaf_df[leaf_df["cls"].isin(LEAF6_CLASSES)].copy()
        tr_df = sub[sub["fold_group"].isin([2, 3, 4])].reset_index(drop=True)
        va_df = sub[sub["fold_group"] == 1].reset_index(drop=True)
        te_df = sub[sub["fold_group"] == 0].reset_index(drop=True)

        train_tf, eval_tf = get_transforms(320)
        tr_ds = SoyDS(tr_df, cls_to_idx, transform=train_tf)
        va_ds = SoyDS(va_df, cls_to_idx, transform=eval_tf)
        te_ds = SoyDS(te_df, cls_to_idx, transform=eval_tf)

        w_map = {cls_to_idx[c]: 1.0 / max(1, int((tr_df["cls"] == c).sum())) for c in LEAF6_CLASSES}
        sampler = WeightedRandomSampler([w_map[cls_to_idx[c]] for c in tr_df["cls"]], num_samples=len(tr_df), replacement=True)
        tr_loader = DataLoader(tr_ds, batch_size=16, sampler=sampler, num_workers=0, pin_memory=True)
        va_loader = DataLoader(va_ds, batch_size=16, shuffle=False, num_workers=0, pin_memory=True)
        te_loader = DataLoader(te_ds, batch_size=16, shuffle=False, num_workers=0, pin_memory=True)

        model, head = build_any_model("convnextv2_tiny.fcmae_ft_in1k", 6, pretrained=True)
        model = model.to(DEVICE)
        criterion = nn.CrossEntropyLoss(label_smoothing=0.1)

        for p in model.parameters(): p.requires_grad = False
        for p in head.parameters(): p.requires_grad = True
        opt = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=0.05)
        scaler = GradScaler("cuda")
        t0 = time.perf_counter()
        best_vf1 = -1.0
        ckpt_p = OUT_DIR / "diag_lr1e4_best.pt"
        hist = []
        for ep in range(1, 16):
            if ep == 3:
                for p in model.parameters(): p.requires_grad = True
                pg = get_parameter_groups(model, head, base_lr=1e-3, backbone_lr_ratio=0.1)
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
                torch.save({"model": model.state_dict(), "val_f1": vf1}, ckpt_p)

        train_s = time.perf_counter() - t0
        pd.DataFrame(hist).to_csv(OUT_DIR / "diag_lr1e4_history.csv", index=False)
        model.load_state_dict(torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"], strict=True)
        lv, yv = eval_logits(model, va_loader)
        lt, yt = eval_logits(model, te_loader)
        yp = np.argmax(lt, axis=1)
        run_1e4 = {
            "val_f1": float(best_vf1), "test_acc": float(accuracy_score(yt, yp) * 100.0),
            "test_f1": float(f1_score(yt, yp, average="macro") * 100.0), "train_s": float(train_s)
        }
        json_p.write_text(json.dumps(run_1e4, indent=2), encoding="utf-8")
        del model, opt, scaler; gc.collect(); torch.cuda.empty_cache()

    # 3. Part 4: External Dataset Availability Check
    ext_hits = []
    for base in [Path("D:/"), Path(r"C:\Users\NITRO")]:
        try:
            for d in base.iterdir():
                if d.is_dir() and d.name.lower() not in {"mhsoy2", "mhsoy2_submission", "games", "iobit", "ik_llama", "ups"}:
                    if any(k in d.name.lower() for k in ["plantdoc", "soy", "mendeley", "6fhphxg297", "leaf"]):
                        ext_hits.append(str(d))
        except Exception:
            pass

    net_ok = False
    net_msg = ""
    try:
        req = urllib.request.Request("https://api.github.com/repos/pratikkayal/PlantDoc-Dataset", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            net_ok = (resp.status == 200)
            net_msg = f"HTTP {resp.status} (PlantDoc GitHub reachable)"
    except Exception as e:
        net_msg = f"Reachability check failed: {e}"

    summary = {
        "head_audit": {
            "total_params": total_params, "head_params": head_params,
            "grn_params": grn_params, "norm_params": norm_params,
            "frozen_trainable": frozen_trainable, "unfrozen_trainable": unfrozen_trainable,
            "head_replacement_ok": (head_params == 768 * 6 + 6 and frozen_trainable == head_params and unfrozen_trainable == total_params)
        },
        "lr3e4": {"val_f1": run_3e4["val_f1"], "test_acc": run_3e4["test_acc"], "test_f1": run_3e4["test_f1"], "ep_vals": hist_3e4["val_f1"].tolist()},
        "lr1e4": run_1e4,
        "external_local_hits": ext_hits,
        "external_internet_ok": net_ok,
        "external_internet_msg": net_msg,
    }
    (RES / "wave3a_part1_part4_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("PART 1 & 4 COMPLETE")

if __name__ == "__main__":
    main()
