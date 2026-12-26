import json, gc
from pathlib import Path
from io import BytesIO
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image, ImageFilter
from sklearn.metrics import accuracy_score, f1_score, matthews_corrcoef, recall_score, precision_score

from wave2_train_lib import (
    ROOT, DEVICE, run_training_job, build_any_model, get_transforms,
    SoyDS, eval_logits, ece_15, mcnemar_exact
)

RES = ROOT / "revision_v2" / "results"
OUT_DIR = ROOT / "revision_v2" / "wave2_runs" / "partC"

splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
S_CLASSES = ["frog_eye_leaf_spot", "rust", "septoria_brown_spot"]

# C1: Train 3-class 448x448 specialists
hnsr_summary = []
te6_df = leaf_df[leaf_df["fold_group"] == 0].reset_index(drop=True)
_, eval_tf_448 = get_transforms(448)

class RawTestDS448(Dataset):
    def __init__(self, df, tf):
        self.paths = [ROOT / "data" / "images" / str(r["relpath"]) for _, r in df.iterrows()]
        self.tf = tf
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            return self.tf(im.convert("RGB")), 0

te6_loader_448 = DataLoader(RawTestDS448(te6_df, eval_tf_448), batch_size=16, shuffle=False, num_workers=0)

for arch in ["convnext_tiny", "mobilevitv2_100"]:
    spec_res = run_training_job(
        run_name=f"hnsr_spec448_{arch}", arch=arch, df_task=leaf_df, classes=S_CLASSES,
        fold_col="fold_group", out_dir=OUT_DIR, resolution=448, batch_size=8, grad_accum=2,
        epochs=15, use_cb_focal=True, use_raw_only=True, seed=42, reuse=True
    )
    # Load Model B and evaluate on all 554 Fold-0 images
    ckpt_b = torch.load(OUT_DIR / f"hnsr_spec448_{arch}_best.pt", map_location="cpu", weights_only=False)["model"]
    m_b, _ = build_any_model(arch, len(S_CLASSES), pretrained=False)
    m_b.load_state_dict(ckpt_b, strict=True)
    m_b = m_b.to(DEVICE).eval()
    lb_all, _ = eval_logits(m_b, te6_loader_448)
    pb_all = torch.softmax(torch.tensor(lb_all), dim=1).numpy()
    del m_b; gc.collect(); torch.cuda.empty_cache()

    # Load Model A (Wave 1 saved logits/probs)
    da = np.load(RES / f"logits_cal_leaf6_{arch}.npz", allow_pickle=True)
    yt = da["y_true"]
    cls_a = list(da["classes"])
    s_idx_a = [cls_a.index(c) for c in S_CLASSES]

    for mode_name, pa in [("uncal", da["probs_raw"]), ("cal", da["probs_cal"])]:
        p_comp = pa.copy()
        s_mass = np.sum(pa[:, s_idx_a], axis=1, keepdims=True)
        for j, ai in enumerate(s_idx_a):
            p_comp[:, ai] = s_mass[:, 0] * pb_all[:, j]
        yp_a = np.argmax(pa, axis=1)
        yp_c = np.argmax(p_comp, axis=1)
        f1s = f1_score(yt, yp_c, average=None, zero_division=0) * 100.0
        p_mcn, n01, n10 = mcnemar_exact(yt, yp_a, yp_c)
        hnsr_summary.append({
            "arch": arch, "model_a_mode": mode_name,
            "spec_3cls_acc": spec_res["test_acc"], "spec_3cls_f1": spec_res["test_f1"],
            "base_acc": accuracy_score(yt, yp_a) * 100.0, "base_f1": f1_score(yt, yp_a, average="macro") * 100.0,
            "hnsr_acc": accuracy_score(yt, yp_c) * 100.0, "hnsr_f1": f1_score(yt, yp_c, average="macro") * 100.0,
            "rust_f1": f1s[cls_a.index("rust")], "septoria_f1": f1s[cls_a.index("septoria_brown_spot")],
            "frogeye_f1": f1s[cls_a.index("frog_eye_leaf_spot")],
            "mcc": matthews_corrcoef(yt, yp_c), "ece": ece_15(p_comp, yt),
            "mcnemar_p": p_mcn, "n01_improved": n01, "n10_regressed": n10
        })

# C2: Ablation 1 - Generalist with CB-Focal Loss
res_cbf = run_training_job(
    run_name="leaf6_cbfocal_convnext_tiny", arch="convnext_tiny", df_task=leaf_df, classes=LEAF6_CLASSES,
    fold_col="fold_group", out_dir=OUT_DIR, resolution=320, batch_size=16, epochs=15,
    use_cb_focal=True, acq_inv=False, seed=42, reuse=True
)

# C3: Ablation 2 - Generalist with Acquisition-Invariant Augmentation
res_acq = run_training_job(
    run_name="leaf6_acqinv_convnext_tiny", arch="convnext_tiny", df_task=leaf_df, classes=LEAF6_CLASSES,
    fold_col="fold_group", out_dir=OUT_DIR, resolution=320, batch_size=16, epochs=15,
    use_cb_focal=False, acq_inv=True, seed=42, reuse=True
)

