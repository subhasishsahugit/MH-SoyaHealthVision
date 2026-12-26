# Figure list and suggested captions

All figures are in this folder as 300 dpi PNG (Word / Google Docs) and vector PDF (LaTeX).
Generated from the saved runs in `runs/`; no figure uses a different run from the reported tables.

**fig01_dataset_composition** — (a) Class distribution of the ground-level leaf subset and (b) the
UAV subset of MH-SoyaHealthVision after exact SHA-256 duplicate removal. Bars show the curated counts
(2,769 leaf and 2,835 UAV); red dashes mark the raw counts reported in Shinde & Attar (2025). The
frog-eye leaf class is 53 images short of the published figure (2,782 raw vs 2,835 reported), and
SHA-256 deduplication removes 13 leaf and 7 UAV exact clones.

**fig02_split_composition** — Train/validation/test composition of the 6-class leaf subset after
exact-duplicate removal and near-duplicate clustering. Whole duplicate clusters are assigned to a
single fold, so no burst frame appears in more than one split. Checkpoint selection uses the
validation fold; every reported score is from the held-out test fold.

**fig03_six_class_performance** — Accuracy and macro-F1 of the three architectures on the 6-class
leaf task. Whiskers are 95% bootstrap confidence intervals (2,000 resamples) for macro-F1. The
intervals overlap, so the results support an ordering rather than a decisive ranking.

**fig04_confusion_six_class** — Confusion matrices on the held-out test fold (n = 554).
**fig05_confusion_six_class_normalised** — The same matrices row-normalised, i.e. per-class recall.
The dominant confusion is between the three necrotic-spot classes (rust, septoria, frog eye).

**fig06_per_class_f1** — Per-class F1 for all three architectures. ConvNeXt-T is best or tied on
five classes (healthy, mosaic, rust, septoria and pest); MobileViT-v2 is nominally best only on frog
eye, by 0.3 points; Swin-T wins none.

**fig07_six_vs_four** — Macro-F1 for the same models on the 4-class and 6-class leaf tasks.
The drop is 12.3–15.5 points (mean 13.6), the measured cost of retaining septoria brown spot and
frog eye leaf spot.

**fig08_four_class_vs_published** — 4-class leaf accuracy for the three single models and for the
probability-average ensemble, against the 87.08% reported by Mohanty et al. (2026). This is the only
like-for-like leaf comparison in the paper; the present split is cluster-grouped rather than random,
which is stricter.

**fig09_edge_cost** — Parameter counts and 224×224 GFLOPs descriptors for the three architectures (superseded for native 320×320 profiling by fig14_resource_320).

**fig14_resource_320** — Batch-1 complexity and RTX 4050 inference latency at native 320×320 resolution under `torch.inference_mode()` (FP32 vs FP16).

**fig10_training_curves** — Validation macro-F1 per epoch for the 6-class (a) and 4-class (b) runs.
The best validation epoch is the checkpoint that is then evaluated on the test fold.

**fig11_mcnemar** — Discordant test images for each model pair, with exact McNemar p-values.
ConvNeXt-T vs Swin-T (p = 0.0010) and MobileViT-v2 vs Swin-T (p = 0.0298) reach p < 0.05; only the
former survives the Bonferroni threshold of 0.0167.

**fig12_error_gallery** — The nine most confident errors of the best 6-class model. All nine involve
pest attack, rust or septoria; five pest images are predicted as mosaic, which is consistent with
fig04/fig05 and points at ambiguity between feeding damage, mottling and necrotic lesions rather
than at optimisation failure.

**fig13_class_examples** — Three training images per class. Useful as an early figure; the
similarity between rust, septoria and frog-eye lesions is the reason the 6-class task is hard.

**fig_flow_clean** — Five-stage experimental workflow diagram from raw archive verification and SHA-256/dHash deduplication through RTX 4050 inference profiling.

**fig_arch_clean** — Comparative architecture diagram showing dual-modality 320×320 inputs, ConvNeXt-Tiny, Swin-Tiny, and MobileViT-v2 streams, and task output heads.

**fig_app_ui** — Prototype web interface screens displaying (a) class probabilities and (b) lesion attention overlay.

## Suggested placement

| paper figure | file |
|---|---|
| Fig. 1 example images per class | fig13_class_examples |
| Fig. 2 dataset and class balance | fig01_dataset_composition |
| Fig. 3 split composition | fig02_split_composition |
| Fig. 4 pipeline workflow | fig_flow_clean |
| Fig. 5 model architecture | fig_arch_clean |
| Fig. 6 6-class accuracy / macro-F1 with CI | fig03_six_class_performance |
| Fig. 7 confusion matrices (counts) | fig04_confusion_six_class |
| Fig. 8 confusion matrices (normalised) | fig05_confusion_six_class_normalised |
| Fig. 9 per-class F1 | fig06_per_class_f1 |
| Fig. 10 McNemar | fig11_mcnemar |
| Fig. 11 training curves | fig10_training_curves |
| Fig. 12 4-class vs 6-class | fig07_six_vs_four |
| Fig. 13 vs published 87.08% | fig08_four_class_vs_published |
| Fig. 14 RTX 4050 resource profiling (320×320) | fig14_resource_320 |
| Fig. 15 error gallery | fig12_error_gallery |
| Fig. 16 prototype web interface | fig_app_ui |

Note on fig10: in the 4-class run the ConvNeXt-T test macro-F1 (88.86) is higher than its validation
score (85.30), which is unusual. The checkpoint was still selected on validation only, so the test
fold did not influence model selection; both numbers are reported for transparency.
