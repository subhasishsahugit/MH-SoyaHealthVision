import os, sys, time, json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch.utils.flop_counter import FlopCounterMode
from torchvision import transforms
from PIL import Image
from thop import profile
import onnx
import onnxruntime as ort
from onnxruntime.quantization import quantize_dynamic, QuantType
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\MHsoy2")
sys.path.insert(0, str(ROOT))
from src.models import build_backbone

RUNS = ROOT / "runs"
RES = ROOT / "revision_v2" / "results"
FIG = ROOT / "revision_v2" / "figures"
ONNX_DIR = RES / "onnx"
ONNX_DIR.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]

d_ref = np.load(RUNS / "preds_leaf6_convnext_tiny.npz", allow_pickle=True)
CLASSES = list(d_ref["classes"])
CLS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

splits_df = pd.read_csv(ROOT / "data" / "meta" / "splits.csv")
leaf_df = splits_df[splits_df["task"].isin(["leaf", "leaf6"])].copy()
leaf_df["label"] = leaf_df["cls"] if "cls" in leaf_df.columns else leaf_df["class"]
test_df = leaf_df[leaf_df["fold"] == 0].reset_index(drop=True)

eval_tf = transforms.Compose([
    transforms.Resize(int(320 * 1.14), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.CenterCrop(320),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

def resolve_img_path(row):
    p = ROOT / "data" / "cache" / str(row["cache_rel"])
    return p if p.exists() else ROOT / "data" / "images" / str(row["relpath"])

# Preload test tensors once for ONNX agreement
test_imgs = []
for _, r in test_df.iterrows():
    with Image.open(resolve_img_path(r)) as im:
        test_imgs.append(eval_tf(im.convert("RGB")).numpy())
test_x_np = np.stack(test_imgs, axis=0)  # (554, 3, 320, 320)

def load_model(arch):
    ckpt = torch.load(RUNS / f"leaf6_{arch}_best.pt", map_location="cpu", weights_only=False)
    sd = ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else (ckpt["state_dict"] if isinstance(ckpt, dict) and "state_dict" in ckpt else ckpt)
    m, _ = build_backbone(arch, len(CLASSES), pretrained=False)
    m.load_state_dict(sd, strict=True)
    m.eval()
    return m

def bench_gpu(model, batch_size, fp16=False, warmup=30, iters=150):
    x = torch.randn(batch_size, 3, 320, 320, device=DEVICE)
    if fp16:
        x = x.half()
        model = model.half()
    torch.cuda.reset_peak_memory_stats(DEVICE)
    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(x)
        torch.cuda.synchronize()
        times = []
        for _ in range(iters):
            s = torch.cuda.Event(enable_timing=True)
            e = torch.cuda.Event(enable_timing=True)
            s.record()
            _ = model(x)
            e.record()
            torch.cuda.synchronize()
            times.append(s.elapsed_time(e))
    peak_mb = torch.cuda.max_memory_allocated(DEVICE) / (1024 * 1024)
    return float(np.mean(times)), float(np.std(times)), float(np.median(times)), float(peak_mb)

def measure_gpu_busy(model):
    x = torch.randn(1, 3, 320, 320, device=DEVICE)
    with torch.inference_mode():
        for _ in range(10):
            _ = model(x)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]) as prof:
            for _ in range(20):
                _ = model(x)
            torch.cuda.synchronize()
        wall_us = (time.perf_counter() - t0) * 1e6
    cuda_us = sum(e.self_device_time_total for e in prof.key_averages())
    return float(min(100.0, 100.0 * cuda_us / max(1.0, wall_us)))

def bench_cpu(model, threads=1, iters=20):
    torch.set_num_threads(threads)
    x = torch.randn(1, 3, 320, 320)
    with torch.inference_mode():
        for _ in range(5):
            _ = model(x)
        times = []
        for _ in range(iters):
            t0 = time.perf_counter()
            _ = model(x)
            times.append((time.perf_counter() - t0) * 1000.0)
    return float(np.mean(times))

rows = []
for arch in ARCHS:
    m_cpu = load_model(arch)
    params_m = sum(p.numel() for p in m_cpu.parameters()) / 1e6
    w_mb = sum(p.numel() * p.element_size() for p in m_cpu.parameters()) / (1024 * 1024)

    # thop on disposable copies
    macs_224, _ = profile(load_model(arch), inputs=(torch.randn(1, 3, 224, 224),), verbose=False)
    macs_320, _ = profile(load_model(arch), inputs=(torch.randn(1, 3, 320, 320),), verbose=False)
    gmacs_224, gmacs_320 = macs_224 / 1e9, macs_320 / 1e9

    # True FlopCounterMode GFLOPs @320
    fc = FlopCounterMode(display=False)
    with fc:
        with torch.inference_mode():
            _ = m_cpu(torch.randn(1, 3, 320, 320))
    true_gflops_320 = fc.get_total_flops() / 1e9

    # CPU PyTorch
    cpu_1t = bench_cpu(m_cpu, threads=1, iters=15)
    cpu_4t = bench_cpu(m_cpu, threads=4, iters=15)

    # PyTorch FP32 predictions on test set for ONNX agreement
    m_gpu = m_cpu.to(DEVICE)
    pt_preds = []
    with torch.inference_mode():
        for i in range(0, len(test_x_np), 32):
            bx = torch.from_numpy(test_x_np[i:i+32]).to(DEVICE)
            pt_preds.append(np.argmax(m_gpu(bx).cpu().numpy(), axis=1))
    pt_preds = np.concatenate(pt_preds)

    # GPU benchmarks
    b1_fp32_m, b1_fp32_sd, b1_fp32_p50, b1_fp32_vram = bench_gpu(m_gpu, 1, fp16=False, warmup=30, iters=150)
    b8_fp32_m, _, _, _ = bench_gpu(m_gpu, 8, fp16=False, warmup=15, iters=50)
    b32_fp32_m, _, _, _ = bench_gpu(m_gpu, 32, fp16=False, warmup=15, iters=50)
    gpu_busy = measure_gpu_busy(m_gpu)

    m_fp16 = load_model(arch).to(DEVICE)
    b1_fp16_m, b1_fp16_sd, b1_fp16_p50, b1_fp16_vram = bench_gpu(m_fp16, 1, fp16=True, warmup=30, iters=150)
    b8_fp16_m, _, _, _ = bench_gpu(load_model(arch).to(DEVICE), 8, fp16=True, warmup=15, iters=50)
    b32_fp16_m, _, _, _ = bench_gpu(load_model(arch).to(DEVICE), 32, fp16=True, warmup=15, iters=50)

    # ONNX export + INT8 quant + CPU 4t bench + agreement
    onnx_fp32_p = ONNX_DIR / f"leaf6_{arch}_fp32.onnx"
    onnx_int8_p = ONNX_DIR / f"leaf6_{arch}_int8.onnx"
    torch.onnx.export(
        load_model(arch), torch.randn(1, 3, 320, 320), str(onnx_fp32_p),
        input_names=["input"], output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}}, opset_version=17, dynamo=False
    )
    quantize_dynamic(str(onnx_fp32_p), str(onnx_int8_p), weight_type=QuantType.QInt8)

    so = ort.SessionOptions()
    so.intra_op_num_threads = 4
    sess_fp32 = ort.InferenceSession(str(onnx_fp32_p), sess_options=so, providers=["CPUExecutionProvider"])
    sess_int8 = ort.InferenceSession(str(onnx_int8_p), sess_options=so, providers=["CPUExecutionProvider"])

    def bench_ort(sess, iters=20):
        x1 = np.random.randn(1, 3, 320, 320).astype(np.float32)
        for _ in range(5): sess.run(None, {"input": x1})
        ts = []
        for _ in range(iters):
            t0 = time.perf_counter()
            sess.run(None, {"input": x1})
            ts.append((time.perf_counter() - t0) * 1000.0)
        return float(np.mean(ts))

    ort_fp32_ms = bench_ort(sess_fp32)
    ort_int8_ms = bench_ort(sess_int8)

    # Agreement on 554 test images (batched)
    ort_p_fp32 = np.concatenate([np.argmax(sess_fp32.run(None, {"input": test_x_np[i:i+32]})[0], axis=1) for i in range(0, len(test_x_np), 32)])
    ort_p_int8 = np.concatenate([np.argmax(sess_int8.run(None, {"input": test_x_np[i:i+32]})[0], axis=1) for i in range(0, len(test_x_np), 32)])
    agree_fp32 = float(np.mean(ort_p_fp32 == pt_preds) * 100.0)
    agree_int8 = float(np.mean(ort_p_int8 == pt_preds) * 100.0)

    rows.append({
        "arch": arch, "params_M": params_m, "weights_MB": w_mb,
        "gmacs_224": gmacs_224, "gmacs_320": gmacs_320, "true_gflops_320": true_gflops_320,
        "gpu_b1_fp32_ms": b1_fp32_m, "gpu_b1_fp32_sd": b1_fp32_sd, "gpu_b1_fp32_p50": b1_fp32_p50, "gpu_b1_fp32_vram_MB": b1_fp32_vram,
        "gpu_b8_fp32_ms": b8_fp32_m, "gpu_b32_fp32_ms": b32_fp32_m,
        "gpu_b1_fp16_ms": b1_fp16_m, "gpu_b1_fp16_sd": b1_fp16_sd, "gpu_b1_fp16_p50": b1_fp16_p50, "gpu_b1_fp16_vram_MB": b1_fp16_vram,
        "gpu_b8_fp16_ms": b8_fp16_m, "gpu_b32_fp16_ms": b32_fp16_m,
        "gpu_busy_pct": gpu_busy, "cpu_1t_ms": cpu_1t, "cpu_4t_ms": cpu_4t,
        "onnx_fp32_ms": ort_fp32_ms, "onnx_int8_ms": ort_int8_ms,
        "agree_fp32_pct": agree_fp32, "agree_int8_pct": agree_int8,
        "onnx_fp32_MB": onnx_fp32_p.stat().st_size / (1024 * 1024),
        "onnx_int8_MB": onnx_int8_p.stat().st_size / (1024 * 1024),
    })

