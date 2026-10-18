"""E0 (random) and E1 (one transparent rule) validation baselines.

No model is fitted. E1 ranks every validation account by one existing feature,
higher value = review first. The primary rule is fixed before any result is seen
(PLAN section 7, CLAUDE.md open decision): ``unique_all_counterparties``. The
label-adjacent ``forwarded_within_24h`` is reported only as a flagged reference.
Only the validation table is read; test is never loaded.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.evaluation.metrics import ranking_metrics

PRIMARY_RULE = "unique_all_counterparties"
REFERENCE_RULE = "forwarded_within_24h"  # rule-adjacent to the label definition
K_VALUES = (25, 50, 100)


def random_baseline(y, repeats=1000, seed=0, k_values=K_VALUES):
    """E0: metrics of uniformly random scores, averaged over repeated draws."""
    y = np.asarray(y)
    rng = np.random.default_rng(seed)
    runs = [ranking_metrics(y, rng.random(len(y)), k_values) for _ in range(repeats)]
    frame = pd.DataFrame(runs)
    mean = frame.mean().to_dict()
    mean["ap_sd"] = float(frame["pr_auc_ap"].std())
    return mean


def rule_baseline(table, feature, k_values=K_VALUES):
    """E1: rank by one feature, higher = review first. Missing values rank last."""
    scores = pd.to_numeric(table[feature], errors="raise")
    scores = scores.fillna(scores.min() - 1 if scores.notna().any() else 0.0)
    result = ranking_metrics(table["label"].to_numpy(), scores.to_numpy(), k_values)
    result["missing_scores"] = int(table[feature].isna().sum())
    result["distinct_scores"] = int(scores.nunique())
    return result


def run(validation_path, repeats=1000, seed=0):
    table = pd.read_csv(validation_path, dtype={"account_id": str})
    rows = {"E0 random": random_baseline(table["label"], repeats, seed)}
    rows[f"E1 {PRIMARY_RULE} (primary)"] = rule_baseline(table, PRIMARY_RULE)
    rows[f"Reference {REFERENCE_RULE} (rule-adjacent)"] = rule_baseline(table, REFERENCE_RULE)
    return pd.DataFrame(rows).T


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", default="data/processed/HI-Small_validation_all_features.csv")
    parser.add_argument("--repeats", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", default="data/processed/baselines_validation.csv")
    args = parser.parse_args()
    result = run(args.validation, args.repeats, args.seed)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output)
    columns = ["pr_auc_ap", "hits_at_25", "hits_at_50", "hits_at_100", "recall_at_100",
               "lift_at_100", "distinct_scores"]
    print(result[[c for c in columns if c in result]].round(6).to_string())


if __name__ == "__main__":
    main()
