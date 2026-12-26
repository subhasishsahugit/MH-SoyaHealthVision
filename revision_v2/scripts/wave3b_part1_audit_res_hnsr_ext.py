import os, sys, gc, json, re, hashlib, math, urllib.request
import requests
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image, ExifTags
from sklearn.metrics import accuracy_score, f1_score, recall_score, log_loss
from scipy.stats import t as t_dist

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "revision_v2" / "scripts"))
from wave2_train_lib import (
    DEVICE, get_transforms, build_any_model, eval_logits,
    fit_temperature, ece_15, mcnemar_exact
)

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
EXT_DIR = ROOT / "revision_v2" / "external_data"
RES_HNSR_DIR = ROOT / "revision_v2" / "wave3b_runs" / "res_hnsr"
RES.mkdir(parents=True, exist_ok=True)
EXT_DIR.mkdir(parents=True, exist_ok=True)
RES_HNSR_DIR.mkdir(parents=True, exist_ok=True)

LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
S_CLASSES = ["frog_eye_leaf_spot", "rust", "septoria_brown_spot"]
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}

# ==============================================================================
# 1A: CROSS-CLASS DUPLICATE & NEAR-DUPLICATE LABEL-CONFLICT AUDIT
# ==============================================================================
def compute_dhash64(img_path):
    with Image.open(img_path) as im:
        g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        arr = np.asarray(g, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = diff.ravel()
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return np.uint64(val)

def audit_duplicates_for_task(task_name):
    base = ROOT / "data" / "images" / task_name
    records = []
    for f in sorted(base.rglob("*")):
        if f.is_file() and f.suffix.lower() in IMG_EXTS:
            rel = f.relative_to(base)
            cls_name = rel.parts[0] if len(rel.parts) > 1 else "UNKNOWN"
            sha = hashlib.sha256(f.read_bytes()).hexdigest()
            try:
                dh = compute_dhash64(f)
            except Exception:
                dh = np.uint64(0)
            records.append({"relpath": str(f.relative_to(ROOT / "data" / "images")), "cls": cls_name, "sha256": sha, "dhash": dh})

    # Exact SHA-256
    by_sha = defaultdict(list)
    for r in records:
        by_sha[r["sha256"]].append(r)

    exact_groups = [v for v in by_sha.values() if len(v) > 1]
    exact_pairs_total = sum(len(v) * (len(v) - 1) // 2 for v in exact_groups)
    exact_same_cls_groups = 0
    exact_conflict_groups = []
    for g in exact_groups:
        clss = sorted(set(x["cls"] for x in g))
        if len(clss) == 1:
            exact_same_cls_groups += 1
        else:
            exact_conflict_groups.append({"classes": clss, "files": [f"{x['cls']}:{Path(x['relpath']).name}" for x in g]})

    # Pairwise 64-bit dHash Hamming distances using vectorized uint64 XOR
    n = len(records)
    hashes = np.array([r["dhash"] for r in records], dtype=np.uint64)
    # Precompute 8-bit popcount lookup table
    pop8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)

    def find_clusters(thresh):
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for i in range(n - 1):
            xor = hashes[i] ^ hashes[i + 1:]
            # 8 bytes popcount
            bview = xor.view(np.uint8).reshape(-1, 8)
            dist = pop8[bview].sum(axis=1)
            hits = np.where(dist <= thresh)[0]
            for h in hits:
                union(i, i + 1 + int(h))

        clusters = defaultdict(list)
        for i in range(n):
            clusters[find(i)].append(records[i])
        multi = [v for v in clusters.values() if len(v) > 1]
        same_c = 0
        conf_c = []
        for g in multi:
            clss = sorted(set(x["cls"] for x in g))
            if len(clss) == 1:
                same_c += 1
            else:
                conf_c.append({"classes": clss, "n": len(g), "sample": [f"{x['cls']}:{Path(x['relpath']).name}" for x in g[:4]]})
        return len(multi), same_c, conf_c

    d4_tot, d4_same, d4_conf = find_clusters(4)
    d8_tot, d8_same, d8_conf = find_clusters(8)

    return {
        "task": task_name, "n_images": n,
        "exact_groups": len(exact_groups), "exact_pairs": exact_pairs_total,
        "exact_same_cls_groups": exact_same_cls_groups, "exact_conflict_groups": exact_conflict_groups,
        "dhash4_clusters": d4_tot, "dhash4_same": d4_same, "dhash4_conflicts": d4_conf,
        "dhash8_clusters": d8_tot, "dhash8_same": d8_same, "dhash8_conflicts": d8_conf,
    }

# ==============================================================================
# 1B: 5-FOLD CALIBRATED RESIDUAL-HNSR FUSION (ZERO RETRAINING)
# ==============================================================================
class RawAllDS448(Dataset):
    def __init__(self, df, tf):
        self.paths = [ROOT / "data" / "images" / str(r["relpath"]) for _, r in df.iterrows()]
        self.tf = tf
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            return self.tf(im.convert("RGB")), 0

def run_residual_hnsr():
    splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
    leaf_df = splits_df[(splits_df["task"] == "leaf") & (splits_df["cls"].isin(LEAF6_CLASSES))].copy()
    _, eval_tf_448 = get_transforms(448)

    cv_dir = ROOT / "revision_v2" / "wave3a_runs" / "cv_core"
    hnsr_dir = ROOT / "revision_v2" / "wave3a_runs" / "hnsr_5fold"
    partc_dir = ROOT / "revision_v2" / "wave2_runs" / "partC"

    s_idx = [LEAF6_CLASSES.index(c) for c in S_CLASSES]
    T_GRID = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    A_GRID = [round(0.1 * i, 1) for i in range(11)]

    all_rows = []
    stats = {}

    for arch in ["convnext_tiny", "mobilevitv2_100"]:
        ys_oof, yb_oof, ynll_oof, yf1_oof = [], [], [], []
        arch_rows = []

        for fold in range(5):
            lb_cache = RES_HNSR_DIR / f"logits_b_f{fold}_{arch}.npz"
            if lb_cache.exists():
                d_b = np.load(lb_cache)
                lb_val, lb_test = d_b["lb_val"], d_b["lb_test"]
            else:
                val_fold = (fold + 1) % 5
                va6_df = leaf_df[leaf_df["fold_group"] == val_fold].reset_index(drop=True)
                te6_df = leaf_df[leaf_df["fold_group"] == fold].reset_index(drop=True)
                va_ld = DataLoader(RawAllDS448(va6_df, eval_tf_448), batch_size=16, shuffle=False, num_workers=0)
                te_ld = DataLoader(RawAllDS448(te6_df, eval_tf_448), batch_size=16, shuffle=False, num_workers=0)
                ckpt_p = (partc_dir / f"hnsr_spec448_{arch}_best.pt") if fold == 0 else (hnsr_dir / f"hnsr_f{fold}_{arch}_best.pt")
                sd_b = torch.load(ckpt_p, map_location="cpu", weights_only=False)["model"]
                m_b, _ = build_any_model(arch, 3, pretrained=False)
                m_b.load_state_dict(sd_b, strict=True)
                m_b = m_b.to(DEVICE).eval()
                lb_val, _ = eval_logits(m_b, va_ld)
                lb_test, _ = eval_logits(m_b, te_ld)
                del m_b; gc.collect(); torch.cuda.empty_cache()
                np.savez(lb_cache, lb_val=lb_val, lb_test=lb_test)

            da = np.load(cv_dir / f"preds_f{fold}_s42_{arch}.npz", allow_pickle=True)
            la_val, yv = da["logits_val"], da["y_val"]
            la_test, yt = da["logits_test"], da["y"]
            T_A = fit_temperature(la_val, yv)
            pa_val = torch.softmax(torch.tensor(la_val / T_A), dim=1).numpy()
            pa_test = torch.softmax(torch.tensor(la_test / T_A), dim=1).numpy()

            def compose_res(pa, lb, alpha, T_B):
                pa_s = pa[:, s_idx]
                s_mass = np.sum(pa_s, axis=1, keepdims=True)
                pa_norm_s = pa_s / np.clip(s_mass, 1e-12, None)
                log_a = np.log(np.clip(pa_norm_s, 1e-12, 1.0))
                log_b = F.log_softmax(torch.tensor(lb / T_B, dtype=torch.float32), dim=1).numpy()
                fused_s = F.softmax(torch.tensor(alpha * log_a + (1.0 - alpha) * log_b), dim=1).numpy()
                pc = pa.copy()
                for j, ai in enumerate(s_idx):
                    pc[:, ai] = s_mass[:, 0] * fused_s[:, j]
                return pc

            # Grid search on VALIDATION set ONLY
            best_nll_val, best_nll_cfg = 1e9, (0.5, 1.0)
            best_f1_val, best_f1_nll, best_f1_cfg = -1.0, 1e9, (0.5, 1.0)
            for T_B in T_GRID:
                for alpha in A_GRID:
                    pv = compose_res(pa_val, lb_val, alpha, T_B)
                    nll_v = log_loss(yv, pv)
                    f1_v = f1_score(yv, np.argmax(pv, axis=1), average="macro") * 100.0
                    if nll_v < best_nll_val:
                        best_nll_val = nll_v; best_nll_cfg = (alpha, T_B)
                    if (f1_v > best_f1_val + 1e-9) or (abs(f1_v - best_f1_val) <= 1e-9 and nll_v < best_f1_nll):
                        best_f1_val = f1_v; best_f1_nll = nll_v; best_f1_cfg = (alpha, T_B)

            pt_nll = compose_res(pa_test, lb_test, *best_nll_cfg)
            pt_f1 = compose_res(pa_test, lb_test, *best_f1_cfg)

            yp_base = np.argmax(pa_test, axis=1)
            yp_nll = np.argmax(pt_nll, axis=1)
            yp_f1 = np.argmax(pt_f1, axis=1)

            f1s_b = f1_score(yt, yp_base, average=None, zero_division=0) * 100.0
            f1s_n = f1_score(yt, yp_nll, average=None, zero_division=0) * 100.0
            f1s_f = f1_score(yt, yp_f1, average=None, zero_division=0) * 100.0

            row = {
                "Fold": fold, "Arch": arch, "T_A": float(T_A),
                "NLL_Opt_alpha": best_nll_cfg[0], "NLL_Opt_TB": best_nll_cfg[1],
                "F1_Opt_alpha": best_f1_cfg[0], "F1_Opt_TB": best_f1_cfg[1],
                "Base_Acc": accuracy_score(yt, yp_base) * 100.0,
                "Base_F1": f1_score(yt, yp_base, average="macro") * 100.0,
                "Base_Rust": f1s_b[LEAF6_CLASSES.index("rust")],
                "Base_Sept": f1s_b[LEAF6_CLASSES.index("septoria_brown_spot")],
                "Base_Frog": f1s_b[LEAF6_CLASSES.index("frog_eye_leaf_spot")],
                "Base_ECE": ece_15(pa_test, yt),
                "ResNLL_Acc": accuracy_score(yt, yp_nll) * 100.0,
                "ResNLL_F1": f1_score(yt, yp_nll, average="macro") * 100.0,
                "ResNLL_Rust": f1s_n[LEAF6_CLASSES.index("rust")],
                "ResNLL_Sept": f1s_n[LEAF6_CLASSES.index("septoria_brown_spot")],
                "ResNLL_Frog": f1s_n[LEAF6_CLASSES.index("frog_eye_leaf_spot")],
                "ResNLL_ECE": ece_15(pt_nll, yt),
                "ResF1_Acc": accuracy_score(yt, yp_f1) * 100.0,
                "ResF1_F1": f1_score(yt, yp_f1, average="macro") * 100.0,
                "ResF1_Rust": f1s_f[LEAF6_CLASSES.index("rust")],
                "ResF1_Sept": f1s_f[LEAF6_CLASSES.index("septoria_brown_spot")],
                "ResF1_Frog": f1s_f[LEAF6_CLASSES.index("frog_eye_leaf_spot")],
                "ResF1_ECE": ece_15(pt_f1, yt),
            }
            all_rows.append(row); arch_rows.append(row)
            ys_oof.append(yt); yb_oof.append(yp_base); ynll_oof.append(yp_nll); yf1_oof.append(yp_f1)

        y_all = np.concatenate(ys_oof)
        yb_all = np.concatenate(yb_oof)
        yn_all = np.concatenate(ynll_oof)
        yf_all = np.concatenate(yf1_oof)
        df_a = pd.DataFrame(arch_rows)

        def nb_test(col_r, col_b):
            diff = df_a[col_r].values - df_a[col_b].values
            se = math.sqrt((1.0 / 5.0 + 1.0 / 3.0) * np.var(diff, ddof=1))
            t_st = float(np.mean(diff) / max(1e-12, se))
            p_v = float(2.0 * t_dist.sf(abs(t_st), df=4))
            return {"diff": float(np.mean(diff)), "t": t_st, "p": p_v}

        p_mn_nll, n01_n, n10_n = mcnemar_exact(y_all, yb_all, yn_all)
        p_mn_f1, n01_f, n10_f = mcnemar_exact(y_all, yb_all, yf_all)

        stats[arch] = {
            "5fold_base": {"acc": float(df_a["Base_Acc"].mean()), "acc_sd": float(df_a["Base_Acc"].std(ddof=1)), "f1": float(df_a["Base_F1"].mean()), "f1_sd": float(df_a["Base_F1"].std(ddof=1)), "ece": float(df_a["Base_ECE"].mean())},
            "5fold_res_nll": {"acc": float(df_a["ResNLL_Acc"].mean()), "acc_sd": float(df_a["ResNLL_Acc"].std(ddof=1)), "f1": float(df_a["ResNLL_F1"].mean()), "f1_sd": float(df_a["ResNLL_F1"].std(ddof=1)), "rust": float(df_a["ResNLL_Rust"].mean()), "sept": float(df_a["ResNLL_Sept"].mean()), "frog": float(df_a["ResNLL_Frog"].mean()), "ece": float(df_a["ResNLL_ECE"].mean())},
            "5fold_res_f1": {"acc": float(df_a["ResF1_Acc"].mean()), "acc_sd": float(df_a["ResF1_Acc"].std(ddof=1)), "f1": float(df_a["ResF1_F1"].mean()), "f1_sd": float(df_a["ResF1_F1"].std(ddof=1)), "rust": float(df_a["ResF1_Rust"].mean()), "sept": float(df_a["ResF1_Sept"].mean()), "frog": float(df_a["ResF1_Frog"].mean()), "ece": float(df_a["ResF1_ECE"].mean())},
            "oof_n": int(len(y_all)),
            "oof_base": {"acc": float(accuracy_score(y_all, yb_all)*100), "f1": float(f1_score(y_all, yb_all, average="macro")*100)},
            "oof_res_nll": {"acc": float(accuracy_score(y_all, yn_all)*100), "f1": float(f1_score(y_all, yn_all, average="macro")*100), "mcnemar_p": p_mn_nll, "n01": n01_n, "n10": n10_n},
            "oof_res_f1": {"acc": float(accuracy_score(y_all, yf_all)*100), "f1": float(f1_score(y_all, yf_all, average="macro")*100), "mcnemar_p": p_mn_f1, "n01": n01_f, "n10": n10_f},
            "nb_nll_opt": {"f1": nb_test("ResNLL_F1", "Base_F1"), "sept": nb_test("ResNLL_Sept", "Base_Sept"), "frog": nb_test("ResNLL_Frog", "Base_Frog")},
            "nb_f1_opt": {"f1": nb_test("ResF1_F1", "Base_F1"), "sept": nb_test("ResF1_Sept", "Base_Sept"), "frog": nb_test("ResF1_Frog", "Base_Frog")},
        }

    pd.DataFrame(all_rows).to_csv(RES / "cv_residual_hnsr_5fold.csv", index=False)
    (RES / "cv_residual_hnsr_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats

# ==============================================================================
# 1C: ZERO-SHOT EXTERNAL VALIDATION
# ==============================================================================
def download_file(url, dest_path):
    if dest_path.exists() and dest_path.stat().st_size > 0:
        return True
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for _ in range(3):
        try:
            r = requests.get(url, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 0:
                dest_path.write_bytes(r.content)
                return True
        except Exception:
            pass
    return False

def prepare_external_datasets():
    meta = {}
    # 1. PlantDoc Soyabean leaf (train + test -> healthy)
    pd_dir = EXT_DIR / "plantdoc_soybean"
    pd_dir.mkdir(parents=True, exist_ok=True)
    tasks = []
    for split in ["train", "test"]:
        url = f"https://api.github.com/repos/pratikkayal/PlantDoc-Dataset/contents/{split}/Soyabean%20leaf"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            items = json.loads(r.read().decode())
        for it in items:
            if it.get("type") == "file" and it.get("download_url"):
                tasks.append((it["download_url"], pd_dir / f"{split}_{it['name']}"))

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(download_file, u, p) for u, p in tasks]
        for f in as_completed(futs): f.result()

    # Verify readability + SHA-256 dedup
    seen_sha = set()
    pd_valid = []
    for p in sorted(pd_dir.glob("*")):
        if p.is_file():
            try:
                sha = hashlib.sha256(p.read_bytes()).hexdigest()
                if sha in seen_sha:
                    continue
                with Image.open(p) as im:
                    im.verify()
                seen_sha.add(sha)
                pd_valid.append((p, "healthy"))
            except Exception:
                pass
    meta["plantdoc"] = {"doi_or_url": "https://github.com/pratikkayal/PlantDoc-Dataset", "license": "CC BY 4.0", "n_raw": len(tasks), "n_dedup_valid": len(pd_valid)}

    # 2. Mendeley 6fhphxg297 (HEALTHY + RUST only)
    m1_dir = EXT_DIR / "mendeley_6fhphxg297"
    m1_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request("https://data.mendeley.com/public-api/datasets/6fhphxg297", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d1 = json.loads(r.read().decode())
    m1_tasks = []
    for f in d1.get("files", []):
        fn = f.get("filename", "")
        dl = f.get("content_details", {}).get("download_url")
        up = fn.upper()
        if dl and (up.startswith("HEALTHY") or up.startswith("RUST")):
            cls_lbl = "healthy" if up.startswith("HEALTHY") else "rust"
            m1_tasks.append((dl, m1_dir / cls_lbl / fn, cls_lbl))

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(download_file, u, p) for u, p, _ in m1_tasks]
        for f in as_completed(futs): f.result()

    m1_valid = []
    seen1 = set()
    for _, p, lbl in sorted(m1_tasks, key=lambda x: str(x[1])):
        if p.exists():
            try:
                sha = hashlib.sha256(p.read_bytes()).hexdigest()
                if sha in seen1: continue
                with Image.open(p) as im: im.verify()
                seen1.add(sha)
                m1_valid.append((p, lbl))
            except Exception:
                pass
    meta["mendeley_6fhphxg297"] = {
        "doi": d1.get("doi", {}).get("id", "10.17632/6fhphxg297.2"),
        "license": str(d1.get("data_licence", {})),
        "mapped_counts": dict(Counter(l for _, l in m1_valid)),
        "excluded_classes": "BB (Bacterial Blight), CLB (Cercospora Leaf Blight), SDS (Sudden Death Syndrome)",
        "n_valid": len(m1_valid)
    }

    # 3. Mendeley bycbh73438 (healthy + caterpillar/diabroticaspeciosa -> pest_attack, deterministic 400+200+200=800 subset)
    m2_dir = EXT_DIR / "mendeley_bycbh73438"
    m2_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request("https://data.mendeley.com/public-api/datasets/bycbh73438", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d2 = json.loads(r.read().decode())
    m2_buckets = {"healthy": [], "cat": [], "dia": []}
    for f in sorted(d2.get("files", []), key=lambda x: x.get("filename", "")):
        fn = f.get("filename", "")
        dl = f.get("content_details", {}).get("download_url")
        low = fn.lower()
        if dl:
            if low.startswith("healthy"):
                m2_buckets["healthy"].append((dl, m2_dir / "healthy" / fn, "healthy"))
            elif low.startswith("caterpillar"):
                m2_buckets["cat"].append((dl, m2_dir / "pest_attack" / fn, "pest_attack"))
            elif low.startswith("diabroticaspeciosa"):
                m2_buckets["dia"].append((dl, m2_dir / "pest_attack" / fn, "pest_attack"))
    m2_tasks = m2_buckets["healthy"][:400] + m2_buckets["cat"][:200] + m2_buckets["dia"][:200]

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(download_file, u, p) for u, p, _ in m2_tasks]
        for f in as_completed(futs): f.result()

    m2_valid = []
    seen2 = set()
    for _, p, lbl in sorted(m2_tasks, key=lambda x: str(x[1])):
        if p.exists():
            try:
                sha = hashlib.sha256(p.read_bytes()).hexdigest()
                if sha in seen2: continue
                with Image.open(p) as im: im.verify()
                seen2.add(sha)
                m2_valid.append((p, lbl))
            except Exception:
                pass
    meta["mendeley_bycbh73438"] = {
        "doi": d2.get("doi", {}).get("id", "10.17632/bycbh73438.1"),
        "license": str(d2.get("data_licence", {})),
        "mapped_counts": dict(Counter(l for _, l in m2_valid)),
        "n_valid": len(m2_valid)
    }

    return meta, pd_valid, m1_valid, m2_valid

class ExtDS(Dataset):
    def __init__(self, items, tf):
        self.items = items
        self.tf = tf
    def __len__(self): return len(self.items)
    def __getitem__(self, idx):
        p, lbl = self.items[idx]
        with Image.open(p) as im:
            return self.tf(im.convert("RGB")), LEAF6_CLASSES.index(lbl)

def check_ext_exif(items, max_n=200):
    makes, models = Counter(), Counter()
    for p, _ in items[:max_n]:
        try:
            with Image.open(p) as im:
                ex = im.getexif()
                if ex:
                    makes[str(ex.get(271, "None")).strip()] += 1
                    models[str(ex.get(272, "None")).strip()] += 1
                else:
                    models["No_EXIF"] += 1
        except Exception:
            pass
    return {"makes": dict(makes.most_common(5)), "models": dict(models.most_common(5))}

def eval_external(meta, pd_items, m1_items, m2_items):
    _, eval_tf = get_transforms(320)
    # Load Fold-0 Seed-42 checkpoints + temperatures from Wave 1
    model_specs = [
        ("convnext_tiny", RUNS / "leaf6_convnext_tiny_best.pt", RES / "logits_cal_leaf6_convnext_tiny.npz"),
        ("swin_t", RUNS / "leaf6_swin_t_best.pt", RES / "logits_cal_leaf6_swin_t.npz"),
        ("mobilevitv2_100", RUNS / "leaf6_mobilevitv2_100_best.pt", RES / "logits_cal_leaf6_mobilevitv2_100.npz"),
        ("convnext_tiny_acqinv", ROOT / "revision_v2" / "wave2_runs" / "partC" / "leaf6_acqinv_convnext_tiny_best.pt", ROOT / "revision_v2" / "wave2_runs" / "partC" / "preds_leaf6_acqinv_convnext_tiny.npz"),
    ]

    ext_datasets = {
        "PlantDoc_Soyabean": pd_items,
        "Mendeley_6fhphxg297_HR": m1_items,
        "Mendeley_bycbh73438_HP": m2_items,
    }
    exif_summary = {k: check_ext_exif(v) for k, v in ext_datasets.items()}

    # Pre-load models & temps
    loaded = {}
    for name, ck_p, npz_p in model_specs:
        base_arch = "convnext_tiny" if "convnext" in name else name
        sd = torch.load(ck_p, map_location="cpu", weights_only=False)["model"]
        m, _ = build_any_model(base_arch, 6, pretrained=False)
        m.load_state_dict(sd, strict=True)
        m = m.to(DEVICE).eval()
        dn = np.load(npz_p, allow_pickle=True)
        T = float(dn["T"]) if "T" in dn else 1.0
        loaded[name] = (m, T)

    out_eval = {}
    for ds_name, items in ext_datasets.items():
        if len(items) == 0:
            out_eval[ds_name] = {"error": "0 valid images"}
            continue
        ld = DataLoader(ExtDS(items, eval_tf), batch_size=32, shuffle=False, num_workers=0)
        present_cls = sorted(set(l for _, l in items))
        present_idx = [LEAF6_CLASSES.index(c) for c in present_cls]

        ds_res = {}
        ens_cal_probs = []
        yt_ref = None
        for mname, (m, T) in loaded.items():
            lt, yt = eval_logits(m, ld)
            yt_ref = yt
            pr_raw = torch.softmax(torch.tensor(lt), dim=1).numpy()
            pr_cal = torch.softmax(torch.tensor(lt / T), dim=1).numpy()
            if mname in ("convnext_tiny", "swin_t", "mobilevitv2_100"):
                ens_cal_probs.append(pr_cal)

            ds_res[mname] = score_ext_predictions(pr_raw, pr_cal, yt, present_idx, present_cls)

        ens_pr = np.mean(ens_cal_probs, axis=0)
        ds_res["3model_cal_ensemble"] = score_ext_predictions(ens_pr, ens_pr, yt_ref, present_idx, present_cls)
        out_eval[ds_name] = ds_res

    for m, _ in loaded.values():
        del m
    gc.collect(); torch.cuda.empty_cache()
    return {"meta": meta, "exif": exif_summary, "eval": out_eval}

def score_ext_predictions(pr_raw, pr_cal, yt, present_idx, present_cls):
    yp_uncon = np.argmax(pr_raw, axis=1)
    h_idx = LEAF6_CLASSES.index("healthy")
    uncon_acc = float(accuracy_score(yt, yp_uncon) * 100.0)
    h_mask = (yt == h_idx)
    ext_h_rec = float(np.mean(yp_uncon[h_mask] == h_idx) * 100.0) if np.any(h_mask) else None
    h_pred_breakdown = dict(Counter(LEAF6_CLASSES[p] for p in yp_uncon[h_mask])) if np.any(h_mask) else {}

    # Mapped / restricted over present_idx
    pr_map_raw = pr_raw[:, present_idx]
    pr_map_raw = pr_map_raw / np.clip(pr_map_raw.sum(axis=1, keepdims=True), 1e-12, None)
    pr_map_cal = pr_cal[:, present_idx]
    pr_map_cal = pr_map_cal / np.clip(pr_map_cal.sum(axis=1, keepdims=True), 1e-12, None)

    remap_y = np.array([present_idx.index(int(y)) for y in yt])
    yp_map = np.argmax(pr_map_raw, axis=1)
    map_acc = float(accuracy_score(remap_y, yp_map) * 100.0)
    map_f1 = float(f1_score(remap_y, yp_map, average="macro", zero_division=0) * 100.0)
    per_rec = {present_cls[i]: float(recall_score(remap_y == i, yp_map == i, zero_division=0) * 100.0) for i in range(len(present_cls))}
    ece_r = ece_15(pr_map_raw, remap_y) if len(present_cls) > 1 else float(np.mean(np.abs((yp_map == remap_y) - np.max(pr_map_raw, axis=1))))
    ece_c = ece_15(pr_map_cal, remap_y) if len(present_cls) > 1 else float(np.mean(np.abs((yp_map == remap_y) - np.max(pr_map_cal, axis=1))))
    nll_c = float(log_loss(remap_y, pr_map_cal, labels=list(range(len(present_cls))))) if len(present_cls) > 1 else float(-np.mean(np.log(np.clip(pr_cal[:, h_idx], 1e-12, 1.0))))

    return {
        "n": int(len(yt)),
        "unconstrained_acc": uncon_acc,
        "ext_healthy_recall": ext_h_rec,
        "healthy_pred_breakdown": h_pred_breakdown,
        "mapped_acc": map_acc, "mapped_macro_f1": map_f1,
        "mapped_per_class_recall": per_rec,
        "mapped_ece_raw": float(ece_r), "mapped_ece_cal": float(ece_c), "mapped_nll_cal": nll_c,
    }

def main():
    assets = Path(r"C:\Users\NITRO\MHsoy2_assets")
    assets_list = sorted([str(p.relative_to(assets)) for p in assets.rglob("*") if p.is_file()]) if assets.exists() else []

    print("[1A] Running duplicate & label-conflict audit...")
    dup_leaf = audit_duplicates_for_task("leaf")
    dup_uav = audit_duplicates_for_task("uav")

    print("[1B] Running 5-fold calibrated Residual-HNSR fusion...")
    res_hnsr_stats = run_residual_hnsr()

    print("[1C] Preparing and evaluating zero-shot external datasets...")
    meta, pd_items, m1_items, m2_items = prepare_external_datasets()
    ext_res = eval_external(meta, pd_items, m1_items, m2_items)

    out = {
        "mhsoy2_assets_count": len(assets_list),
        "mhsoy2_assets_sample": assets_list[:15],
        "dup_leaf": dup_leaf,
        "dup_uav": dup_uav,
        "res_hnsr": res_hnsr_stats,
        "external": ext_res,
    }
    (RES / "wave3b_part1_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("WAVE 3B PART 1 COMPLETE")

if __name__ == "__main__":
    main()
