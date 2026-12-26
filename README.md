# Soybean Leaf Disease Classification — MH-SoyaHealthVision Benchmark (`MHsoy2`)

Unified workspace containing the raw and cached MH-SoyaHealthVision dataset, modular training and evaluation code (`src/`), frozen splits and audit metadata (`data/meta/`), trained checkpoints and run records (`runs/`, `experiments/`), publication manuscript and figure build pipeline (`paper/`), live diagnostic web application (`website/`), notebooks (`notebooks/`), and defense presentations.

Architectures benchmarked across ground foliar (`leaf6`, `leaf4`) and aerial canopy (`uav4`) tasks:
- **ConvNeXt-Tiny** (`27.82 M` parameters; `9.12` GFLOPs @ 320×320)
- **Swin-Tiny** (`27.52 M` parameters; `9.93` GFLOPs @ 320×320)
- **MobileViT-v2** (`4.39 M` parameters; `2.92` GFLOPs @ 320×320)

Tasks evaluated:
1. **Six-class foliar diagnosis (`leaf6`)**: `2,769` curated leaf images (`554` held-out test).
2. **Matched four-class foliar ablation (`leaf4`)**: `2,332` curated leaf images (`467` held-out test).
3. **Four-class UAV canopy diagnosis (`uav4`)**: `2,835` curated aerial frames (`567` held-out test).

Dataset DOI: [10.17632/hkbgh5s3b7.1](https://doi.org/10.17632/hkbgh5s3b7.1) (Mendeley Data, CC BY 4.0).

---

## 1. Environment Setup

```powershell
# Using the existing project environment or a new Python 3.10+ venv:
pip install -r requirements.txt
```

Verified hardware/software environment (`data/meta/environment.txt` / `runs/environment.txt`):
- Python 3.13 / PyTorch 2.14.1+cu130 / torchvision 0.29.1+cu130 / timm 1.0.30 / CUDA 13.0
- NVIDIA GeForce RTX 4050 Laptop GPU (6.0 GB VRAM)

---

## 2. Dataset Preparation & Leakage-Free Splits (`src/prepare_data.py`)

Audits raw images under `data/images/`, deduplicates byte-identical files (SHA-256), clusters near-duplicates via 64-bit dHash (Hamming <= 4), partitions via `StratifiedGroupKFold(n_splits=5, random_state=42)`, and builds the `352 px` JPEG resize cache under `data/cache/`:

```bash
python -m src.prepare_data --data-dir data/images --cache-dir data/cache --meta-dir data/meta
```

---

## 3. Model Training (`src/train.py`)

```bash
python -m src.train --task leaf6 --arch convnext_tiny --epochs 15 --seed 42
python -m src.train --task leaf4 --arch swin_t --epochs 15 --seed 42
python -m src.train --task uav4 --arch mobilevitv2_100 --epochs 15 --seed 42
```

Defaults read from `data/cache/` and `data/meta/` and write checkpoints, histories, predictions, and run JSONs to `runs/`.

---

## 4. Statistical Evaluation (`src/evaluate.py`)

Computes 6-class accuracy, macro-F1, 2,000-sample bootstrap 95% CIs, per-class F1, pairwise exact McNemar tests, 3-seed variance, 4-class ensemble & difficulty penalty, 4-class UAV binomial tests, and hardware summary from `runs/`:

```bash
python -m src.evaluate
```

---

## 5. Hardware Profiling (`src/profile_hardware.py`) & `run_clean_inference_bench.py`

Profiles isolated CPU `thop` FLOPs (`224×224` and `320×320`) and batch-1 CUDA event latencies (`FP32` / `FP16`) + peak VRAM under `torch.inference_mode()`:

```bash
python -m src.profile_hardware --device cuda --warmup 30 --iters 150
```

Results are stored at `runs/edge_cost_clean.csv`.

---

## 6. Publication Figures & Manuscript Build (`src/plot_figures.py` & `paper/build.ps1`)

Regenerate all 300-DPI PNG + vector PDF figures into `paper/figures/`:

```bash
python -m src.plot_figures
```

Rebuild manuscript numbers, tables, figures, diagrams, and `paper/main.pdf` via Tectonic:

```powershell
powershell -ExecutionPolicy Bypass -File .\paper\build.ps1
```

---

## 7. Interactive Web Diagnosis Studio (`website/server.py`)

Serves the web portal and runs live PyTorch inference (`leaf6` ConvNeXt-Tiny, `leaf6` MobileViT-v2, and `uav4` MobileViT-v2) with Class Activation Map (CAM) / lesion saliency overlays:

```bash
python website/server.py --port 8000
```

Open `http://localhost:8000` (or launch via `website/run_website.ps1` / `website/run_website.bat`).

---

## Repository Structure

```text
├── README.md
├── requirements.txt
├── Project_and_PPT_Master_Guide.md
├── benchmark_runner.py / run_clean_inference_bench.py
├── make_final_defense_ppt.py / MHsoy2_Final_Defense.pptx
├── make_minor_ppt_trimmed.py / minorPPt.pptx
├── ppt_figs/
├── src/
│   ├── __init__.py
│   ├── prepare_data.py
│   ├── models.py
│   ├── train.py
│   ├── evaluate.py
│   ├── profile_hardware.py
│   └── plot_figures.py
├── notebooks/
│   └── soybean_benchmark.ipynb
├── mh-soyahealthvis.ipynb
├── data/
│   ├── images/
│   ├── cache/
│   └── meta/                 # audit.csv, manifest.csv, splits.csv, environment.txt
├── runs/                     # checkpoints (.pt), predictions (.npz/.json), CSVs, report.json
├── experiments/              # long-epoch ablations & ensemble scripts
├── paper/
│   ├── main.tex / main.pdf
│   ├── build.ps1
│   ├── make_paper_numbers.py / make_paper_figures.py / generate_diagrams.py
│   ├── verify_refs.py / validate_pdf.py / scan_anti_ai.py
│   ├── figures/
│   └── tools/                # bundled tectonic.exe
└── website/
    ├── index.html / script.js / styles.css / server.py
    ├── run_website.bat / run_website.ps1
    └── assets/
```
