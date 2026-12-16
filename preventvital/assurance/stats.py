"""Small, dependency-free statistics used by the Phase 9B evaluation tools.

Only descriptive statistics with honest uncertainty: proportions with Wilson score intervals and latency
percentiles. Nothing here turns a measurement into a claim of clinical validity.
"""

from __future__ import annotations

import math

Z95 = 1.959963984540054  # two-sided 95 % normal quantile


def wilson(successes: int, n: int, z: float = Z95) -> dict:
    """Proportion with its Wilson score interval. n == 0 gives None values, never a made-up number."""
    if n <= 0:
        return {"k": successes, "n": n, "value": None, "ci95": None}
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"k": successes, "n": n, "value": round(p, 4),
            "ci95": [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]}


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def binary_metrics(pairs: list[tuple[bool, bool]]) -> dict:
    """pairs = [(expected_positive, predicted_positive)] -> sensitivity, specificity, FNR, FPR, PPV, NPV."""
    tp = sum(1 for e, p in pairs if e and p)
    fn = sum(1 for e, p in pairs if e and not p)
    tn = sum(1 for e, p in pairs if not e and not p)
    fp = sum(1 for e, p in pairs if not e and p)
    return {
        "counts": {"tp": tp, "fn": fn, "tn": tn, "fp": fp},
        "sensitivity": wilson(tp, tp + fn),
        "specificity": wilson(tn, tn + fp),
        "false_negative_rate": wilson(fn, tp + fn),
        "false_positive_rate": wilson(fp, tn + fp),
        "ppv": wilson(tp, tp + fp),
        "npv": wilson(tn, tn + fn),
    }


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa for two raters over the same items; None if undefined (no items or no variation)."""
    n = len(pairs)
    if n == 0:
        return None
    cats = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    po = sum(1 for a, b in pairs if a == b) / n
    pe = sum((sum(1 for a, _ in pairs if a == c) / n) * (sum(1 for _, b in pairs if b == c) / n) for c in cats)
    if pe >= 1.0:
        return None
    return round((po - pe) / (1 - pe), 4)