# Stress test leaf6_acqinv on Clean + 9 perturbations
ckpt_acq = torch.load(OUT_DIR / "leaf6_acqinv_convnext_tiny_best.pt", map_location="cpu", weights_only=False)["model"]
m_acq, _ = build_any_model("convnext_tiny", len(LEAF6_CLASSES), pretrained=False)
m_acq.load_state_dict(ckpt_acq, strict=True)
m_acq = m_acq.to(DEVICE).eval()

crop_tf = transforms.Compose([
    transforms.Resize(int(320 * 1.14), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.CenterCrop(320),
])
norm_tf = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

def apply_perturb(im, mode):
    if mode == "clean": return im
    if mode == "grayscale": return im.convert("L").convert("RGB")
    if mode == "gaussian_blur": return im.filter(ImageFilter.GaussianBlur(radius=2.5))
    if mode == "jpeg_q20":
        buf = BytesIO(); im.save(buf, format="JPEG", quality=20); buf.seek(0)
        return Image.open(buf).convert("RGB")
    if mode == "warm_cast":
        arr = np.asarray(im, dtype=np.float32) * np.array([1.20, 1.05, 0.80], dtype=np.float32)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if mode == "cool_cast":
        arr = np.asarray(im, dtype=np.float32) * np.array([0.80, 1.00, 1.25], dtype=np.float32)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if mode == "brightness_m35":
        arr = np.asarray(im, dtype=np.float32) * 0.65
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if mode == "contrast_m40":
        arr = np.asarray(im, dtype=np.float32)
        m = arr.mean(axis=(0, 1), keepdims=True)
        return Image.fromarray(np.clip((arr - m) * 0.60 + m, 0, 255).astype(np.uint8))
    if mode == "outer25_mask":
        arr = np.asarray(im, dtype=np.float32).copy()
        mean_rgb = arr.mean(axis=(0, 1))
        pad = int((320 - int(320 * np.sqrt(0.75))) // 2)
        arr[:pad, :] = mean_rgb; arr[-pad:, :] = mean_rgb
        arr[:, :pad] = mean_rgb; arr[:, -pad:] = mean_rgb
        return Image.fromarray(arr.astype(np.uint8))
    if mode == "central50_crop":
        side = int(320 * np.sqrt(0.50))
        off = (320 - side) // 2
        return im.crop((off, off, off + side, off + side)).resize((320, 320), Image.BILINEAR)
    return im

CLS_TO_IDX = {c: i for i, c in enumerate(LEAF6_CLASSES)}
h_idx = LEAF6_CLASSES.index("healthy")
dis_idx = [i for i in range(6) if i != h_idx]

class PerturbDS(Dataset):
    def __init__(self, df, mode):
        self.paths = [
            (ROOT / "data" / "cache" / str(r["cache_rel"])) if (ROOT / "data" / "cache" / str(r["cache_rel"])).exists()
            else (ROOT / "data" / "images" / str(r["relpath"]))
            for _, r in df.iterrows()
        ]
        self.labels = [CLS_TO_IDX[r["cls"]] for _, r in df.iterrows()]
        self.mode = mode
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            im = apply_perturb(crop_tf(im.convert("RGB")), self.mode)
            return norm_tf(im), self.labels[idx]

PERTURBS = ["clean", "grayscale", "gaussian_blur", "jpeg_q20", "warm_cast", "cool_cast", "brightness_m35", "contrast_m40", "outer25_mask", "central50_crop"]
acq_stress = []
for mode in PERTURBS:
    ld = DataLoader(PerturbDS(te6_df, mode), batch_size=32, shuffle=False, num_workers=0)
    lt, yt = eval_logits(m_acq, ld)
    yp = np.argmax(lt, axis=1)
    md = yt != h_idx
    acq_stress.append({
        "perturbation": mode,
        "acc": accuracy_score(yt, yp) * 100.0,
        "macro_f1_6": f1_score(yt, yp, average="macro") * 100.0,
        "macro_f1_5dis": f1_score(yt[md], yp[md], labels=dis_idx, average="macro", zero_division=0) * 100.0,
        "healthy_recall": recall_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
        "healthy_precision": precision_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
        "healthy_f1": f1_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
    })

del m_acq; gc.collect(); torch.cuda.empty_cache()

pd.DataFrame(hnsr_summary).to_csv(RES / "wave2_partC_hnsr.csv", index=False)
pd.DataFrame(acq_stress).to_csv(RES / "wave2_partC_acqinv_stress.csv", index=False)
(RES / "wave2_partC_summary.json").write_text(json.dumps({
    "hnsr": hnsr_summary, "cbfocal": res_cbf, "acqinv": res_acq, "acq_stress": acq_stress
}, indent=2), encoding="utf-8")
print("PART C COMPLETE")
