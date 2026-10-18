"""Tie-neutral Top-K composition and paired validation-account uncertainty."""
import numpy as np
import pandas as pd

from src.evaluation.metrics import ranking_metrics


def sparse_ranking_metrics(y, scores, sparse, k_values=(25, 50, 100)):
    """Expected counts under uniform ordering within boundary-score ties."""
    y, scores, sparse = np.asarray(y), np.asarray(scores), np.asarray(sparse, dtype=bool)
    result = ranking_metrics(y, scores, k_values)
    if sparse.shape != y.shape:
        raise ValueError("Sparse mask must match labels")
    groups = {"sparse_false_positives": sparse & (y == 0),
              "sparse_true_positives": sparse & (y == 1),
              "nonsparse_false_positives": ~sparse & (y == 0)}
    for k in k_values:
        boundary = np.partition(scores, len(scores) - k)[len(scores) - k]
        above, tied = scores > boundary, scores == boundary
        slots = k - int(above.sum())
        result[f"false_positives_at_{k}"] = k - result[f"hits_at_{k}"]
        for name, mask in groups.items():
            result[f"{name}_at_{k}"] = float(mask[above].sum() + slots * mask[tied].mean())
    return result


def paired_sparse_bootstrap(y, score_sets, sparse, repeats=500, seed=42,
                            k_values=(25, 50, 100), reference="smote_2250"):
    """Fixed class counts and paired IID account draws; models are not refitted.

    Excludes training, model selection and graph/time dependence uncertainty.
    """
    if reference not in score_sets or repeats < 2:
        raise ValueError("Need a reference arm and at least two draws")
    y, sparse = np.asarray(y), np.asarray(sparse, dtype=bool)
    points = {name: sparse_ranking_metrics(y, s, sparse, k_values)
              for name, s in score_sets.items()}
    positive, negative = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    rng = np.random.default_rng(seed)
    records = []
    for repeat in range(repeats):
        idx = np.concatenate([rng.choice(positive, len(positive), replace=True),
                              rng.choice(negative, len(negative), replace=True)])
        for arm, scores in score_sets.items():
            records.append({"repeat": repeat, "arm": arm,
                            **sparse_ranking_metrics(y[idx], np.asarray(scores)[idx], sparse[idx], k_values)})
    draws = pd.DataFrame(records)
    metrics = [key for key in points[reference] if key == "pr_auc_ap" or "_at_" in key]
    base = draws[draws.arm == reference].set_index("repeat")
    intervals, differences = [], []
    for arm in score_sets:
        group = draws[draws.arm == arm].set_index("repeat")
        for metric in metrics:
            intervals.append({"arm": arm, "metric": metric, "estimate": points[arm][metric],
                              "lower_95": group[metric].quantile(.025),
                              "upper_95": group[metric].quantile(.975)})
            if arm != reference:
                delta = group[metric] - base[metric]
                differences.append({"arm": arm, "reference": reference, "metric": metric,
                                    "estimate": points[arm][metric] - points[reference][metric],
                                    "lower_95": delta.quantile(.025), "upper_95": delta.quantile(.975)})
    return draws, pd.DataFrame(intervals), pd.DataFrame(differences)
