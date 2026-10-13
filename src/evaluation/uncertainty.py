"""Paired, class-stratified account bootstrap of frozen validation scores."""
import numpy as np
import pandas as pd

from src.evaluation.metrics import ranking_metrics


def paired_bootstrap(y, score_sets, repeats=500, seed=42, k_values=(25, 50, 100), reference=None):
    """Conditional intervals: fixed models and class counts, IID account draws.

    Does not refit models or account for model selection, time/network dependence,
    or uncertainty in prevalence. Uses identical draws for paired differences.
    """
    y = np.asarray(y)
    if repeats < 2 or not score_sets:
        raise ValueError("Need at least two replicates and one model")
    for scores in score_sets.values():
        ranking_metrics(y, scores, k_values)
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    rng = np.random.default_rng(seed)
    rows = []
    for repeat in range(repeats):
        indices = np.concatenate([rng.choice(positive, len(positive), replace=True),
                                  rng.choice(negative, len(negative), replace=True)])
        for name, scores in score_sets.items():
            rows.append({"repeat": repeat, "variant": name,
                         **ranking_metrics(y[indices], np.asarray(scores)[indices], k_values)})
    draws = pd.DataFrame(rows)
    metric_names = [c for c in draws if c == "pr_auc_ap" or "_at_" in c]
    intervals = []
    for name, scores in score_sets.items():
        point = ranking_metrics(y, scores, k_values)
        group = draws[draws.variant == name]
        for metric in metric_names:
            intervals.append({"variant": name, "metric": metric, "estimate": point[metric],
                              "lower_95": group[metric].quantile(.025),
                              "upper_95": group[metric].quantile(.975)})
    differences = []
    if reference is not None:
        if reference not in score_sets:
            raise ValueError("Unknown reference model")
        base = draws[draws.variant == reference].set_index("repeat")
        for name in score_sets:
            if name == reference:
                continue
            other = draws[draws.variant == name].set_index("repeat")
            for metric in metric_names:
                delta = other[metric] - base[metric]
                differences.append({"variant": name, "reference": reference, "metric": metric,
                                    "estimate": ranking_metrics(y, score_sets[name], k_values)[metric]
                                                - ranking_metrics(y, score_sets[reference], k_values)[metric],
                                    "lower_95": delta.quantile(.025), "upper_95": delta.quantile(.975)})
    return draws, pd.DataFrame(intervals), pd.DataFrame(differences)
