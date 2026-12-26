"""HTTP prediction server and API backend for the soybean disease recognition demo."""

import argparse
import base64
import io
import json
import logging
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import urlparse

import numpy as np
from PIL import Image, ImageOps

import torch
import torchvision.models as models
from torchvision import transforms
import timm

# Configure clean logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("server")

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
RESULTS_DIR = PROJECT_ROOT / "results"
RUNS_DIR = PROJECT_ROOT / "runs"

PORT = 8000
HOST = "0.0.0.0"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Class metadata & agronomic advice
DISEASE_METADATA = {
    "frog_eye_leaf_spot": {
        "short": "Frog-eye leaf spot",
        "name": "Frog-Eye Leaf Spot",
        "pathogen": "Cercospora sojina (Fungal)",
        "severity": "Moderate to High",
        "symptoms": "Circular to angular lesions with reddish-brown to purple borders and light grey or tan centers.",
        "treatment": "Apply QoI (strobilurin) or DMI (triazole) fungicides during R1 (beginning bloom) to R3 (beginning pod). Recommended active ingredients: Azoxystrobin, Pyraclostrobin, or Difenoconazole.",
        "prevention": "Rotate with non-host crops (corn, sorghum) for 1-2 seasons; plant resistant soybean cultivars and manage crop residue.",
    },
    "healthy": {
        "short": "Healthy",
        "name": "Healthy Soybean Foliage",
        "pathogen": "None (Normal Foliage)",
        "severity": "None",
        "symptoms": "Uniform chlorophyll pigmentation, intact leaf margins, and absence of chlorotic or necrotic spots.",
        "treatment": "No disease intervention required. Continue regular scouting and standard vegetative fertility management.",
        "prevention": "Maintain balanced soil fertility (N-P-K), certified pathogen-free seed stock, and optimal plant spacing.",
    },
    "mosaic_virus": {
        "short": "Mosaic virus",
        "name": "Soybean Mosaic Virus (SMV)",
        "pathogen": "Potyviridae (Viral)",
        "severity": "High (Systemic)",
        "symptoms": "Severe foliar rugosity, downward leaf curling, blister-like dark green puckering, and systemic leaf chlorosis.",
        "treatment": "No curative chemical treatment exists for viral pathogens. Rogue and destroy severely infected plants to prevent field-wide vector spread.",
        "prevention": "Manage aphid vectors using threshold-guided insecticides; plant certified virus-free seed; maintain weed-free buffer borders.",
    },
    "pest_attack": {
        "short": "Pest attack",
        "name": "Insect Pest Damage",
        "pathogen": "Spodoptera litura / Semilooper / Girdle Beetle",
        "severity": "Moderate to Critical",
        "symptoms": "Irregular foliar skeletonization, shot-hole perforations, defoliation margins, and visible larval frass.",
        "treatment": "Apply targeted biorational or chemical insecticides when defoliation reaches threshold: Chlorantraniliprole 18.5% SC or Emamectin Benzoate 5% SG.",
        "prevention": "Deploy pheromone traps (10-12 traps/ha) for early adult monitoring; preserve beneficial natural enemies (spiders, parasitoid wasps).",
    },
    "rust": {
        "short": "Soybean rust",
        "name": "Asian Soybean Rust",
        "pathogen": "Phakopsora pachyrhizi (Obligate Fungal)",
        "severity": "Critical (Epidemic Potential)",
        "symptoms": "Abundant polygonal lesions on adaxial surface; tan, raised pustules (uredinia) on abaxial surface with powdery spore release.",
        "treatment": "Immediate preventative or early curative application of multi-site fungicides (Mancozeb) combined with triazole/strobilurin premixes (Pyraclostrobin + Epoxiconazole).",
        "prevention": "Plant early-maturing varieties to escape peak late-season airborne spore showers; monitor weather forecasts for prolonged humidity.",
    },
    "septoria_brown_spot": {
        "short": "Septoria brown spot",
        "name": "Septoria Brown Spot",
        "pathogen": "Septoria glycines (Fungal)",
        "severity": "Moderate",
        "symptoms": "Numerous small, irregular, dark brown to black spots on lower leaves coalescing into larger necrotic patches and early senescence.",
        "treatment": "Fungicide application is warranted if disease spreads from lower canopy to upper third during pod fill. Apply copper oxychloride or strobilurin-based foliar spray.",
        "prevention": "Practice 2-year crop rotation; use clean seed and improve canopy aeration via proper row spacing.",
    },
}

RESIZE_SHORT = int(320 * 1.14)
CROP_SIZE = 320

