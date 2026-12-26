# MHsoy2 manuscript

This folder contains the consolidated manuscript for the six-class soybean leaf benchmark.
It is built **only** from artifacts under `D:\MHsoy2`; nothing in `D:\MH-SoyaHealthVision`
is read at build time and nothing there is modified.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The script regenerates the numbers, tables, figures, and diagrams from `..\runs` and
`..\data\meta`, compiles `main.pdf` with the portable Tectonic binary in `tools\`, and syncs
updated figures and manuscript PDF to `..\website\assets\` and `..\runs\figures\paper\`.

Requirements:

- Python with `numpy`, `pandas`, `matplotlib`, `Pillow`, `scikit-learn` (the project kernel
  `C:\Users\NITRO\ml-global-env` already has them).
- `tools\tectonic.exe` (Tectonic 0.17.0, bundled here). The first compile downloads the TeX
  bundle into `tools\tectonic-cache`; later builds work offline.

`main.tex` and `references.bib` are maintained directly here. Everything else
in this folder is regenerated: `numbers.tex`, `seed_numbers.tex`, `seed_table.tex`,
`class_table.tex`, `composition_table.tex`, `uav_table.tex`, and `figures\`.

## Contents

| Path | Purpose |
|---|---|
| `main.tex` | manuscript (elsarticle, 3p) |
| `references.bib` | bibliography |
| `make_paper_numbers.py` | writes every numeric macro and table from `runs\report.json` and the CSVs |
| `make_paper_figures.py` | writes all plot figures (`fig01`–`fig14`, PNG + PDF) into `figures\` |
| `generate_diagrams.py` | writes `fig_flow_clean`, `fig_arch_clean`, and `fig_app_ui` into `figures\` |
| `build.ps1` | full rebuild: numbers → figures → diagrams → PDF → website/runs sync |
| `main.pdf` | compiled manuscript (14 pages) |
| `figures\CAPTIONS.md` | suggested captions and placement for all figures |
| `tools\` | Tectonic binary and local package cache |

## Source of truth

All numbers come from the current `MHsoy2` run:

- `..\runs\report.json` — six/four-class results, seed variance
- `..\runs\benchmark_all.csv` — per-run metrics
- `..\runs\benchmark_uav4.csv` — 4-class UAV metrics
- `..\runs\leaf6_bootstrap_ci.csv` — bootstrap intervals
- `..\runs\mcnemar_leaf6.csv` — paired tests
- `..\runs\edge_cost_clean.csv` — parameters, 224/320 GFLOPs, clean `torch.inference_mode()` latency & peak VRAM
- `..\runs\per_class_leaf6_all_models.csv` — per-class F1
- `..\data\meta\splits.csv`, `..\data\meta\audit.csv` — composition and split order

The generator asserts the dataset totals (5,604 usable images from 5,624 raw) so a mismatched
run fails loudly instead of producing a plausible-looking paper.

## Headline results in this build

| Result | Value |
|---|---|
| Six-class macro-F1 (ConvNeXt-T / MobileViT-v2 / Swin-T) | 75.85 / 74.15 / 71.13 |
| Six-class accuracy (same order) | 77.62 / 75.81 / 71.84 |
| Four-class macro-F1 (ConvNeXt-T / Swin-T / MobileViT-v2) | 88.86 / 86.63 / 86.49 |
| Four-class accuracy, best | 86.94 (published reference 87.08, gap 0.14) |
| Cost of restoring the two dropped classes | 12.34–15.50 points (mean 13.61) |
| Three-seed mean macro-F1 (Cx / Mv / Sv) | 74.17 / 73.12 / 72.21 |
| McNemar Cx–Sv / Cx–Mv / Mv–Sv | p = 0.0010 / 0.2954 / 0.0298 |

Only ConvNeXt–Swin survives the Bonferroni threshold (0.0167). The seed ordering flips at
seed 44, where MobileViT-v2 is highest.

## Notes before submission

- `\author{}` is intentionally blank in `main.tex` for anonymized/review builds. Populate author details before final camera-ready submission.
- On the per-class table, ConvNeXt-T and MobileViT-v2 both round to 76.6 on rust; the table
  bolds both and the prose says "best or tied".
- On the four-class leaf run, ConvNeXt-T test macro-F1 (88.86) is above its validation macro-F1 (85.30). This is
  reported explicitly; the test fold was never used for checkpoint selection.
