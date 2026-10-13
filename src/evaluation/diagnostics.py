"""Input provenance and positive-rank diagnostics; never reads test inputs."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.models.preprocessing import FEATURE_SETS
from src.models.train import load_inputs


def positive_ranks(y, scores, account_ids):
    series = pd.Series(scores)
    ranks = series.rank(ascending=False, method="average").to_numpy()
    table = pd.DataFrame({"account_id": account_ids, "label": y,
                          "score": scores, "rank": ranks,
                          "rank_min": series.rank(ascending=False, method="min").to_numpy(),
                          "rank_max": series.rank(ascending=False, method="max").to_numpy()})
    # Account ID orders display-only ties; metrics use expected hits instead.
    return (table.sort_values(["rank", "account_id"]),
            table.loc[table.label == 1].sort_values(["rank", "account_id"]))


def audit_model_inputs(input_dir, feature_sets):
    """Refit preprocessing from train CSV and verify NPZs against that transform.

    Labels/IDs are verified against CSVs and across feature sets. This checks
    serialization/join/preprocessing integrity, not independent label truth.
    """
    from pathlib import Path
    directory = Path(input_dir)
    tables = {split: pd.read_csv(directory / f"HI-Small_{split}_all_features.csv",
                                 dtype={"account_id": str})
              for split in ["train", "validation"]}
    reference = {}
    rows = []
    for feature_set in feature_sets:
        columns = FEATURE_SETS[feature_set]
        pipeline = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                                 StandardScaler())
        pipeline.fit(tables["train"][columns])
        for split, table in tables.items():
            saved = load_inputs(directory, split, feature_set)
            np.testing.assert_array_equal(saved["account_ids"], table.account_id.to_numpy())
            np.testing.assert_array_equal(saved["y"], table.label.to_numpy())
            transformed = pipeline.transform(table[columns])
            np.testing.assert_allclose(saved["X"], transformed, rtol=1e-10, atol=1e-10)
            if split in reference:
                base = reference[split]
                np.testing.assert_array_equal(saved["y"], base["y"])
                np.testing.assert_array_equal(saved["account_ids"], base["account_ids"])
                np.testing.assert_allclose(saved["X"][:, :33], base["X"][:, :33],
                                           rtol=1e-10, atol=1e-10)
            else:
                reference[split] = saved
            rows.append({"feature_set": feature_set, "split": split,
                         "rows": len(table), "positives": int(table.label.sum()),
                         "features": len(columns), "ids_labels_match": True,
                         "train_only_transform_matches": True,
                         "finite": bool(np.isfinite(saved["X"]).all())})
    return pd.DataFrame(rows)
