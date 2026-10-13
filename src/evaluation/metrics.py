"""Rare-positive ranking metrics. PR-AUC here means average precision (AP)."""
import numpy as np
from sklearn.metrics import average_precision_score


def ranking_metrics(y, scores, k_values=(25, 50, 100)):
    """Expected top-K hits under uniform random ordering within score ties.

    This prevents label-sorted input rows from inflating tied-score rankings.
    K must not exceed the population. Hits may be fractional at a tied boundary.
    """
    y = np.asarray(y)
    scores = np.asarray(scores, dtype=float)
    if y.ndim != 1 or scores.shape != y.shape or not len(y):
        raise ValueError("Expected matching nonempty vectors")
    if not np.isin(y, [0, 1]).all() or not np.isfinite(scores).all():
        raise ValueError("Invalid labels or scores")
    positives = int(y.sum())
    if positives == 0 or positives == len(y):
        raise ValueError("Ranking evaluation requires both classes")
    order = np.argsort(-scores, kind="stable")
    prevalence = positives / len(y)
    result = {"pr_auc_ap": float(average_precision_score(y, scores)),
              "rows": len(y), "positives": positives, "prevalence": prevalence}
    for k in k_values:
        if isinstance(k, bool) or int(k) != k or not 1 <= k <= len(y):
            raise ValueError("K must be an integer between 1 and population size")
        k = int(k)
        boundary = scores[order[k - 1]]
        above = scores > boundary
        tied = scores == boundary
        hits = float(y[above].sum() + (k - above.sum()) * y[tied].mean())
        result.update({f"hits_at_{k}": hits, f"precision_at_{k}": hits / k,
                       f"recall_at_{k}": hits / positives,
                       f"lift_at_{k}": (hits / k) / prevalence})
    return result
