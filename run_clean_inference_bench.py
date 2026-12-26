"""Clean inference latency and native 320x320 FLOPs benchmark.

Key bug fixes over old notebook Cell 13:
1. Parameters and FLOPs computed via thop.profile on a separate disposable model instance
   at both 224x224 and 320x320 resolutions so thop hooks never pollute latency timings.
2. Latency measured with batch size 1 at 320x320 in both FP32 and FP16 using torch.inference_mode()
   (no autograd graph building!), torch.cuda.Event synchronization, warmup=30, and iters=150
   on fresh unpolluted model instances.
3. Outputs saved to runs/edge_cost_clean.csv and 3-panel figure saved to
   runs/figures/paper/fig14_resource_320.png and .pdf.
"""

import os
import sys
import copy
import shutil
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import thop

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
FIG_DIR = RUNS / "figures" / "paper"
FIG_DIR.mkdir(parents=True, exist_ok=True)
PAPER_FIG_DIR = ROOT / "paper" / "figures"
PAPER_FIG_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT))
from benchmark_runner import build_model

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
ARCH_LABELS = {
    "convnext_tiny": "ConvNeXt-T",
    "swin_t": "Swin-T",
    "mobilevitv2_100": "MobileViT-v2"
}
ARCH_COLORS = {
    "convnext_tiny": "#1f5f8b",
    "swin_t": "#b23a48",
    "mobilevitv2_100": "#2a9d8f"
}

def load_clean_model(arch, num_classes=6, device="cuda"):
    m, _ = build_model(arch, num_classes)
    pt_path = RUNS / f"leaf6_{arch}_best.pt"
    if pt_path.exists():
        ckpt = torch.load(pt_path, map_location="cpu", weights_only=False)
        if isinstance(ckpt, dict) and "model" in ckpt:
            m.load_state_dict(ckpt["model"])
            print(f"  [+] Loaded checkpoint weights from {pt_path.name}")
        elif isinstance(ckpt, dict) and "state_dict" in ckpt:
            m.load_state_dict(ckpt["state_dict"])
            print(f"  [+] Loaded state_dict from {pt_path.name}")
        else:
            print(f"  [!] Checkpoint format unexpected, using initialized model")
    else:
        print(f"  [!] Checkpoint {pt_path.name} not found, using clean initialized model")
    m.eval()
    return m.to(device)

def measure_flops_and_params(arch):
    print(f"\n--- Measuring FLOPs and Params for {arch} (Disposable Instances) ---")
    m224 = load_clean_model(arch, num_classes=6, device="cpu")
    x224 = torch.randn(1, 3, 224, 224)
    flops_224, params_224 = thop.profile(m224, inputs=(x224,), verbose=False)
    del m224, x224

    m320 = load_clean_model(arch, num_classes=6, device="cpu")
    x320 = torch.randn(1, 3, 320, 320)
    flops_320, params_320 = thop.profile(m320, inputs=(x320,), verbose=False)
    del m320, x320

    params_M = params_320 / 1e6
    gflops_224 = flops_224 / 1e9
    gflops_320 = flops_320 / 1e9
    print(f"  Params: {params_M:.3f} M | FLOPs @ 224: {gflops_224:.3f} G | FLOPs @ 320: {gflops_320:.3f} G")
    return params_M, gflops_224, gflops_320

def measure_latency_cuda(arch, precision="fp32", warmup=30, iters=150):
    device = torch.device("cuda")
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats(device)

    model = load_clean_model(arch, num_classes=6, device="cuda")
    dtype = torch.float16 if precision == "fp16" else torch.float32
    if precision == "fp16":
        model = model.half()
    model.eval()

    x = torch.randn(1, 3, 320, 320, device=device, dtype=dtype)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(x)
    torch.cuda.synchronize(device)

    start_event = torch.cuda.Event(enable_timing=True)
    end_event = torch.cuda.Event(enable_timing=True)
    latencies = []

    with torch.inference_mode():
        for _ in range(iters):
            start_event.record()
            _ = model(x)
            end_event.record()
            torch.cuda.synchronize(device)
            latencies.append(start_event.elapsed_time(end_event))

    peak_vram_mb = torch.cuda.max_memory_allocated(device) / (1024 * 1024)
    del model, x
    torch.cuda.empty_cache()

    lat = np.array(latencies)
    mean_ms = float(np.mean(lat))
    std_ms = float(np.std(lat))
    p50_ms = float(np.median(lat))

    print(f"  [{precision.upper()}] 320x320 batch=1: Mean = {mean_ms:.3f} ms, Std = {std_ms:.3f} ms, P50 = {p50_ms:.3f} ms, Peak VRAM = {peak_vram_mb:.1f} MB")
    return mean_ms, std_ms, p50_ms, peak_vram_mb

