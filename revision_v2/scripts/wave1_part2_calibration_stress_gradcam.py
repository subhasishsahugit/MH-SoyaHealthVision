import os, sys, json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
import timm
from PIL import Image, ImageFilter
from io import BytesIO
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    matthews_corrcoef, cohen_kappa_score, roc_auc_score, log_loss
)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
from src.models import build_backbone
RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FIG = ROOT / "revision_v2" / "figures"
RES.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]

splits_df = pd.read_csv(ROOT / "data" / "meta" / "splits.csv")
leaf_df = splits_df[splits_df["task"].isin(["leaf", "leaf6"])].copy()
leaf_df["label"] = leaf_df["cls"] if "cls" in leaf_df.columns else leaf_df["class"]

# Determine class ordering from preds_leaf6_convnext_tiny.npz
d_ref = np.load(RUNS / "preds_leaf6_convnext_tiny.npz", allow_pickle=True)
CLASSES = list(d_ref["classes"])
CLS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

val_df = leaf_df[leaf_df["fold"] == 1].reset_index(drop=True)
test_df = leaf_df[leaf_df["fold"] == 0].reset_index(drop=True)

def resolve_img_path(row):
    p = ROOT / "data" / "cache" / str(row["cache_rel"])
    if p.exists():
        return p
    return ROOT / "data" / "images" / str(row["relpath"])