eff_df = pd.DataFrame(rows)
eff_df.to_csv(RES / "efficiency_verified.csv", index=False)

# Inspect existing android_app ONNX files
android_onnx = []
for op in sorted((ROOT / "android_app").rglob("*.onnx")) if (ROOT / "android_app").exists() else []:
    android_onnx.append(f"{op.relative_to(ROOT)}: {op.stat().st_size/(1024*1024):.2f} MB")

# Regenerate Figure 9
plt.rcParams.update({"font.family": "serif", "font.size": 10})
fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=300)
for _, r in eff_df.iterrows():
    ax.scatter(r["gmacs_320"], r["gpu_b1_fp16_ms"], s=r["params_M"] * 12, alpha=0.8, label=f"{r['arch']} ({r['true_gflops_320']:.1f} true GFLOPs)")
    ax.annotate(r["arch"], (r["gmacs_320"], r["gpu_b1_fp16_ms"]), xytext=(6, 4), textcoords="offset points", fontsize=9)
ax.set_xlabel("GMACs at 320x320")
ax.set_ylabel("RTX 4050 FP16 Batch-1 Latency (ms)")
ax.set_title("Compute vs. Latency (Bubble Size = Parameters M)")
ax.grid(True, linestyle="--", alpha=0.4)
ax.legend(frameon=False, fontsize=8)
plt.tight_layout()
fig.savefig(FIG / "fig09_efficiency_verified.png", dpi=300)
fig.savefig(FIG / "fig09_efficiency_verified.pdf")
plt.close(fig)

(RES / "wave1_part3_summary.json").write_text(json.dumps({"rows": rows, "android_onnx": android_onnx}, indent=2), encoding="utf-8")
print("PART 3 COMPLETE")