def plot_figure(df, gpu_name="NVIDIA GeForce RTX 4050 Laptop GPU"):
    print("\n--- Generating Clean 300-DPI Publication Figure 14 ---")
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 9,
        "axes.labelsize": 9.5,
        "axes.titlesize": 10,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7))
    fig.subplots_adjust(wspace=0.32, bottom=0.20)

    arch_labels = [ARCH_LABELS[a] for a in df["arch"]]
    colors = [ARCH_COLORS[a] for a in df["arch"]]
    x = np.arange(len(df))

    # Panel (a): Parameters (M)
    ax0 = axes[0]
    p_vals = df["params_M"].values
    bars0 = ax0.bar(x, p_vals, width=0.55, color=colors, edgecolor="black", linewidth=0.6, zorder=3)
    for xi, v in zip(x, p_vals):
        ax0.text(xi, v + max(p_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    ax0.set_xticks(x)
    ax0.set_xticklabels(arch_labels, rotation=15)
    ax0.set_ylabel("Parameters (M)")
    ax0.set_ylim(0, max(p_vals) * 1.18)
    ax0.set_title("(a) Model Parameters", loc="left")
    ax0.grid(axis="x", visible=False)

    # Panel (b): FLOPs @ 320x320 (GFLOPs)
    ax1 = axes[1]
    f_vals = df["gflops_320"].values
    bars1 = ax1.bar(x, f_vals, width=0.55, color=colors, edgecolor="black", linewidth=0.6, zorder=3)
    for xi, v in zip(x, f_vals):
        ax1.text(xi, v + max(f_vals) * 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(arch_labels, rotation=15)
    ax1.set_ylabel("GFLOPs @ 320×320")
    ax1.set_ylim(0, max(f_vals) * 1.18)
    ax1.set_title("(b) Computation (320×320)", loc="left")
    ax1.grid(axis="x", visible=False)

    # Panel (c): Latency @ 320x320 (ms, FP32 vs FP16)
    ax2 = axes[2]
    w = 0.35
    fp32_vals = df["fp32_mean_ms"].values
    fp32_errs = df["fp32_std_ms"].values
    fp16_vals = df["fp16_mean_ms"].values
    fp16_errs = df["fp16_std_ms"].values

    bars_fp32 = ax2.bar(x - w/2, fp32_vals, width=w, yerr=fp32_errs, capsize=2.5,
                        color=[ARCH_COLORS[a] for a in df["arch"]],
                        edgecolor="black", linewidth=0.6, label="FP32", zorder=3)
    bars_fp16 = ax2.bar(x + w/2, fp16_vals, width=w, yerr=fp16_errs, capsize=2.5,
                        color=[ARCH_COLORS[a] for a in df["arch"]], alpha=0.55,
                        hatch="//", edgecolor="black", linewidth=0.6, label="FP16", zorder=3)

    # Place labels at mean + std + 0.45 so they NEVER collide with errorbar whiskers
    for xi, v32, s32, v16, s16 in zip(x, fp32_vals, fp32_errs, fp16_vals, fp16_errs):
        ax2.text(xi - w/2, v32 + s32 + 0.45, f"{v32:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
        ax2.text(xi + w/2, v16 + s16 + 0.45, f"{v16:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(arch_labels, rotation=15)
    ax2.set_ylabel("Inference Latency (ms)")
    ax2.set_ylim(0, 25.5)
    ax2.set_title(f"(c) Latency (RTX 4050)", loc="left")
    ax2.grid(axis="x", visible=False)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=7.5, loc="upper left")

    out_png = FIG_DIR / "fig14_resource_320.png"
    out_pdf = FIG_DIR / "fig14_resource_320.pdf"

    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    fig.savefig(out_pdf, bbox_inches="tight")
    plt.close(fig)

    # Sync to paper/figures/ and website/assets/figures/ without overwriting fig09_edge_cost
    shutil.copy2(out_png, PAPER_FIG_DIR / "fig14_resource_320.png")
    shutil.copy2(out_pdf, PAPER_FIG_DIR / "fig14_resource_320.pdf")
    web_fig_dir = ROOT / "website" / "assets" / "figures"
    if web_fig_dir.exists():
        shutil.copy2(out_png, web_fig_dir / "fig14_resource_320.png")

    print(f"[+] Saved clean 3-panel figure with whisker-clear labels (ylim=25.5):")
    print(f"    Runs PNG:  {out_png}")
    print(f"    Runs PDF:  {out_pdf}")
    print(f"    Synced to: {PAPER_FIG_DIR / 'fig14_resource_320.pdf'}")

def run_benchmark():
    assert torch.cuda.is_available(), "CUDA is required for benchmark!"
    gpu_name = torch.cuda.get_device_name(0)
    print("="*80)
    print(f"CLEAN INFERENCE LATENCY & FLOPs BENCHMARK ON {gpu_name}")
    print("="*80)

    records = []
    for arch in ARCHS:
        print(f"\n=================== Benchmarking {arch} ===================")
        params_M, gflops_224, gflops_320 = measure_flops_and_params(arch)
        fp32_mean, fp32_std, fp32_p50, fp32_vram = measure_latency_cuda(arch, precision="fp32", warmup=30, iters=150)
        fp16_mean, fp16_std, fp16_p50, fp16_vram = measure_latency_cuda(arch, precision="fp16", warmup=30, iters=150)
        peak_vram = max(fp32_vram, fp16_vram)

        records.append({
            "arch": arch,
            "params_M": round(params_M, 3),
            "gflops_224": round(gflops_224, 3),
            "gflops_320": round(gflops_320, 3),
            "fp32_mean_ms": round(fp32_mean, 3),
            "fp32_std_ms": round(fp32_std, 3),
            "fp32_p50_ms": round(fp32_p50, 3),
            "fp16_mean_ms": round(fp16_mean, 3),
            "fp16_std_ms": round(fp16_std, 3),
            "fp16_p50_ms": round(fp16_p50, 3),
            "peak_vram_mb": round(peak_vram, 1)
        })

    df = pd.DataFrame(records)
    out_csv = RUNS / "edge_cost_clean.csv"
    df.to_csv(out_csv, index=False)
    print(f"\n[+] Saved clean edge cost benchmark to {out_csv}")
    print(df.to_string())

    plot_figure(df, gpu_name)
    return df

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--plot-only":
        csv_p = RUNS / "edge_cost_clean.csv"
        df = pd.read_csv(csv_p)
        plot_figure(df)
    else:
        run_benchmark()