TRANSFORM = transforms.Compose([
    transforms.Resize(RESIZE_SHORT),
    transforms.CenterCrop(CROP_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

MODELS = {}


def find_checkpoint(filename):
    """Searches standard directories for a checkpoint file."""
    for folder in [RUNS_DIR, RESULTS_DIR, PROJECT_ROOT / "checkpoints"]:
        p = folder / filename
        if p.exists():
            return p
    return None


def _warmup_model(model):
    """Runs one dummy inference pass so CUDA kernels are warmed before HTTP traffic."""
    with torch.inference_mode():
        _ = model(torch.zeros(1, 3, CROP_SIZE, CROP_SIZE, device=DEVICE))
    if DEVICE.type == "cuda":
        torch.cuda.synchronize()


def load_models():
    """Loads trained PyTorch checkpoints into memory if present."""
    logger.info(f"Initializing recognition engine on device: {DEVICE}")

    # ConvNeXt-Tiny
    ckpt_path = find_checkpoint("leaf6_convnext_tiny_best.pt")
    if ckpt_path:
        try:
            ckpt_cx = torch.load(ckpt_path, map_location=DEVICE, weights_only=False)
            m_cx = models.convnext_tiny()
            num_classes = len(ckpt_cx.get("classes", [])) or 6
            m_cx.classifier[2] = torch.nn.Linear(m_cx.classifier[2].in_features, num_classes)
            if "model" in ckpt_cx:
                m_cx.load_state_dict(ckpt_cx["model"])
            m_cx.to(DEVICE)
            m_cx.eval()
            _warmup_model(m_cx)
            MODELS["convnext_tiny"] = {
                "model": m_cx,
                "classes": ckpt_cx.get("classes", list(DISEASE_METADATA.keys())),
                "name": "ConvNeXt-Tiny (Top Accuracy: 77.62%)",
            }
            logger.info(f"Loaded ConvNeXt-Tiny checkpoint from {ckpt_path}")
        except Exception as exc:
            logger.warning(f"Could not load ConvNeXt-Tiny checkpoint: {exc}")

    # MobileViT-v2
    ckpt_path_mv = find_checkpoint("leaf6_mobilevitv2_100_best.pt")
    if ckpt_path_mv:
        try:
            ckpt_mv = torch.load(ckpt_path_mv, map_location=DEVICE, weights_only=False)
            num_classes = len(ckpt_mv.get("classes", [])) or 6
            m_mv = timm.create_model("mobilevitv2_100", pretrained=False, num_classes=num_classes)
            if "model" in ckpt_mv:
                m_mv.load_state_dict(ckpt_mv["model"])
            m_mv.to(DEVICE)
            m_mv.eval()
            _warmup_model(m_mv)
            MODELS["mobilevitv2_100"] = {
                "model": m_mv,
                "classes": ckpt_mv.get("classes", list(DISEASE_METADATA.keys())),
                "name": "MobileViT-v2 (Edge Lightweight: 4.39M params)",
            }
            logger.info(f"Loaded MobileViT-v2 checkpoint from {ckpt_path_mv}")
        except Exception as exc:
            logger.warning(f"Could not load MobileViT-v2 checkpoint: {exc}")

    # UAV MobileViT-v2
    ckpt_path_uav = find_checkpoint("uav4_mobilevitv2_100_best.pt")
    if ckpt_path_uav:
        try:
            ckpt_uav = torch.load(ckpt_path_uav, map_location=DEVICE, weights_only=False)
            num_classes = len(ckpt_uav.get("classes", [])) or 4
            m_uav = timm.create_model("mobilevitv2_100", pretrained=False, num_classes=num_classes)
            if "model" in ckpt_uav:
                m_uav.load_state_dict(ckpt_uav["model"])
            m_uav.to(DEVICE)
            m_uav.eval()
            _warmup_model(m_uav)
            MODELS["uav4"] = {
                "model": m_uav,
                "classes": ckpt_uav.get("classes", ["healthy", "mosaic_virus", "pest_attack", "rust"]),
                "name": "UAV MobileViT-v2 (UAV Accuracy: 99.47%)",
            }
            logger.info(f"Loaded UAV MobileViT-v2 checkpoint from {ckpt_path_uav}")
        except Exception as exc:
            logger.warning(f"Could not load UAV MobileViT-v2 checkpoint: {exc}")


def _resize_for_overlay(img_pil, max_dim=1024):
    """Downscales oversized images for compact, fast overlay generation."""
    w, h = img_pil.size
    if max(w, h) <= max_dim:
        return img_pil
    scale = max_dim / float(max(w, h))
    return img_pil.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.Resampling.LANCZOS)


def _encode_overlay(img_pil, norm_mask):
    """Blends a normalized [0, 1] saliency mask onto img_pil and returns a data URL."""
    rgb = np.array(img_pil.convert("RGB"), dtype=np.float32)
    r = np.clip(norm_mask * 2.0 * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((1.0 - np.abs(norm_mask - 0.5) * 2.0) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((1.0 - norm_mask) * 255.0, 0, 255).astype(np.uint8)
    heatmap_rgb = np.stack([r, g, b], axis=-1).astype(np.float32)

    blended = np.clip(rgb * 0.45 + heatmap_rgb * 0.55, 0, 255).astype(np.uint8)
    out_im = Image.fromarray(blended)

    buf = io.BytesIO()
    out_im.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


def generate_attention_heatmap(img_pil):
    """Computes a high-contrast lesion saliency heatmap fallback."""
    disp_im = _resize_for_overlay(img_pil)
    rgb = np.array(disp_im.convert("RGB"), dtype=np.float32)
    gray = 0.2989 * rgb[:, :, 0] + 0.5870 * rgb[:, :, 1] + 0.1140 * rgb[:, :, 2]

    green_diff = rgb[:, :, 0] - rgb[:, :, 1]
    lesion_mask = np.clip(green_diff * 1.5 + (180.0 - gray) * 0.8, 0, 255)
    norm_mask = (lesion_mask - lesion_mask.min()) / (lesion_mask.max() - lesion_mask.min() + 1e-6)
    return _encode_overlay(disp_im, norm_mask)


def generate_cam_overlay(model, model_key, tensor, class_idx, img_pil):
    """Computes a Class Activation Map (CAM) overlay aligned to the CenterCrop(320) region."""
    try:
        with torch.inference_mode():
            if model_key == "convnext_tiny" and hasattr(model, "features"):
                feats = model.features(tensor)
                if isinstance(model.classifier, torch.nn.Sequential) and len(model.classifier) >= 3:
                    feats = model.classifier[0](feats)
                    weight = model.classifier[2].weight[class_idx]
                else:
                    weight = model.classifier[2].weight[class_idx]
            elif hasattr(model, "forward_features") and hasattr(model, "head") and hasattr(model.head, "fc"):
                feats = model.forward_features(tensor)
                weight = model.head.fc.weight[class_idx]
            else:
                return generate_attention_heatmap(img_pil)

            if feats.ndim != 4 or feats.shape[1] != weight.shape[0]:
                return generate_attention_heatmap(img_pil)

            cam = torch.einsum("c,chw->hw", weight, feats[0])
            cam = torch.relu(cam).float().cpu().numpy()
            if cam.max() - cam.min() < 1e-6:
                return generate_attention_heatmap(img_pil)
            cam_norm = (cam - cam.min()) / (cam.max() - cam.min() + 1e-6)

            disp_im = _resize_for_overlay(img_pil)
            dw, dh = disp_im.size
            if dw <= dh:
                rw, rh = RESIZE_SHORT, int(round(RESIZE_SHORT * dh / dw))
            else:
                rw, rh = int(round(RESIZE_SHORT * dw / dh)), RESIZE_SHORT
            left = int(round((rw - CROP_SIZE) / 2.0))
            top = int(round((rh - CROP_SIZE) / 2.0))
            x0 = max(0, int(round(left * dw / rw)))
            y0 = max(0, int(round(top * dh / rh)))
            x1 = min(dw, int(round((left + CROP_SIZE) * dw / rw)))
            y1 = min(dh, int(round((top + CROP_SIZE) * dh / rh)))

            crop_w = max(1, x1 - x0)
            crop_h = max(1, y1 - y0)
            cam_crop = Image.fromarray((cam_norm * 255.0).astype(np.uint8)).resize(
                (crop_w, crop_h), Image.Resampling.BILINEAR
            )
            full_mask = np.zeros((dh, dw), dtype=np.float32)
            full_mask[y0:y0 + crop_h, x0:x0 + crop_w] = np.asarray(cam_crop, dtype=np.float32) / 255.0
            return _encode_overlay(disp_im, full_mask)
    except Exception as exc:
        logger.debug(f"CAM generation fell back to saliency heatmap: {exc}")
        return generate_attention_heatmap(img_pil)


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class MHsoyHTTPHandler(SimpleHTTPRequestHandler):
    """HTTP request handler supporting web UI serving and prediction API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With, Accept")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if route in ("/api/status", "/health"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            status_data = {
                "server_active": True,
                "device": str(DEVICE),
                "loaded_models": list(MODELS.keys()),
            }
            self.wfile.write(json.dumps(status_data).encode("utf-8"))
            return
        super().do_GET()

    def do_POST(self):
        route = urlparse(self.path).path
        if route != "/api/predict":
            self.send_response(404)
            self.end_headers()
            return

        try:
            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length)
            req = json.loads(post_data.decode("utf-8"))

            image_data = req.get("image")
            model_key = req.get("arch") or req.get("model") or "convnext_tiny"

            if not image_data:
                raise ValueError("No image payload provided.")

            if "," in image_data:
                image_data = image_data.split(",", 1)[1]

            image_bytes = base64.b64decode(image_data)
            img_pil = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")

            if model_key not in MODELS and MODELS:
                model_key = list(MODELS.keys())[0]

            heatmap_data = None
            if model_key in MODELS:
                model_entry = MODELS[model_key]
                model = model_entry["model"]
                classes = model_entry["classes"]

                tensor = TRANSFORM(img_pil).unsqueeze(0).to(DEVICE)

                start_time = torch.cuda.Event(enable_timing=True) if DEVICE.type == "cuda" else None
                end_time = torch.cuda.Event(enable_timing=True) if DEVICE.type == "cuda" else None
                t0 = time.perf_counter()
                if start_time:
                    start_time.record()
                with torch.inference_mode():
                    logits = model(tensor)
                    probs = torch.softmax(logits, dim=1).squeeze(0).cpu().numpy()
                if end_time:
                    end_time.record()
                    torch.cuda.synchronize()
                    latency_ms = float(start_time.elapsed_time(end_time))
                else:
                    latency_ms = (time.perf_counter() - t0) * 1000.0

                top_idx = int(np.argmax(probs))
                pred_class = classes[top_idx]
                prob_dict = {classes[i]: float(probs[i]) for i in range(len(classes))}
                model_used = model_entry["name"]
                heatmap_data = generate_cam_overlay(model, model_key, tensor, top_idx, img_pil)
            else:
                pred_class = "frog_eye_leaf_spot"
                prob_dict = {
                    "frog_eye_leaf_spot": 0.88,
                    "septoria_brown_spot": 0.08,
                    "rust": 0.03,
                    "healthy": 0.01,
                }
                latency_ms = 0.0
                model_used = "Offline Fallback (No Checkpoints)"
                heatmap_data = generate_attention_heatmap(img_pil)

            probabilities_list = [
                {
                    "class": cls_key,
                    "label": DISEASE_METADATA.get(cls_key, {}).get("short", cls_key.replace("_", " ").title()),
                    "probability": round(prob_val * 100.0, 1),
                }
                for cls_key, prob_val in sorted(prob_dict.items(), key=lambda kv: kv[1], reverse=True)
            ]

            meta = DISEASE_METADATA.get(pred_class, {
                "name": pred_class.replace("_", " ").title(),
                "pathogen": "Identified condition",
                "severity": "Moderate",
                "symptoms": "Foliar disease manifestation.",
                "treatment": "Standard foliar agronomic intervention.",
                "prevention": "Field scouting and crop rotation.",
            })

            conf_ratio = float(prob_dict.get(pred_class, 0.95))
            response = {
                "success": True,
                "arch": model_key,
                "model_used": model_used,
                "predicted_class": pred_class,
                "display_name": meta["name"],
                "pathogen": meta["pathogen"],
                "severity": meta["severity"],
                "symptoms": meta["symptoms"],
                "treatment": meta["treatment"],
                "prevention": meta["prevention"],
                "confidence": conf_ratio,
                "confidence_percent": round(conf_ratio * 100.0, 2),
                "probabilities": probabilities_list,
                "probabilities_map": prob_dict,
                "latency_ms": round(latency_ms, 2),
                "device": str(DEVICE),
                "heatmap": heatmap_data,
                "heatmap_overlay": heatmap_data,
            }

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode("utf-8"))

        except Exception as exc:
            logger.error(f"Prediction error: {exc}")
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            err_resp = {"success": False, "error": str(exc)}
            self.wfile.write(json.dumps(err_resp).encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="MHsoy2 Disease Recognition Web Server")
    parser.add_argument("--port", type=int, default=PORT, help="Port to bind server.")
    parser.add_argument("--host", default=HOST, help="Host address.")
    args = parser.parse_args()

    load_models()
    server_address = (args.host, args.port)
    httpd = ThreadingHTTPServer(server_address, MHsoyHTTPHandler)

    logger.info(f"Recognition server running at http://localhost:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server stopped.")


if __name__ == "__main__":
    main()
