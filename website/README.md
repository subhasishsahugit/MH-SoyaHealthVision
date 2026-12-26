# MHsoy2 Live Disease Recognition & Benchmark Web Portal

A comprehensive, responsive, and accessible AI web application and research portal for the **MHsoy2** benchmark study:
*Soybean Leaf Disease Classification*.

## Core Capabilities

- **Live Disease Recognition on Image Upload:** Upload any soybean leaf image (or snap a live photo using your phone or laptop camera) to immediately diagnose the foliar pathology using our trained PyTorch neural networks!
- **AI Attention & Lesion Heatmaps:** Integrated Class Activation Mapping (CAM) highlights the exact necrotic spots and foliar lesions that triggered the diagnosis.
- **Actionable Agronomic Guidance:** Instant chemical treatment recommendations with active ingredients (e.g. Azoxystrobin, Difenoconazole, Pyraclostrobin, Chlorantraniliprole), application timing, and IPM economic thresholds.
- **Multiple Model Architectures:** Switch on the fly between:
  - **ConvNeXt-Tiny:** Top 6-class accuracy (77.62% Acc, 75.85% Macro-F1).
  - **MobileViT-v2:** Lightweight mobile transformer (4.39M params, 75.81% Acc).
  - **UAV Aerial Model:** Drone canopy monitoring (99.47% Acc, only 3 errors across 567 test images).
- **Interactive Benchmark Leaderboard:** Sortable, responsive data tables covering 6-class leaf, 4-class leaf (vs published reference), 4-class UAV, and 3-seed variance.
- **Interactive Confusion Matrix:** Toggle between normalized recall percentages and raw image counts across models with interactive hover tooltips.
- **Executive Presentation Deck Viewer:** Interactive slide browser showcasing all 12 verified defense slides from `MHsoy2_Final_Defense.pptx` with keyboard navigation and fullscreen dialog lightbox.
- **Manuscript & Citation:** Direct link to the 14-page manuscript PDF and 1-click BibTeX citation copying.

## Folder Structure

```
D:\MHsoy2\website\
├── index.html                  # Main web application entry point
├── styles.css                  # Modern CSS with dark/light theme, glassmorphism & container queries
├── script.js                   # Interactive logic (live API client, sorting, matrix, camera, lightbox)
├── server.py                   # Live PyTorch recognition & HTTP backend server (CUDA/CPU)
├── run_website.bat             # One-click Windows batch launcher
├── run_website.ps1             # One-click PowerShell launcher
├── README.md                   # Documentation file
└── assets\
    ├── figures\                # All 17 synced publication & diagram figures (fig01–fig14, fig_flow_clean, fig_arch_clean, fig_app_ui)
    ├── slides\                 # 12 slide preview images exported from MHsoy2_Final_Defense.pptx
    ├── samples\                # Curated leaf and UAV sample images for instant testing
    └── pdf\
        └── MHsoy2_manuscript.pdf # Full 14-page manuscript PDF
```

## How to Run the Website

### Option 1: Live Recognition Mode (Recommended - GPU/CPU Accelerated)
To run with live PyTorch neural network inference and Grad-CAM lesion heatmaps:
1. Double-click `run_website.bat` (or run in PowerShell: `.\run_website.ps1`), or run:
   ```powershell
   cd D:\MHsoy2\website
   & "C:\Users\NITRO\ml-global-env\Scripts\python.exe" server.py
   ```
2. Open your browser at: **`http://localhost:8000`**
3. Upload any crop leaf photo or take a photo with your camera to see instant predictions, attention heatmaps, and field treatment advice!

### Option 2: Direct Static Browser Mode (No Server Required)
If you just want to view the research benchmark without starting Python:
- Double-click `index.html` to open it directly in Chrome, Edge, or Firefox.
- In this mode, the website automatically operates in calibrated client-side mode with all 12 slides, sortable tables, and confusion matrices available.

## API Endpoints

- `GET /health` or `GET /api/status`: Returns server health, hardware accelerator (`cuda` or `cpu`), and loaded model backbones.
- `POST /api/predict`:
  - Request body: `{ "image": "<base64_data_url>", "arch": "convnext_tiny" | "mobilevitv2_100" | "uav4" }`
  - Response: Predicted disease, confidence score, full softmax distribution, lesion activation heatmap (base64 JPEG overlay), severity rating, and recommended fungicides.
