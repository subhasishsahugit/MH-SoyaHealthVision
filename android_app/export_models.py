"""Export MHsoy2 PyTorch checkpoints to self-contained ONNX models with CAM outputs.

Each exported ONNX model takes an NCHW float32 tensor of shape (1, 3, 320, 320)
normalized with ImageNet mean/std and returns two outputs:
  - logits: (1, num_classes) raw classification logits
  - cams:   (1, num_classes, 10, 10) ReLU-activated Class Activation Maps
"""

from pathlib import Path
import sys
import numpy as np
import onnx
import onnxruntime as ort
from PIL import Image
import timm
import torch
import torch.nn as nn
import torchvision.models as tv_models
from torchvision import transforms

ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = ROOT / "runs"
SAMPLES_DIR = ROOT / "website" / "assets" / "samples"
OUT_DIR = Path(__file__).resolve().parent / "app" / "src" / "main" / "assets" / "models"

TRANSFORM = transforms.Compose([
    transforms.Resize(int(320 * 1.14)),
    transforms.CenterCrop(320),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


class ConvNeXtWithCam(nn.Module):
    """Wraps torchvision ConvNeXt-Tiny to return both logits and per-class CAMs."""

    def __init__(self, base_model: nn.Module):
        super().__init__()
        self.base = base_model

    def forward(self, x: torch.Tensor):
        feats = self.base.features(x)
        pooled = self.base.avgpool(feats)
        logits = self.base.classifier(pooled)
        norm_feats = self.base.classifier[0](feats)
        weights = self.base.classifier[2].weight
        cams = torch.relu(torch.einsum("kc,bchw->bkhw", weights, norm_feats))
        return logits, cams


class MobileViTv2WithCam(nn.Module):
    """Wraps timm MobileViTv2-100 to return both logits and per-class CAMs."""

    def __init__(self, base_model: nn.Module):
        super().__init__()
        self.base = base_model

    def forward(self, x: torch.Tensor):
        feats = self.base.forward_features(x)
        logits = self.base.forward_head(feats)
        weights = self.base.head.fc.weight
        cams = torch.relu(torch.einsum("kc,bchw->bkhw", weights, feats))
        return logits, cams


def load_wrapped_model(arch: str, ckpt_name: str):
    ckpt_path = RUNS_DIR / ckpt_name
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    classes = ckpt.get("classes")
    num_classes = len(classes)

    if arch == "convnext_tiny":
        base = tv_models.convnext_tiny()
        base.classifier[2] = nn.Linear(base.classifier[2].in_features, num_classes)
        base.load_state_dict(ckpt["model"])
        base.eval()
        wrapped = ConvNeXtWithCam(base).eval()
    elif arch == "mobilevitv2_100":
        base = timm.create_model("mobilevitv2_100", pretrained=False, num_classes=num_classes)
        base.load_state_dict(ckpt["model"])
        base.eval()
        wrapped = MobileViTv2WithCam(base).eval()
    else:
        raise ValueError(f"Unsupported arch: {arch}")

    return wrapped, classes


def export_one(arch: str, ckpt_name: str, out_name: str, sample_file: str):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / out_name
    wrapped, classes = load_wrapped_model(arch, ckpt_name)
    dummy = torch.randn(1, 3, 320, 320)

    with torch.no_grad():
        pt_logits, pt_cams = wrapped(dummy)

    try:
        torch.onnx.export(
            wrapped,
            dummy,
            str(out_path),
            input_names=["input"],
            output_names=["logits", "cams"],
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )
    except Exception as exc:
        print(f"Legacy ONNX export failed ({exc}), retrying with dynamo=True...")
        torch.onnx.export(
            wrapped,
            dummy,
            str(out_path),
            input_names=["input"],
            output_names=["logits", "cams"],
            opset_version=18,
            dynamo=True,
        )

    # Ensure single self-contained ONNX file (no external .data sidecar)
    model_proto = onnx.load(str(out_path), load_external_data=True)
    onnx.save_model(model_proto, str(out_path), save_as_external_data=False)
    for sidecar in OUT_DIR.glob(f"{out_name}.data*"):
        sidecar.unlink()
    for extra in OUT_DIR.glob("*.data"):
        extra.unlink()

    onnx.checker.check_model(str(out_path))

    # Verify numerical parity on real sample image
    img = Image.open(SAMPLES_DIR / sample_file).convert("RGB")
    inp = TRANSFORM(img).unsqueeze(0)
    with torch.no_grad():
        ref_logits, ref_cams = wrapped(inp)

    sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
    ort_logits, ort_cams = sess.run(["logits", "cams"], {"input": inp.numpy()})

    max_logit_diff = float(np.max(np.abs(ref_logits.numpy() - ort_logits)))
    max_cam_diff = float(np.max(np.abs(ref_cams.numpy() - ort_cams)))
    pt_top = int(np.argmax(ref_logits.numpy()))
    ort_top = int(np.argmax(ort_logits))

    assert pt_top == ort_top, f"Top-1 mismatch for {out_name}: {pt_top} vs {ort_top}"
    assert max_logit_diff < 1e-3, f"Logit drift too high for {out_name}: {max_logit_diff}"
    assert max_cam_diff < 1e-3, f"CAM drift too high for {out_name}: {max_cam_diff}"

    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(
        f"[OK] {out_name}: {size_mb:.2f} MB | classes={classes} | "
        f"pred={classes[ort_top]} | max_logit_diff={max_logit_diff:.2e} | max_cam_diff={max_cam_diff:.2e}"
    )


def main():
    specs = [
        ("convnext_tiny", "leaf6_convnext_tiny_best.pt", "leaf6_convnext_tiny.onnx", "sample_leaf_frogeye.jpg"),
        ("mobilevitv2_100", "leaf6_mobilevitv2_100_best.pt", "leaf6_mobilevitv2_100.onnx", "sample_leaf_rust.jpg"),
        ("mobilevitv2_100", "uav4_mobilevitv2_100_best.pt", "uav4_mobilevitv2_100.onnx", "sample_uav_rust.jpg"),
    ]
    for arch, ckpt, out_name, sample in specs:
        export_one(arch, ckpt, out_name, sample)


if __name__ == "__main__":
    main()
