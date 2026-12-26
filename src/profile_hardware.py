"""Hardware profiling utility: FLOPs, parameter counts, batch-1 inference latency, and peak VRAM."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import thop
import torch

from src.models import build_backbone

ROOT = Path(__file__).resolve().parents[1]
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
ARCH_LABELS = {
    "convnext_tiny": "ConvNeXt-Tiny",
    "swin_t": "Swin-T",
    "mobilevitv2_100": "MobileViT-v2",
}


def measure_flops_and_params(arch):
    """Measures FLOPs and parameter count on isolated CPU model instances."""
    print(f"Measuring FLOPs and parameters for {ARCH_LABELS[arch]}...")

    model_224, _ = build_backbone(arch, num_classes=6, pretrained=False)
    model_224.eval()
    x224 = torch.randn(1, 3, 224, 224)
    flops_224, params_224 = thop.profile(model_224, inputs=(x224,), verbose=False)
    del model_224, x224

    model_320, _ = build_backbone(arch, num_classes=6, pretrained=False)
    model_320.eval()
    x320 = torch.randn(1, 3, 320, 320)
    flops_320, params_320 = thop.profile(model_320, inputs=(x320,), verbose=False)
    del model_320, x320

    params_m = params_320 / 1e6
    gflops_224 = flops_224 / 1e9
    gflops_320 = flops_320 / 1e9

    print(f"  Parameters: {params_m:.3f}M | FLOPs @ 224: {gflops_224:.3f}G | FLOPs @ 320: {gflops_320:.3f}G")
    return params_m, gflops_224, gflops_320


def measure_latency_cuda(arch, precision="fp32", warmup=30, iters=150, resolution=320):
    """Measures batch-1 inference latency and peak VRAM usage via CUDA Events."""
    device = torch.device("cuda")
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats(device)

    model, _ = build_backbone(arch, num_classes=6, pretrained=False)
    dtype = torch.float16 if precision == "fp16" else torch.float32
    if precision == "fp16":
        model = model.half()
    model.to(device)
    model.eval()

    x = torch.randn(1, 3, resolution, resolution, device=device, dtype=dtype)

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
    p50_ms = float(np.percentile(lat, 50))

    print(f"  {precision.upper()} Latency: {mean_ms:.2f} ± {std_ms:.2f} ms (p50: {p50_ms:.2f} ms) | Peak VRAM: {peak_vram_mb:.1f} MB")
    return mean_ms, std_ms, p50_ms, peak_vram_mb


def run_profiling(output_path, warmup=30, iters=150, device="cuda"):
    """Runs full hardware benchmark suite across all architectures."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    has_cuda = torch.cuda.is_available() and device == "cuda"
    if not has_cuda:
        print("CUDA device not available; latency and VRAM measurement requires a CUDA-enabled GPU.")

    records = []
    for arch in ARCHS:
        params_m, gflops_224, gflops_320 = measure_flops_and_params(arch)

        if has_cuda:
            fp32_mean, fp32_std, fp32_p50, vram_fp32 = measure_latency_cuda(
                arch, precision="fp32", warmup=warmup, iters=iters
            )
            fp16_mean, fp16_std, fp16_p50, vram_fp16 = measure_latency_cuda(
                arch, precision="fp16", warmup=warmup, iters=iters
            )
            peak_vram = max(vram_fp32, vram_fp16)
        else:
            fp32_mean = fp32_std = fp32_p50 = float("nan")
            fp16_mean = fp16_std = fp16_p50 = float("nan")
            peak_vram = float("nan")

        records.append({
            "arch": arch,
            "params_M": round(params_m, 3),
            "gflops_224": round(gflops_224, 3),
            "gflops_320": round(gflops_320, 3),
            "fp32_mean_ms": round(fp32_mean, 3) if has_cuda else "",
            "fp32_std_ms": round(fp32_std, 3) if has_cuda else "",
            "fp32_p50_ms": round(fp32_p50, 3) if has_cuda else "",
            "fp16_mean_ms": round(fp16_mean, 3) if has_cuda else "",
            "fp16_std_ms": round(fp16_std, 3) if has_cuda else "",
            "fp16_p50_ms": round(fp16_p50, 3) if has_cuda else "",
            "peak_vram_mb": round(peak_vram, 1) if has_cuda else "",
        })

    df = pd.DataFrame(records)
    df.to_csv(output_path, index=False)
    print(f"\nSaved hardware profile to {output_path}")
    print(df.to_string(index=False))


def parse_args():
    default_out = (
        ROOT / "runs" / "edge_cost_clean.csv"
        if (ROOT / "runs").exists()
        else ROOT / "results" / "hardware_profile.csv"
    )
    parser = argparse.ArgumentParser(description="Profile FLOPs, parameters, inference latency, and VRAM.")
    parser.add_argument(
        "--output",
        default=str(default_out),
        help="Path to save hardware profile CSV.",
    )
    parser.add_argument("--warmup", type=int, default=30, help="CUDA warmup iterations.")
    parser.add_argument("--iters", type=int, default=150, help="CUDA timed benchmark iterations.")
    parser.add_argument("--device", default="cuda", help="Execution device (cuda or cpu).")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_profiling(
        output_path=args.output,
        warmup=args.warmup,
        iters=args.iters,
        device=args.device,
    )