eval_tf = transforms.Compose([
    transforms.Resize(int(320 * 1.14), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.CenterCrop(320),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

class LeafDS(Dataset):
    def __init__(self, df, tf=eval_tf):
        self.paths = [resolve_img_path(r) for _, r in df.iterrows()]
        self.labels = [CLS_TO_IDX[r["label"]] for _, r in df.iterrows()]
        self.tf = tf
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            im = im.convert("RGB")
            x = self.tf(im)
        return x, self.labels[idx]

def load_model(arch):
    ckpt = torch.load(RUNS / f"leaf6_{arch}_best.pt", map_location="cpu", weights_only=False)
    sd = ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else (ckpt["state_dict"] if isinstance(ckpt, dict) and "state_dict" in ckpt else ckpt)
    m, _ = build_backbone(arch, len(CLASSES), pretrained=False)
    m.load_state_dict(sd, strict=True)
    m.to(DEVICE).eval()
    return m

@torch.inference_mode()
def get_logits(model, loader):
    all_logits, all_y = [], []
    for x, y in loader:
        x = x.to(DEVICE, non_blocking=True)
        out = model(x)
        all_logits.append(out.cpu().numpy())
        all_y.append(y.numpy())
    return np.concatenate(all_logits, axis=0), np.concatenate(all_y, axis=0)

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

def brier_mc(probs, y_true, n_cls=6):
    oh = np.eye(n_cls)[y_true]
    return float(np.mean(np.sum((probs - oh) ** 2, axis=1)))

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

# ==============================================================================
# TASK 5: CALIBRATION, EXTENDED METRICS & CONFIDENT LEARNING
# ==============================================================================
val_loader = DataLoader(LeafDS(val_df), batch_size=32, shuffle=False, num_workers=0)
test_loader = DataLoader(LeafDS(test_df), batch_size=32, shuffle=False, num_workers=0)

report = {"task5": [], "task6": [], "task7": []}
cal_probs_test = []
raw_probs_test = []
y_test_ref = None
loaded_models = {}

for arch in ARCHS:
    m = load_model(arch)
    loaded_models[arch] = m
    lv, yv = get_logits(m, val_loader)
    lt, yt = get_logits(m, test_loader)
    y_test_ref = yt
    T = fit_temperature(lv, yv)
    pr_raw = torch.softmax(torch.tensor(lt), dim=1).numpy()
    pr_cal = torch.softmax(torch.tensor(lt / T), dim=1).numpy()
    raw_probs_test.append(pr_raw)
    cal_probs_test.append(pr_cal)
    np.savez(RES / f"logits_cal_leaf6_{arch}.npz", logits_test=lt, probs_raw=pr_raw, probs_cal=pr_cal, y_true=yt, T=T, classes=CLASSES)

    yp = np.argmax(pr_raw, axis=1)
    acc = accuracy_score(yt, yp) * 100.0
    f1 = f1_score(yt, yp, average="macro") * 100.0
    prec = precision_score(yt, yp, average="macro", zero_division=0) * 100.0
    rec = recall_score(yt, yp, average="macro", zero_division=0) * 100.0
    mcc = matthews_corrcoef(yt, yp)
    kappa = cohen_kappa_score(yt, yp)
    auc = roc_auc_score(yt, pr_raw, multi_class="ovr", average="macro")
    ece_r, ece_c = ece_15(pr_raw, yt), ece_15(pr_cal, yt)
    br_r, br_c = brier_mc(pr_raw, yt), brier_mc(pr_cal, yt)
    nll_r, nll_c = log_loss(yt, pr_raw), log_loss(yt, pr_cal)
    report["task5"].append(
        f"{arch}: T={T:.3f} | Acc={acc:.2f}%, F1={f1:.2f}%, Prec={prec:.2f}%, Rec={rec:.2f}%, "
        f"MCC={mcc:.4f}, Kappa={kappa:.4f}, AUC={auc:.4f} | "
        f"ECE {ece_r:.4f}->{ece_c:.4f}, Brier {br_r:.4f}->{br_c:.4f}, NLL {nll_r:.4f}->{nll_c:.4f}"
    )

ens_cal = np.mean(cal_probs_test, axis=0)
yp_ens = np.argmax(ens_cal, axis=1)
report["task5"].append(
    f"3-Model Calibrated Ensemble (leaf6): Acc={accuracy_score(y_test_ref, yp_ens)*100:.2f}%, "
    f"MacroF1={f1_score(y_test_ref, yp_ens, average='macro')*100:.2f}%, "
    f"ECE={ece_15(ens_cal, y_test_ref):.4f}, NLL={log_loss(y_test_ref, ens_cal):.4f}"
)

# Confident Learning (Northcutt et al., 2021)
thresholds = [np.mean(ens_cal[y_test_ref == k, k]) for k in range(len(CLASSES))]
disputed = []
for i in range(len(y_test_ref)):
    g = int(y_test_ref[i])
    p_cls = int(np.argmax(ens_cal[i]))
    if p_cls != g and ens_cal[i, p_cls] >= thresholds[p_cls]:
        margin = float(ens_cal[i, p_cls] - ens_cal[i, g])
        disputed.append({
            "index": i,
            "relpath": test_df.iloc[i]["relpath"],
            "given_label": CLASSES[g],
            "ensemble_pred": CLASSES[p_cls],
            "pred_prob": float(ens_cal[i, p_cls]),
            "given_prob": float(ens_cal[i, g]),
            "margin": margin
        })
disp_df = pd.DataFrame(disputed).sort_values("margin", ascending=False)
disp_df.head(15).to_csv(RES / "label_noise_candidates.csv", index=False)
pair_counts = Counter((r["given_label"], r["ensemble_pred"]) for r in disputed)
report["task5"].append(f"Confident Learning: disputed={len(disputed)}/{len(y_test_ref)} ({100*len(disputed)/len(y_test_ref):.2f}%)")
report["task5"].append(f"  Top pairs: {pair_counts.most_common(6)}")

# ==============================================================================
# TASK 6: 9 SHORTCUT STRESS PERTURBATIONS
# ==============================================================================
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
        # Inner 75% area -> side = sqrt(0.75)*320 = 277 -> margin ~21 px
        pad = int((320 - int(320 * np.sqrt(0.75))) // 2)
        arr[:pad, :] = mean_rgb; arr[-pad:, :] = mean_rgb
        arr[:, :pad] = mean_rgb; arr[:, -pad:] = mean_rgb
        return Image.fromarray(arr.astype(np.uint8))
    if mode == "central50_crop":
        side = int(320 * np.sqrt(0.50))
        off = (320 - side) // 2
        return im.crop((off, off, off + side, off + side)).resize((320, 320), Image.BILINEAR)
    return im

PERTURBS = ["clean", "grayscale", "gaussian_blur", "jpeg_q20", "warm_cast", "cool_cast", "brightness_m35", "contrast_m40", "outer25_mask", "central50_crop"]
stress_rows = []
h_idx = CLASSES.index("healthy")
dis_idx = [i for i in range(len(CLASSES)) if i != h_idx]

class PerturbDS(Dataset):
    def __init__(self, df, mode):
        self.paths = [resolve_img_path(r) for _, r in df.iterrows()]
        self.labels = [CLS_TO_IDX[r["label"]] for _, r in df.iterrows()]
        self.mode = mode
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            im = crop_tf(im.convert("RGB"))
            im = apply_perturb(im, self.mode)
            return norm_tf(im), self.labels[idx]

for mode in PERTURBS:
    ld = DataLoader(PerturbDS(test_df, mode), batch_size=32, shuffle=False, num_workers=0)
    for arch in ARCHS:
        lt, yt = get_logits(loaded_models[arch], ld)
        yp = np.argmax(lt, axis=1)
        acc = accuracy_score(yt, yp) * 100.0
        f1_6 = f1_score(yt, yp, average="macro") * 100.0
        mask_d = yt != h_idx
        f1_5 = f1_score(yt[mask_d], yp[mask_d], labels=dis_idx, average="macro", zero_division=0) * 100.0
        h_rec = recall_score(yt == h_idx, yp == h_idx) * 100.0
        stress_rows.append({"perturbation": mode, "arch": arch, "acc": acc, "macro_f1_6": f1_6, "macro_f1_5dis": f1_5, "healthy_recall": h_rec})

stress_df = pd.DataFrame(stress_rows)
stress_df.to_csv(RES / "shortcut_stress_tests.csv", index=False)
for arch in ARCHS:
    sub = stress_df[stress_df["arch"] == arch]
    c_row = sub[sub["perturbation"] == "clean"].iloc[0]
    w_row = sub.loc[sub["healthy_recall"].idxmin()]
    report["task6"].append(
        f"{arch}: Clean(Acc={c_row['acc']:.2f}%, H_Rec={c_row['healthy_recall']:.2f}%) | "
        f"Worst_H_Rec={w_row['perturbation']}({w_row['healthy_recall']:.2f}%, Acc={w_row['acc']:.2f}%)"
    )

# ==============================================================================
# TASK 7: GRAD-CAM FAITHFULNESS (10-STEP DELETION AUC)
# ==============================================================================
rng = np.random.default_rng(42)
sample_indices = []
for k, cname in enumerate(CLASSES):
    idxs = test_df.index[test_df["label"] == cname].tolist()
    take = min(20, len(idxs))
    chosen = rng.choice(idxs, size=take, replace=False)
    sample_indices.extend(chosen.tolist())

sub_df = test_df.iloc[sample_indices].reset_index(drop=True)
gcam_rows = []

def get_target_layer(model, arch):
    if arch == "convnext_tiny":
        return model.features[-1][-1]
    if arch == "swin_t":
        return model.features[-1][-1].norm1
    if arch == "mobilevitv2_100":
        return model.stages[-1]
    raise ValueError(arch)

for arch in ARCHS:
    m = loaded_models[arch]
    tlayer = get_target_layer(m, arch)
    acts, grads = [], []
    def fwd_hook(mod, inp, out): acts.append(out.detach())
    def bwd_hook(mod, gin, gout): grads.append(gout[0].detach())
    h1 = tlayer.register_forward_hook(fwd_hook)
    h2 = tlayer.register_full_backward_hook(bwd_hook)

    aucs_cam, aucs_rnd = [], []
    fracs = np.linspace(0.0, 1.0, 11)
    for _, row in sub_df.iterrows():
        with Image.open(resolve_img_path(row)) as im:
            x = eval_tf(im.convert("RGB")).unsqueeze(0).to(DEVICE)
        y_true = CLS_TO_IDX[row["label"]]
        acts.clear(); grads.clear()
        m.zero_grad()
        out = m(x)
        out[0, y_true].backward()
        A = acts[0]
        G = grads[0]
        if arch == "swin_t" and A.ndim == 4 and A.shape[-1] != A.shape[1]:
            A = A.permute(0, 3, 1, 2)
            G = G.permute(0, 3, 1, 2)
        w = G.mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((w * A).sum(dim=1, keepdim=True))
        cam = F.interpolate(cam, size=(320, 320), mode="bilinear", align_corners=False)[0, 0].cpu().numpy()
        order_cam = np.argsort(-cam.ravel())
        order_rnd = rng.permutation(320 * 320)

        x_flat = x[0].view(3, -1).clone()
        ch_mean = x_flat.mean(dim=1, keepdim=True)

        def eval_del(order):
            probs_curve = []
            with torch.inference_mode():
                for f in fracs:
                    k_pix = int(f * 320 * 320)
                    xm = x_flat.clone()
                    if k_pix > 0:
                        xm[:, order[:k_pix]] = ch_mean
                    p = torch.softmax(m(xm.view(1, 3, 320, 320)), dim=1)[0, y_true].item()
                    probs_curve.append(p)
            return float(np.trapezoid(probs_curve, fracs))

        aucs_cam.append(eval_del(order_cam))
        aucs_rnd.append(eval_del(order_rnd))

    h1.remove(); h2.remove()
    m_cam, m_rnd = float(np.mean(aucs_cam)), float(np.mean(aucs_rnd))
    gap = m_rnd - m_cam
    gcam_rows.append({"arch": arch, "n": len(sub_df), "del_auc_gradcam": m_cam, "del_auc_random": m_rnd, "faithfulness_gap": gap})
    report["task7"].append(f"{arch} (n={len(sub_df)}): DelAUC_GradCAM={m_cam:.4f}, DelAUC_Random={m_rnd:.4f}, FaithfulnessGap={gap:.4f}")

gcam_df = pd.DataFrame(gcam_rows)
gcam_df.to_csv(RES / "gradcam_deletion_auc.csv", index=False)

fig, ax = plt.subplots(figsize=(6.5, 4.0), dpi=300)
x_pos = np.arange(len(gcam_df))
ax.bar(x_pos - 0.18, gcam_df["del_auc_gradcam"], width=0.35, label="Grad-CAM Deletion AUC")
ax.bar(x_pos + 0.18, gcam_df["del_auc_random"], width=0.35, label="Random Deletion AUC")
ax.set_xticks(x_pos); ax.set_xticklabels(gcam_df["arch"])
ax.set_ylabel("Deletion AUC (lower = more faithful)")
ax.set_title("Grad-CAM Faithfulness (10-Step Deletion, n=120)")
ax.legend(frameon=False); ax.grid(True, axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()
fig.savefig(FIG / "fig_gradcam_deletion_auc.png", dpi=300)
fig.savefig(FIG / "fig_gradcam_deletion_auc.pdf")
plt.close(fig)

(RES / "wave1_part2_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("PART 2 COMPLETE")
