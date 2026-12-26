"""Unified training and evaluation pipeline for soybean pathology benchmark tasks."""

import argparse
import json
import math
import os
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import f1_score
from torch.amp import GradScaler, autocast
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms

from src.models import build_backbone, get_parameter_groups

ROOT = Path(__file__).resolve().parents[1]
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

TASK_CONFIGS = {
    "leaf6": {
        "task_name": "leaf",
        "classes": [
            "frog_eye_leaf_spot",
            "healthy",
            "mosaic_virus",
            "pest_attack",
            "rust",
            "septoria_brown_spot",
        ],
    },
    "leaf4": {
        "task_name": "leaf",
        "classes": ["healthy", "mosaic_virus", "pest_attack", "rust"],
    },
    "uav4": {
        "task_name": "uav",
        "classes": ["healthy", "mosaic_virus", "pest_attack", "rust"],
    },
}


def set_seed(seed):
    """Sets random seeds for reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def get_transforms(resolution):
    """Returns training and validation transforms."""
    train_transform = transforms.Compose([
        transforms.RandomResizedCrop(resolution, scale=(0.55, 1.0), ratio=(0.8, 1.25)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(25),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])

    eval_transform = transforms.Compose([
        transforms.Resize(int(resolution * 1.14)),
        transforms.CenterCrop(resolution),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])

    return train_transform, eval_transform


class SoybeanDataset(Dataset):
    """Dataset wrapper reading from preprocessed resize cache or image directory."""

    def __init__(self, df, cache_dir, transform=None, raw_dir=None):
        self.records = df.to_dict(orient="records")
        self.cache_dir = Path(cache_dir)
        self.raw_dir = Path(raw_dir) if raw_dir else (ROOT / "data" / "images")
        self.transform = transform

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        rec = self.records[idx]
        img_path = self.cache_dir / rec["cache_rel"]
        if not img_path.exists():
            img_path = self.cache_dir / rec["relpath"]
        if not img_path.exists():
            img_path = self.raw_dir / rec["relpath"]

        with Image.open(img_path) as im:
            img = im.convert("RGB")

        if self.transform:
            img = self.transform(img)

        return img, rec["target_label"], rec["relpath"]


def create_dataloaders(task_key, split_df, cache_dir, resolution=320, batch_size=16, num_workers=0):
    """Builds train, validation, and test dataloaders for the specified benchmark task."""
    cfg = TASK_CONFIGS[task_key]
    classes = cfg["classes"]
    cls_to_idx = {c: i for i, c in enumerate(classes)}

    sub_df = split_df[
        (split_df["task"] == cfg["task_name"]) & (split_df["cls"].isin(classes))
    ].copy()
    sub_df = sub_df.sort_values("cache_rel").reset_index(drop=True)
    sub_df["target_label"] = sub_df["cls"].map(cls_to_idx)

    train_tf, eval_tf = get_transforms(resolution)

    train_df = sub_df[sub_df["split"] == "train"].reset_index(drop=True)
    val_df = sub_df[sub_df["split"] == "val"].reset_index(drop=True)
    test_df = sub_df[sub_df["split"] == "test"].reset_index(drop=True)

    # Class-balanced sampling for training split
    class_counts = train_df["target_label"].value_counts().to_dict()
    weights = [1.0 / class_counts[y] for y in train_df["target_label"]]
    sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)

    train_ds = SoybeanDataset(train_df, cache_dir, transform=train_tf)
    val_ds = SoybeanDataset(val_df, cache_dir, transform=eval_tf)
    test_ds = SoybeanDataset(test_df, cache_dir, transform=eval_tf)

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, sampler=sampler, num_workers=num_workers, pin_memory=True
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False, num_workers=num_workers, pin_memory=True
    )
    test_loader = DataLoader(
        test_ds, batch_size=batch_size, shuffle=False, num_workers=num_workers, pin_memory=True
    )

    return train_loader, val_loader, test_loader, classes


def train_model(
    arch,
    task_key,
    cache_dir,
    meta_dir,
    output_dir,
    epochs=15,
    batch_size=16,
    base_lr=3e-3,
    resolution=320,
    seed=42,
    device="cuda",
    tag=None,
):
    """Executes model training, checkpoint saving, and test-set prediction export."""
    set_seed(seed)
    run_tag = tag or task_key
    device = torch.device(device if torch.cuda.is_available() and device == "cuda" else "cpu")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pred_dir = (out_dir / "predictions") if (out_dir / "predictions").exists() else out_dir

    splits_csv = Path(meta_dir) / "splits.csv"
    if not splits_csv.exists():
        raise FileNotFoundError(f"Splits file not found at {splits_csv}")
    splits_df = pd.read_csv(splits_csv)

    train_loader, val_loader, test_loader, classes = create_dataloaders(
        task_key=task_key,
        split_df=splits_df,
        cache_dir=cache_dir,
        resolution=resolution,
        batch_size=batch_size,
    )

    num_classes = len(classes)
    print(f"Task: {task_key} | Architecture: {arch} | Classes ({num_classes}): {classes}")
    print(f"Dataset partition sizes: Train={len(train_loader.dataset)}, Val={len(val_loader.dataset)}, Test={len(test_loader.dataset)}")

    model, head = build_backbone(arch, num_classes=num_classes, pretrained=True)
    model = model.to(device)

    # Two-phase training: 2 frozen head warm-up epochs, then 13 unfrozen epochs
    warmup_epochs = 2
    head_params = list(head.parameters())
    head_ids = {id(p) for p in head_params}
    backbone_params = [p for p in model.parameters() if p.requires_grad and id(p) not in head_ids]

    for p in backbone_params:
        p.requires_grad = False

    optimizer = torch.optim.AdamW(head_params, lr=base_lr, weight_decay=0.05)
    scheduler = None
    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    scaler = GradScaler("cuda" if device.type == "cuda" else "cpu", enabled=(device.type == "cuda"))

    best_val_f1 = -1.0
    best_state = None
    history = []
    start_time = time.time()

    for epoch in range(1, epochs + 1):
        # Unfreeze backbone and initiate Cosine Annealing at epoch 3 (post warmup)
        if epoch == warmup_epochs + 1:
            for p in backbone_params:
                p.requires_grad = True
            param_groups = [
                {"params": head_params, "lr": base_lr},
                {"params": backbone_params, "lr": base_lr * 0.1},
            ]
            optimizer = torch.optim.AdamW(param_groups, weight_decay=0.05)
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
                optimizer, T_max=max(1, epochs - warmup_epochs), eta_min=0.0
            )

        # Training loop
        model.train()
        train_loss = 0.0
        for images, targets, _ in train_loader:
            images = images.to(device, non_blocking=True)
            targets = targets.to(device, non_blocking=True)
            optimizer.zero_grad()

            with autocast(device_type=device.type, enabled=(device.type == "cuda")):
                outputs = model(images)
                loss = criterion(outputs, targets)

            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()

            train_loss += loss.item() * len(targets)

        if scheduler is not None:
            scheduler.step()
        train_loss /= len(train_loader.dataset)

        # Validation loop
        model.eval()
        val_loss = 0.0
        all_preds, all_targets = [], []
        with torch.no_grad():
            for images, targets, _ in val_loader:
                images = images.to(device, non_blocking=True)
                targets = targets.to(device, non_blocking=True)
                with autocast(device_type=device.type, enabled=(device.type == "cuda")):
                    outputs = model(images)
                    loss = criterion(outputs, targets)
                val_loss += loss.item() * len(targets)
                all_preds.append(outputs.argmax(dim=1).cpu().numpy())
                all_targets.append(targets.cpu().numpy())

        val_loss /= len(val_loader.dataset)
        val_preds = np.concatenate(all_preds)
        val_targets = np.concatenate(all_targets)
        val_acc = (val_preds == val_targets).mean()
        val_macro_f1 = f1_score(val_targets, val_preds, average="macro", zero_division=0)

        history.append({
            "epoch": epoch,
            "loss": train_loss,
            "train_loss": train_loss,
            "val_loss": val_loss,
            "val_f1": val_macro_f1,
            "val_macro_f1": val_macro_f1,
            "val_acc": val_acc,
        })

        print(
            f"Epoch {epoch:2d}/{epochs:2d} | "
            f"Train Loss: {train_loss:.4f} | "
            f"Val Loss: {val_loss:.4f} | "
            f"Val Acc: {val_acc*100:.2f}% | "
            f"Val Macro-F1: {val_macro_f1*100:.2f}%"
        )

        if val_macro_f1 > best_val_f1:
            best_val_f1 = val_macro_f1
            best_state = {
                "epoch": epoch,
                "arch": arch,
                "task": task_key,
                "classes": classes,
                "model": model.state_dict(),
                "val_macro_f1": val_macro_f1,
                "val_acc": val_acc,
            }

    train_duration = time.time() - start_time
    print(f"Training completed in {train_duration/60:.2f} minutes. Best Val Macro-F1: {best_val_f1*100:.2f}%")

    # Save best checkpoint
    ckpt_path = out_dir / f"{run_tag}_{arch}_best.pt"
    torch.save(best_state, ckpt_path)
    print(f"Saved checkpoint to {ckpt_path}")

    # Test set evaluation using best weights
    model.load_state_dict(best_state["model"])
    model.eval()

    test_probs, test_targets = [], []
    with torch.no_grad():
        for images, targets, _ in test_loader:
            images = images.to(device, non_blocking=True)
            with autocast(device_type=device.type, enabled=(device.type == "cuda")):
                logits = model(images)
                probs = torch.softmax(logits, dim=1).cpu().numpy()
            test_probs.append(probs)
            test_targets.append(targets.numpy())

    p = np.concatenate(test_probs, axis=0)
    y = np.concatenate(test_targets, axis=0)
    pred_labels = p.argmax(axis=1)
    test_acc = (pred_labels == y).mean()
    test_macro_f1 = f1_score(y, pred_labels, average="macro", zero_division=0)

    print(f"Test Set Evaluation | Accuracy: {test_acc*100:.2f}% | Macro-F1: {test_macro_f1*100:.2f}%")

    # Export predictions NPZ and run JSON
    pred_path = pred_dir / f"preds_{run_tag}_{arch}.npz"
    np.savez_compressed(pred_path, p=p, y=y, classes=np.array(classes))
    print(f"Saved test predictions to {pred_path}")

    run_record = {
        "tag": run_tag,
        "arch": arch,
        "task": task_key,
        "classes": classes,
        "n_test": len(y),
        "accuracy": float(test_acc),
        "macro_f1": float(test_macro_f1),
        "val_macro_f1": float(best_val_f1),
        "train_s": float(train_duration),
        "seed": seed,
    }
    json_path = pred_dir / f"run_{run_tag}_{arch}.json"
    with open(json_path, "w", encoding="utf-8") as fp:
        json.dump(run_record, fp, indent=2)

    # Save history CSV
    pd.DataFrame(history).to_csv(out_dir / f"{run_tag}_{arch}_history.csv", index=False)


def parse_args():
    default_meta = ROOT / "data" / "meta" if (ROOT / "data" / "meta").exists() else ROOT / "metadata"
    default_out = ROOT / "runs" if (ROOT / "runs").exists() else ROOT / "results"
    parser = argparse.ArgumentParser(description="Train deep learning model for soybean disease benchmark.")
    parser.add_argument("--task", default="leaf6", choices=["leaf6", "leaf4", "uav4"], help="Benchmark task.")
    parser.add_argument("--arch", default="convnext_tiny", choices=ARCHS + ["all"], help="Architecture to train.")
    parser.add_argument("--epochs", type=int, default=15, help="Number of training epochs.")
    parser.add_argument("--batch-size", type=int, default=16, help="Mini-batch size.")
    parser.add_argument("--lr", type=float, default=3e-3, help="Base head learning rate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--tag", default=None, help="Optional run tag (defaults to task name).")
    parser.add_argument("--data-dir", default=str(ROOT / "data" / "cache"), help="Preprocessed cache folder.")
    parser.add_argument("--meta-dir", default=str(default_meta), help="Metadata directory.")
    parser.add_argument("--output-dir", default=str(default_out), help="Runs/results output directory.")
    parser.add_argument("--device", default="cuda", help="Execution device (cuda or cpu).")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    arch_list = ARCHS if args.arch == "all" else [args.arch]
    for architecture in arch_list:
        train_model(
            arch=architecture,
            task_key=args.task,
            cache_dir=args.data_dir,
            meta_dir=args.meta_dir,
            output_dir=args.output_dir,
            epochs=args.epochs,
            batch_size=args.batch_size,
            base_lr=args.lr,
            seed=args.seed,
            device=args.device,
            tag=args.tag,
        )
