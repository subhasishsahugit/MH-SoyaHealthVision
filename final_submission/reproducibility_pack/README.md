# MH-SoyaHealthVision Forensic & Leakage-Aware Benchmark Reproducibility Pack

Environment: Python 3.13.17 | PyTorch 2.14.1+cu130 | torchvision 0.29.1+cu130 | timm 1.0.30 | onnxruntime 1.31.0 | NVIDIA RTX 4050

Contents:
- `environment.txt`: Exact runtime versions.
- `splits_all_protocols.csv`: Deterministic 5-fold Group, Random, and 0.00%-overlap Session-Blocked splits.
- `leaf_full_exif_census.csv`: 100.0% EXIF camera & firmware census across all 2,769 curated leaf images.
- `oof_2769_label_noise_candidates.csv`: Ranked Confident Learning label-noise candidates (N=2,769 OOF).
- `cv_core_all_runs.csv` & `cv_session_all_runs.csv`: Full 90-run (5-fold x 3-seed x 3 models x 2 protocols) metrics.
- `cv_hnsr_5fold.csv` & `cv_residual_hnsr_5fold.csv`: 5-fold Hard-HNSR and Calibrated Residual-HNSR results.
- `wave2_partD_baselines.csv`, `shortcut_stress_full_metrics.csv`, `wave3b_part2_shortcut_removal.csv`, `efficiency_verified.csv`, `gradcam_deletion_auc.csv`.
