"""Statistical evaluation of predictions: metrics, bootstrap CIs, McNemar tests, and ensemble baselines."""

import argparse
import json
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]
ARCH_LABELS = {
    "convnext_tiny": "ConvNeXt-Tiny",
    "swin_t": "Swin-T",
    "mobilevitv2_100": "MobileViT-v2",
}

PUBLISHED_FOUR_CLASS_LEAF = 87.08
PUBLISHED_UAV_HIGH = 99.30
PUBLISHED_UAV_LOW = 99.15


def mcnemar_exact(a_correct, b_correct):
    """Computes exact two-sided binomial p-value on discordant pairs between two classifiers."""
    b10 = int((a_correct & ~b_correct).sum())
    b01 = int((~a_correct & b_correct).sum())
    m = b10 + b01
    if m == 0:
        return b10, b01, 1.0
    k = min(b10, b01)
    p = min(1.0, 2.0 * sum(comb(m, i) for i in range(k + 1)) / (2**m))
    return b10, b01, p


def bootstrap_macro_f1(y, pred, n_boot=2000, seed=42):
    """Computes 2,000-sample percentile bootstrap 95% confidence interval on macro-averaged F1."""
    rng = np.random.default_rng(seed)
    n = len(y)
    idx = np.arange(n)
    vals = []
    for _ in range(n_boot):
        s = rng.choice(idx, n, replace=True)
        if np.unique(y[s]).size < 2:
            continue
        vals.append(f1_score(y[s], pred[s], average="macro", zero_division=0))
    a = np.asarray(vals)
    lo = float(np.percentile(a, 2.5))
    hi = float(np.percentile(a, 97.5))
    return lo, hi


def bootstrap_accuracy(correct_mask, n_boot=2000, seed=42):
    """Computes a 95% bootstrap confidence interval on accuracy."""
    rng = np.random.default_rng(seed)
    n = len(correct_mask)
    bootstrap_means = [correct_mask[rng.integers(0, n, n)].mean() for _ in range(n_boot)]
    lo = float(np.percentile(bootstrap_means, 2.5))
    hi = float(np.percentile(bootstrap_means, 97.5))
    return lo, hi


