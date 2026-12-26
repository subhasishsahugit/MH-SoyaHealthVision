import os, sys, json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image, ImageFilter, ExifTags
from io import BytesIO
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
from src.models import build_backbone

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
RES.mkdir(parents=True, exist_ok=True)
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# ==============================================================================
# A1: FULL 2,769-IMAGE EXIF CENSUS
# ==============================================================================
splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
leaf_df["label"] = leaf_df["cls"]

exif_rows = []
for _, r in leaf_df.iterrows():
    ip = ROOT / "data" / "images" / str(r["relpath"])
    make, model, sw, dt = "No_EXIF", "No_EXIF", "No_EXIF", "No_EXIF"
    if ip.exists():
        try:
            with Image.open(ip) as im:
                ex = im.getexif()
                if ex and len(ex) > 0:
                    make = str(ex.get(271, "None")).strip()
                    model = str(ex.get(272, "None")).strip()
                    sw = str(ex.get(305, "None")).strip()
                    dt = str(ex.get(306, "None")).strip()
        except Exception:
            pass
    exif_rows.append({"cls": r["label"], "make": make, "model": model, "software": sw, "datetime": dt})

exif_df = pd.DataFrame(exif_rows)
exif_df.to_csv(RES / "leaf_full_exif_census.csv", index=False)

a1_lines = [f"Total curated leaf images scanned: {len(exif_df)}"]
for cls, grp in exif_df.groupby("cls"):
    combos = Counter(zip(grp["model"], grp["software"]))
    combo_str = "; ".join([f"({m}, {s}): {c}" for (m, s), c in combos.most_common()])
    a1_lines.append(f"  {cls} (N={len(grp)}): {combo_str}")

# ==============================================================================
# A2: FULL 10-ROW SHORTCUT STRESS TABLE WITH HEALTHY PRECISION & F1
# ==============================================================================
d_ref = np.load(RUNS / "preds_leaf6_convnext_tiny.npz", allow_pickle=True)
CLASSES = list(d_ref["classes"])
CLS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}
h_idx = CLASSES.index("healthy")
dis_idx = [i for i in range(len(CLASSES)) if i != h_idx]
test_df = leaf_df[leaf_df["fold_group"] == 0].reset_index(drop=True)

