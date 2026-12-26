# Point-by-Point Response to Reviewer

## Critique 1 (5-Diseased Primary Framing, Narrowed Scope & Abstract <= 245 Words)
Reframed the paper explicitly as a data-centric audit and empirical benchmark study with 3 crisp RQs, 4 contributions, and a 236-word Abstract. Promoted 5-Diseased-Only Macro-F1 (66.54%–67.75% under date-blocked CV) as the primary honest disease metric across Abstract, Section 5.2, Table 5, Discussion, and Conclusion.

## Critique 2 (Capture-Date-Blocked Reframing, Holm Multiplicity & Low-Power Honesty)
Renamed 'session-blocked' to 'date-blocked (capture-date grouped)' noting 53.56% per-date purity and lack of GPS/plot IDs. Added Holm step-down adjusted p-values for all 9 Group-vs-Date OOF McNemar tests (only ConvNeXt Seed 42 survives at p_holm = 0.0068) and replaced 'statistically indistinguishable' with power-aware statistical wording.

## Critique 3 (Flat 448x448 Resolution Control & Resolution-Controlled HNSR Claims)
Trained a new flat 448x448 six-class ConvNeXt-Tiny control on Fold 0 (75.99% Acc, 74.51% Macro-F1, p = 0.349 vs. 320px), confirming Residual-HNSR gains (+3.33 pp over flat 448px) arise from specialist decomposition rather than resolution alone. Unified both Val-NLL and Val-F1 Residual-HNSR rows in Table 9, highlighting Septoria -1.16 pp, p = 0.124, and Seed-42 group-split scope.

## Critique 4 (Table 6 Post-hoc ConvNeXt-V2 Separation & Holm Adjustment)
Moved ConvNeXt-V2 (lr = 1e-4) below a Table 6 divider as a post-hoc diagnostic sensitivity check, reported Holm-adjusted p-values for all 8 pre-specified Table-6 comparisons, and removed the invalid p = 0.46 comparison against Mohanty et al. (87.08%).

## Critique 5 (Central-Region Masking Honesty, Grad-CAM Bootstrap CIs & External Scope)
Renamed 'leaf-only'/'background-only' to 'central-region (background-masked)' and 'peripheral-border (central-region masked)' noting the 83%–92% central-ellipse fallback next to Table 7. Added 2,000-resample 95% bootstrap CIs to Grad-CAM Deletion AUC gaps (Figure 10 & Section 5.6), defined MapF1 in Table 8, and noted external scope limitations.

## Critique 6 (x86 CPU ONNX Caveats & Exact MiB Consistency)
Reframed Section 5.7 and Table 10 explicitly as x86 CPU and RTX 4050 profiling caveats (distinct from direct phone measurements) and standardized exact MiB sizes (16.86 MiB exported FP32 ONNX; 16.84 MiB Android asset; 4.58 MiB INT8).

## Critique 7 (Zero Uncited References, Ref [26] Fix, Both-Dropped Duplicate Check & Restrained Tone)
Cited all 61/61 references in-text (0 uncited), fixed Ref [26] publisher details, added the N = 2,756 both-copies-dropped duplicate sensitivity check (+0.17 to +0.26 pp delta), attributed the 3.8M ha figure to Shinde & Attar [1], and eliminated all promotional/overclaiming language.
