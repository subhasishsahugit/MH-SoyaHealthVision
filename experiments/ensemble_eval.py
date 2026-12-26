"""Evaluate saved per-image predictions: singles, all ensembles, bootstrap CIs.

Usage:
    python ensemble_eval.py --root D:\\MHsoy2\\experiments\\long_runs\\uav4_e15 --tag uav
    python ensemble_eval.py --root D:\\MHsoy2\\runs --tag leaf4
"""

import argparse
import json
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import confusion_matrix, f1_score

ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]


def mcnemar_exact(a_correct, b_correct):
    b10 = int((a_correct & ~b_correct).sum())
    b01 = int((~a_correct & b_correct).sum())
    m = b10 + b01
    if m == 0:
        return b10, b01, 1.0
    k = min(b10, b01)
    p = min(1.0, 2.0 * sum(comb(m, i) for i in range(k + 1)) / 2**m)
    return b10, b01, p


def boot_ci(correct, n_boot=2000, seed=42):
    rng = np.random.default_rng(seed)
    n = len(correct)
    vals = [correct[rng.integers(0, n, n)].mean() for _ in range(n_boot)]
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tag", required=True, help="'uav' or 'leaf4' etc, used in filenames")
    ap.add_argument("--pattern", default="preds_{tag}_{arch}.npz",
                    help="filename template; use 'preds_{arch}.npz' for long-run folders")
    ap.add_argument("--published", type=float, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    root = Path(a.root)
    P, Y, classes = {}, None, None
    for arch in ARCHS:
        f = root / a.pattern.format(tag=a.tag, arch=arch)
        d = np.load(f, allow_pickle=True)
        P[arch] = d["p"]
        Y = d["y"]
        classes = [str(c) for c in d["classes"]]
    n = len(Y)

    rows = []
    for arch in ARCHS:
        pred = P[arch].argmax(1)
        rows.append({"name": arch, "accuracy": float((pred == Y).mean()),
                     "macro_f1": float(f1_score(Y, pred, average="macro"))})
    for k in (2, 3):
        for combo in combinations(ARCHS, k):
            pred = np.mean([P[c] for c in combo], axis=0).argmax(1)
            rows.append({"name": "+".join(c[:4] for c in combo),
                         "accuracy": float((pred == Y).mean()),
                         "macro_f1": float(f1_score(Y, pred, average="macro")),
                         "errors": int((pred != Y).sum())})

    print(f"n = {n} | classes = {classes}\n")
    for r in rows:
        print(f"  {r['name']:26} acc {100*r['accuracy']:7.3f}  "
              f"macroF1 {100*r['macro_f1']:7.3f}  "
              f"errors {int(round(n*(1-r['accuracy'])))}/{n}")

    best = max(rows, key=lambda r: r["accuracy"])
    print(f"\nbest by accuracy: {best['name']} at {100*best['accuracy']:.3f}%")

    pred = np.mean([P[c] for c in ARCHS], axis=0).argmax(1)
    correct = pred == Y
    lo, hi = boot_ci(correct)
    print(f"3-model ensemble 95% CI: {100*lo:.2f} - {100*hi:.2f}")

    result = {"n": n, "classes": classes, "rows": rows,
              "ensemble_ci": [lo, hi]}

    if a.published is not None:
        k = int(correct.sum())
        bt = binomtest(k, n, a.published / 100, alternative="greater")
        print(f"vs published {a.published:.2f}%: {100*(k/n - a.published/100):+.2f} pts, "
              f"exact binomial p = {bt.pvalue:.3f}")
        result["published"] = a.published
        result["p_vs_published"] = float(bt.pvalue)

    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