def evaluate_benchmark(results_dir):
    """Executes full evaluation on saved per-sample prediction arrays."""
    results_dir = Path(results_dir)
    pred_dir = results_dir / "predictions"
    if not (pred_dir / "preds_leaf6_convnext_tiny.npz").exists():
        pred_dir = results_dir

    print("--------------------------------------------------------------------------------")
    print("1. SIX-CLASS LEAF PATHOLOGY BENCHMARK (HELD-OUT TEST SET, N=554)")
    print("--------------------------------------------------------------------------------")

    leaf6_probs = {}
    leaf6_targets = None
    leaf6_classes = None

    for arch in ARCHS:
        fpath = pred_dir / f"preds_leaf6_{arch}.npz"
        if not fpath.exists():
            print(f"Prediction file not found: {fpath}")
            return
        data = np.load(fpath, allow_pickle=True)
        leaf6_probs[arch] = data["p"]
        leaf6_targets = data["y"]
        leaf6_classes = [str(c) for c in data["classes"]]

    n_test_leaf6 = len(leaf6_targets)
    leaf6_correct = {}
    leaf6_metrics = []

    for arch in ARCHS:
        probs = leaf6_probs[arch]
        preds = probs.argmax(axis=1)
        acc = (preds == leaf6_targets).mean()
        macro_f1 = f1_score(leaf6_targets, preds, average="macro", zero_division=0)
        correct = preds == leaf6_targets
        leaf6_correct[arch] = correct

        f1_ci_lo, f1_ci_hi = bootstrap_macro_f1(leaf6_targets, preds, n_boot=2000, seed=42)
        acc_ci_lo, acc_ci_hi = bootstrap_accuracy(correct, n_boot=2000, seed=42)

        leaf6_metrics.append({
            "arch": ARCH_LABELS[arch],
            "accuracy": f"{acc * 100:.2f}%",
            "acc_ci_95": f"[{acc_ci_lo * 100:.2f}%, {acc_ci_hi * 100:.2f}%]",
            "macro_f1": f"{macro_f1 * 100:.2f}%",
            "macro_f1_ci_95": f"[{f1_ci_lo * 100:.2f}%, {f1_ci_hi * 100:.2f}%]",
            "errors": f"{(~correct).sum()}/{n_test_leaf6}",
        })

    df_leaf6 = pd.DataFrame(leaf6_metrics)
    print(df_leaf6.to_string(index=False))
    print()

    # Per-Class F1 Table
    print("Per-Class F1 Scores (6-Class Leaf):")
    per_class_rows = []
    for arch in ARCHS:
        preds = leaf6_probs[arch].argmax(axis=1)
        per_f1 = f1_score(leaf6_targets, preds, average=None, zero_division=0)
        row = {"Architecture": ARCH_LABELS[arch]}
        for cls_name, f1_val in zip(leaf6_classes, per_f1):
            row[cls_name] = f"{f1_val * 100:.2f}%"
        per_class_rows.append(row)
    df_per_class = pd.DataFrame(per_class_rows)
    print(df_per_class.to_string(index=False))
    print()

    # McNemar Exact Tests
    print("Pairwise McNemar Exact Hypothesis Tests (6-Class Leaf):")
    pairs = [
        ("convnext_tiny", "swin_t"),
        ("convnext_tiny", "mobilevitv2_100"),
        ("mobilevitv2_100", "swin_t"),
    ]
    mcnemar_rows = []
    for a, b in pairs:
        b10, b01, p_val = mcnemar_exact(leaf6_correct[a], leaf6_correct[b])
        mcnemar_rows.append({
            "Comparison": f"{ARCH_LABELS[a]} vs {ARCH_LABELS[b]}",
            f"Only {ARCH_LABELS[a]} Correct": b10,
            f"Only {ARCH_LABELS[b]} Correct": b01,
            "Exact p-value": f"{p_val:.4f}",
            "Significance": "p < 0.05" if p_val < 0.05 else "Not significant",
        })
    df_mcnemar = pd.DataFrame(mcnemar_rows)
    print(df_mcnemar.to_string(index=False))
    print()

    # 3-Seed Variance on 6-Class Space
    print("Three-Seed Variance on 6-Class Leaf Task (Seeds 42, 43, 44):")
    seed_rows = []
    for arch in ARCHS:
        accs, f1s = [], []
        for s in [42, 43, 44]:
            sp = pred_dir / f"preds_leaf6_s{s}_{arch}.npz"
            if sp.exists():
                sd = np.load(sp, allow_pickle=True)
                sp_pred = sd["p"].argmax(axis=1)
                accs.append((sp_pred == sd["y"]).mean() * 100)
                f1s.append(f1_score(sd["y"], sp_pred, average="macro", zero_division=0) * 100)
            elif s == 42:
                # Primary run corresponds to seed 42
                acc_val = float(df_leaf6.loc[df_leaf6["arch"] == ARCH_LABELS[arch], "accuracy"].values[0].replace("%", ""))
                f1_val = float(df_leaf6.loc[df_leaf6["arch"] == ARCH_LABELS[arch], "macro_f1"].values[0].replace("%", ""))
                accs.append(acc_val)
                f1s.append(f1_val)

        if accs:
            seed_rows.append({
                "Architecture": ARCH_LABELS[arch],
                "Mean Macro-F1": f"{np.mean(f1s):.2f}%",
                "Sample SD": f"±{np.std(f1s, ddof=1):.2f}%",
                "Min-Max Range": f"{np.min(f1s):.2f}% – {np.max(f1s):.2f}%",
                "Mean Acc": f"{np.mean(accs):.2f}%",
            })
    if seed_rows:
        print(pd.DataFrame(seed_rows).to_string(index=False))
        print()

    print("--------------------------------------------------------------------------------")
    print("2. FOUR-CLASS LEAF PATHOLOGY BENCHMARK & ENSEMBLE (N=467)")
    print("--------------------------------------------------------------------------------")

    leaf4_probs = {}
    leaf4_targets = None
    leaf4_metrics = []

    for arch in ARCHS:
        fpath = pred_dir / f"preds_leaf4_{arch}.npz"
        if fpath.exists():
            data = np.load(fpath, allow_pickle=True)
            leaf4_probs[arch] = data["p"]
            leaf4_targets = data["y"]
            preds = data["p"].argmax(axis=1)
            acc = (preds == data["y"]).mean() * 100
            f1 = f1_score(data["y"], preds, average="macro", zero_division=0) * 100
            leaf4_metrics.append({
                "Architecture": ARCH_LABELS[arch],
                "Accuracy": f"{acc:.2f}%",
                "Macro-F1": f"{f1:.2f}%",
                "Errors": f"{(preds != data['y']).sum()}/{len(data['y'])}",
            })

    if leaf4_metrics:
        print(pd.DataFrame(leaf4_metrics).to_string(index=False))

    # 3-Model Probability Average Ensemble on 4-Class Leaf
    if len(leaf4_probs) == 3:
        avg_probs = np.mean([leaf4_probs[a] for a in ARCHS], axis=0)
        ens_preds = avg_probs.argmax(axis=1)
        ens_acc = (ens_preds == leaf4_targets).mean() * 100
        ens_f1 = f1_score(leaf4_targets, ens_preds, average="macro", zero_division=0) * 100
        ens_errors = int((ens_preds != leaf4_targets).sum())
        n_four = len(leaf4_targets)

        # Exact binomial test against published reference (87.08%)
        k_correct = int((ens_preds == leaf4_targets).sum())
        bt = binomtest(k_correct, n_four, PUBLISHED_FOUR_CLASS_LEAF / 100.0, alternative="greater")

        print(f"\n3-Model Probability Average Ensemble (4-Class Leaf):")
        print(f"  Accuracy:         {ens_acc:.2f}% ({k_correct}/{n_four} correct, {ens_errors} errors)")
        print(f"  Macro-F1:         {ens_f1:.2f}%")
        print(f"  Published Baseline: {PUBLISHED_FOUR_CLASS_LEAF:.2f}% (Mohanty et al.)")
        print(f"  Lead over Baseline: {ens_acc - PUBLISHED_FOUR_CLASS_LEAF:+.2f} percentage points")
        print(f"  Exact Binomial p:   {bt.pvalue:.4f} (Null hypothesis: accuracy <= 87.08%)")

        # Full-Space Diagnostic Difficulty Penalty
        print("\nFull-Space Diagnostic Penalty (Macro-F1 Reduction 4-Class -> 6-Class):")
        for arch in ARCHS:
            f1_4 = float(pd.DataFrame(leaf4_metrics).loc[pd.DataFrame(leaf4_metrics)["Architecture"] == ARCH_LABELS[arch], "Macro-F1"].values[0].replace("%", ""))
            f1_6 = float(df_leaf6.loc[df_leaf6["arch"] == ARCH_LABELS[arch], "macro_f1"].values[0].replace("%", ""))
            penalty = f1_4 - f1_6
            print(f"  {ARCH_LABELS[arch]:<15s}: {f1_4:.2f}% - {f1_6:.2f}% = {penalty:5.2f} points")
    print()

    print("--------------------------------------------------------------------------------")
    print("3. FOUR-CLASS UAV CANOPY PATHOLOGY BENCHMARK (N=567)")
    print("--------------------------------------------------------------------------------")

    uav_probs = {}
    uav_targets = None
    uav_metrics = []

    for arch in ARCHS:
        fpath = pred_dir / f"preds_uav4_{arch}.npz"
        if fpath.exists():
            data = np.load(fpath, allow_pickle=True)
            uav_probs[arch] = data["p"]
            uav_targets = data["y"]
            preds = data["p"].argmax(axis=1)
            acc = (preds == data["y"]).mean() * 100
            f1 = f1_score(data["y"], preds, average="macro", zero_division=0) * 100
            n_uav = len(data["y"])
            errors = (preds != data["y"]).sum()
            uav_metrics.append({
                "Architecture": ARCH_LABELS[arch],
                "Accuracy": f"{acc:.2f}%",
                "Macro-F1": f"{f1:.2f}%",
                "Errors": f"{errors}/{n_uav}",
            })

    if uav_metrics:
        print(pd.DataFrame(uav_metrics).to_string(index=False))

    if "mobilevitv2_100" in uav_probs:
        mv_preds = uav_probs["mobilevitv2_100"].argmax(axis=1)
        mv_correct = int((mv_preds == uav_targets).sum())
        n_uav = len(uav_targets)
        mv_acc = (mv_correct / n_uav) * 100

        bt_high = binomtest(mv_correct, n_uav, PUBLISHED_UAV_HIGH / 100.0, alternative="greater")
        bt_low = binomtest(mv_correct, n_uav, PUBLISHED_UAV_LOW / 100.0, alternative="greater")

        print(f"\nMobileViT-v2 UAV Performance Analysis:")
        print(f"  Accuracy:                 {mv_acc:.2f}% ({mv_correct}/{n_uav} correct, only {n_uav - mv_correct} errors)")
        print(f"  vs SPGT-ConvTransformer:  {PUBLISHED_UAV_HIGH:.2f}% ({mv_acc - PUBLISHED_UAV_HIGH:+.2f} pts), exact binomial p = {bt_high.pvalue:.4f}")
        print(f"  vs ResNet-50:             {PUBLISHED_UAV_LOW:.2f}% ({mv_acc - PUBLISHED_UAV_LOW:+.2f} pts), exact binomial p = {bt_low.pvalue:.4f}")

    for hw_name in ("edge_cost_clean.csv", "hardware_profile.csv"):
        hw_path = results_dir / hw_name
        if hw_path.exists():
            print("\n--------------------------------------------------------------------------------")
            print(f"4. NATIVE 320x320 HARDWARE PROFILING ({hw_name})")
            print("--------------------------------------------------------------------------------")
            print(pd.read_csv(hw_path).to_string(index=False))
            break

    print("--------------------------------------------------------------------------------")
    print("Evaluation routine complete.")


def parse_args():
    default_results = ROOT / "runs" if (ROOT / "runs").exists() else ROOT / "results"
    parser = argparse.ArgumentParser(description="Evaluate benchmark predictions and print statistical numbers.")
    parser.add_argument(
        "--results-dir",
        default=str(default_results),
        help="Path to results/runs directory containing predictions.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    evaluate_benchmark(results_dir=args.results_dir)
