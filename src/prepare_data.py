"""Data preparation, image verification, deduplication, and split generation."""

import argparse
import hashlib
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def file_sha256(path, chunk_size=1 << 20):
    """Calculates SHA-256 hash of a file."""
    hasher = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def compute_dhash(path, size=8):
    """Computes a 64-bit difference hash (dHash) for an image."""
    with Image.open(path) as im:
        grayscale = im.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
        arr = np.asarray(grayscale, dtype=np.int16)
        return int.from_bytes(np.packbits((arr[:, 1:] > arr[:, :-1]).ravel()).tobytes(), "big")


def popcount(arr):
    """Computes bitwise population count (Hamming weight)."""
    if hasattr(np, "bitwise_count"):
        return np.bitwise_count(arr).astype(np.int32)
    return np.frompyfunc(lambda v: int(v).bit_count(), 1, 1)(arr).astype(np.int32)


class DisjointSetUnion:
    """Disjoint Set Union (DSU) with path compression."""

    def __init__(self, size):
        self.parent = list(range(size))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a != root_b:
            self.parent[root_b] = root_a


def run_pipeline(data_dir, cache_dir, meta_dir, seed=42, short_edge=352, quality=92):
    """Executes ingestion audit, deduplication, group partitioning, and cache generation."""
    data_dir = Path(data_dir)
    cache_dir = Path(cache_dir)
    meta_dir = Path(meta_dir)
    meta_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    if not data_dir.exists():
        print(f"Data directory not found at {data_dir}. Skipping ingestion.")
        return

    # Step 1: Scan and verify images
    print(f"Scanning images under: {data_dir}")
    all_img_paths = [p for p in sorted(data_dir.rglob("*")) if p.suffix.lower() in IMG_EXT and p.is_file()]
    print(f"Found {len(all_img_paths)} total image files.")

    records = []
    for i, p in enumerate(all_img_paths, start=1):
        rel = p.relative_to(data_dir).as_posix()
        parts = rel.split("/")
        task = parts[0] if len(parts) > 1 else "unknown"
        cls = parts[1] if len(parts) > 2 else (parts[0] if len(parts) == 2 else "unknown")
        rec = {
            "relpath": rel,
            "task": task,
            "cls": cls,
            "bytes": p.stat().st_size,
            "w": 0,
            "h": 0,
            "ok": False,
            "err": "",
        }
        try:
            with Image.open(p) as im:
                rec["w"], rec["h"] = im.size
                im.verify()
            rec["ok"] = True
        except Exception as exc:
            rec["err"] = type(exc).__name__
        records.append(rec)
        if i % 1000 == 0:
            print(f"Verified {i}/{len(all_img_paths)} images...")

    aud_df = pd.DataFrame(records)
    aud_df["cache_rel"] = [Path(r).with_suffix(".jpg").as_posix() for r in aud_df["relpath"]]
    aud_df.to_csv(meta_dir / "audit.csv", index=False)
    print(f"Saved audit status to {meta_dir / 'audit.csv'}")

    valid_df = aud_df[aud_df["ok"]].reset_index(drop=True).copy()
    print(f"Valid images: {len(valid_df)}/{len(aud_df)}")

    # Step 2: Exact SHA-256 deduplication
    print("Computing SHA-256 hashes for exact duplicate detection...")
    valid_df["sha"] = [file_sha256(data_dir / r) for r in valid_df["relpath"]]
    exact_dups = int(valid_df.duplicated("sha", keep="first").sum())
    valid_df = valid_df[~valid_df.duplicated("sha", keep="first")].reset_index(drop=True)
    print(f"Purged {exact_dups} exact byte-level duplicates. Remaining: {len(valid_df)}")

    # Step 3: Perceptual near-duplicate clustering via 64-bit dHash
    print("Computing 64-bit dHash signatures for near-duplicate clustering...")
    hash_vals = []
    keep_indices = []
    for i, r in enumerate(valid_df["relpath"]):
        try:
            h = compute_dhash(data_dir / r)
            hash_vals.append(h)
            keep_indices.append(i)
        except Exception as exc:
            print(f"Warning: dHash computation failed for {r}: {exc}")

    if len(keep_indices) != len(valid_df):
        valid_df = valid_df.iloc[keep_indices].reset_index(drop=True)
    valid_df["hash"] = hash_vals

    dsu = DisjointSetUnion(len(valid_df))
    hashes = valid_df["hash"].to_numpy(dtype=np.uint64)
    near_threshold = 4

    for task_name in valid_df["task"].unique():
        idx = np.flatnonzero(valid_df["task"].to_numpy() == task_name)
        sub_hashes = hashes[idx]
        for s in range(0, len(idx), 512):
            dists = popcount(np.bitwise_xor(sub_hashes[s : s + 512, None], sub_hashes[None, :]))
            ii, jj = np.nonzero(dists <= near_threshold)
            for a, b in zip(idx[s + ii], idx[jj]):
                if a < b:
                    dsu.union(int(a), int(b))

    valid_df["group"] = [dsu.find(i) for i in range(len(valid_df))]
    clusters = valid_df.groupby("group").size()
    print(f"Near-duplicate clusters (>1 image): {(clusters > 1).sum()}")

    # Step 4: Stratified group-aware 5-fold split
    print("Generating stratified group-aware 5-fold partitions...")
    valid_df["fold"] = -1
    for task_name, group_df in valid_df.groupby("task"):
        k = max(2, min(5, int(group_df["cls"].value_counts().min())))
        sub = group_df.reset_index()
        sgkf = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed)
        for fold_idx, (_, val_idx) in enumerate(sgkf.split(sub, sub["cls"], groups=sub["group"])):
            valid_df.loc[sub.loc[val_idx, "index"], "fold"] = fold_idx

    assert valid_df["fold"].ge(0).all(), "Unassigned partition fold detected"
    assert valid_df.groupby("group")["fold"].nunique().max() == 1, "Near-duplicate cluster straddles fold boundary"

    test_fold = 0
    val_fold = 1
    valid_df["split"] = np.where(
        valid_df["fold"] == test_fold,
        "test",
        np.where(valid_df["fold"] == val_fold, "val", "train"),
    )

    splits_out = meta_dir / "splits.csv"
    valid_df[["relpath", "cache_rel", "task", "cls", "group", "fold", "split"]].to_csv(splits_out, index=False)
    print(f"Saved split metadata to {splits_out}")
    print(valid_df.groupby(["task", "split"]).size().unstack(fill_value=0))

    # Step 5: High-throughput resize cache builder
    print(f"Building {short_edge}px resize cache in {cache_dir}...")
    todo = [
        (data_dir / r.relpath, cache_dir / r.cache_rel)
        for r in valid_df.itertuples()
        if not (cache_dir / r.cache_rel).exists() or (cache_dir / r.cache_rel).stat().st_size == 0
    ]
    print(f"Cache entries to generate: {len(todo)}")

    for i, (src, dst) in enumerate(todo, start=1):
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(src) as im:
                im.draft("RGB", (short_edge * 2, short_edge * 2))
                im = im.convert("RGB")
                w, h = im.size
                scale = short_edge / min(w, h)
                if scale < 1.0:
                    im = im.resize(
                        (max(1, round(w * scale)), max(1, round(h * scale))),
                        Image.Resampling.LANCZOS,
                    )
                im.save(dst, "JPEG", quality=quality, optimize=True)
        except Exception as exc:
            print(f"Failed to generate cache for {src}: {exc}")
        if i % 1000 == 0:
            print(f"Processed {i}/{len(todo)} cache images...")

    print("Data preparation complete.")


def parse_args():
    default_meta = ROOT / "data" / "meta" if (ROOT / "data" / "meta").exists() else ROOT / "metadata"
    parser = argparse.ArgumentParser(description="Prepare dataset, audit integrity, and build splits.")
    parser.add_argument("--data-dir", default=str(ROOT / "data" / "images"), help="Path to input raw image root.")
    parser.add_argument("--cache-dir", default=str(ROOT / "data" / "cache"), help="Path to preprocessed resize cache.")
    parser.add_argument("--meta-dir", default=str(default_meta), help="Path to save metadata CSV files.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for group splitting.")
    parser.add_argument("--img-short", type=int, default=352, help="Short-edge resize dimension.")
    parser.add_argument("--quality", type=int, default=92, help="JPEG compression quality.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(
        data_dir=args.data_dir,
        cache_dir=args.cache_dir,
        meta_dir=args.meta_dir,
        seed=args.seed,
        short_edge=args.img_short,
        quality=args.quality,
    )