crop_tf = transforms.Compose([
    transforms.Resize(int(320 * 1.14), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.CenterCrop(320),
])
norm_tf = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

def resolve_img(row):
    p = ROOT / "data" / "cache" / str(row["cache_rel"])
    return p if p.exists() else ROOT / "data" / "images" / str(row["relpath"])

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

class PerturbDS(Dataset):
    def __init__(self, df, mode):
        self.paths = [resolve_img(r) for _, r in df.iterrows()]
        self.labels = [CLS_TO_IDX[r["label"]] for _, r in df.iterrows()]
        self.mode = mode
    def __len__(self): return len(self.paths)
    def __getitem__(self, idx):
        with Image.open(self.paths[idx]) as im:
            im = apply_perturb(crop_tf(im.convert("RGB")), self.mode)
            return norm_tf(im), self.labels[idx]

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
models = {}
for arch in ARCHS:
    ckpt = torch.load(RUNS / f"leaf6_{arch}_best.pt", map_location="cpu", weights_only=False)
    sd = ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else ckpt
    m, _ = build_backbone(arch, len(CLASSES), pretrained=False)
    m.load_state_dict(sd, strict=True)
    models[arch] = m.to(DEVICE).eval()

PERTURBS = ["clean", "grayscale", "gaussian_blur", "jpeg_q20", "warm_cast", "cool_cast", "brightness_m35", "contrast_m40", "outer25_mask", "central50_crop"]
stress_rows = []
for mode in PERTURBS:
    ld = DataLoader(PerturbDS(test_df, mode), batch_size=32, shuffle=False, num_workers=0)
    for arch in ARCHS:
        logits, ys = [], []
        with torch.inference_mode():
            for x, y in ld:
                logits.append(models[arch](x.to(DEVICE)).cpu().numpy())
                ys.append(y.numpy())
        lt = np.concatenate(logits); yt = np.concatenate(ys); yp = np.argmax(lt, axis=1)
        mask_d = yt != h_idx
        stress_rows.append({
            "perturbation": mode, "arch": arch,
            "acc": accuracy_score(yt, yp) * 100.0,
            "macro_f1_6": f1_score(yt, yp, average="macro") * 100.0,
            "macro_f1_5dis": f1_score(yt[mask_d], yp[mask_d], labels=dis_idx, average="macro", zero_division=0) * 100.0,
            "healthy_recall": recall_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
            "healthy_precision": precision_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
            "healthy_f1": f1_score(yt == h_idx, yp == h_idx, zero_division=0) * 100.0,
        })

stress_df = pd.DataFrame(stress_rows)
stress_df.to_csv(RES / "shortcut_stress_full_metrics.csv", index=False)

# ==============================================================================
# A3: SWIN-TINY GRAD-CAM ORIENTATION AUDIT
# ==============================================================================
rng = np.random.default_rng(42)
sample_idx = []
for c in CLASSES:
    idxs = test_df.index[test_df["label"] == c].tolist()
    sample_idx.extend(rng.choice(idxs, size=min(20, len(idxs)), replace=False).tolist())
sub_df = test_df.iloc[sample_idx].reset_index(drop=True)

eval_tf = transforms.Compose([crop_tf, norm_tf])
swin = models["swin_t"]

# Inspect exact shape of features[-1] and features[-2]
x0 = torch.randn(1, 3, 320, 320, device=DEVICE)
shapes = {}
def reg_shape(name, mod):
    def hk(m, inp, out): shapes[name] = tuple(out.shape)
    return mod.register_forward_hook(hk)
h_a = reg_shape("features[-1]", swin.features[-1])
h_b = reg_shape("features[-2]", swin.features[-2])
with torch.inference_mode():
    _ = swin(x0)
h_a.remove(); h_b.remove()

def run_swin_cam(layer_mod, layer_name):
    acts, grads = [], []
    h1 = layer_mod.register_forward_hook(lambda m, i, o: acts.append(o.detach()))
    h2 = layer_mod.register_full_backward_hook(lambda m, gi, go: grads.append(go[0].detach()))
    aucs_cam, aucs_rnd = [], []
    fracs = np.linspace(0.0, 1.0, 11)
    for _, row in sub_df.iterrows():
        with Image.open(resolve_img(row)) as im:
            x = eval_tf(im.convert("RGB")).unsqueeze(0).to(DEVICE)
        yt = CLS_TO_IDX[row["label"]]
        acts.clear(); grads.clear()
        swin.zero_grad()
        swin(x)[0, yt].backward()
        A, G = acts[0], grads[0]
        # Swin features are (B, H, W, C) -> permute to (B, C, H, W)
        if A.ndim == 4 and A.shape[1] == A.shape[2]:
            A = A.permute(0, 3, 1, 2)
            G = G.permute(0, 3, 1, 2)
        w = G.mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((w * A).sum(dim=1, keepdim=True))
        cam = F.interpolate(cam, size=(320, 320), mode="bilinear", align_corners=False)[0, 0].cpu().numpy()
        o_cam = np.argsort(-cam.ravel())
        o_rnd = rng.permutation(320 * 320)
        xf = x[0].view(3, -1).clone()
        cm = xf.mean(dim=1, keepdim=True)
        def del_auc(order):
            ps = []
            with torch.inference_mode():
                for f in fracs:
                    k = int(f * 320 * 320)
                    xm = xf.clone()
                    if k > 0: xm[:, order[:k]] = cm
                    ps.append(torch.softmax(swin(xm.view(1, 3, 320, 320)), dim=1)[0, yt].item())
            return float(np.trapezoid(ps, fracs))
        aucs_cam.append(del_auc(o_cam))
        aucs_rnd.append(del_auc(o_rnd))
    h1.remove(); h2.remove()
    mc, mr = float(np.mean(aucs_cam)), float(np.mean(aucs_rnd))
    return f"{layer_name} (shape={shapes.get(layer_name)}): DelAUC_CAM={mc:.4f}, DelAUC_Rnd={mr:.4f}, Gap={mr-mc:.4f}"

a3_lines = [
    f"Swin-Tiny layer shapes at 320x320: {shapes}",
    run_swin_cam(swin.features[-1], "features[-1]"),
    run_swin_cam(swin.features[-2], "features[-2]"),
]

(RES / "wave2_partA_summary.json").write_text(json.dumps({"a1": a1_lines, "a3": a3_lines}, indent=2), encoding="utf-8")
print("PART A COMPLETE")
