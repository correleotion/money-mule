"""Tests for the pre-registered temporal split and embargo."""
from pathlib import Path

import pandas as pd
import yaml

CONFIG_PATH = Path("configs/data.yml")


def load_temporal_design() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)["temporal_design"]


def test_each_snapshot_has_four_observation_days_one_embargo_and_one_label_day():
    design = load_temporal_design()

    for snapshot in design["snapshots"].values():
        observation_start = pd.Timestamp(snapshot["observation_start"])
        observation_end = pd.Timestamp(snapshot["observation_end"])
        embargo_start = pd.Timestamp(snapshot["embargo_date"])
        label_start = pd.Timestamp(snapshot["label_start"])
        label_end = pd.Timestamp(snapshot["label_end"])

        assert observation_end - observation_start == (
            pd.Timedelta(days=4) - pd.Timedelta(seconds=1)
        )
        assert embargo_start == observation_end + pd.Timedelta(seconds=1)
        assert label_start == embargo_start + pd.Timedelta(days=1)
        assert label_end - label_start == (
            pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        )


def test_label_horizons_are_strictly_forward_and_chronological():
    design = load_temporal_design()
    snapshots = design["snapshots"]
    train = snapshots["train"]
    validation = snapshots["validation"]
    test = snapshots["test"]

    assert pd.Timestamp(train["label_end"]) < pd.Timestamp(
        validation["label_start"]
    )
    assert pd.Timestamp(validation["label_end"]) < pd.Timestamp(
        test["label_start"]
    )
    assert pd.Timestamp(test["label_end"]) <= pd.Timestamp(design["modeling_end"])

    for snapshot in snapshots.values():
        assert pd.Timestamp(snapshot["observation_end"]) < pd.Timestamp(
            snapshot["label_start"]
        )
