import numpy as np
import pandas as pd
import pytest

from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs


def tables():
    result = {}
    for name, value in [("train", 2.), ("validation", 100.), ("test", 200.)]:
        frame = pd.DataFrame(value, index=range(2), columns=FEATURE_SETS["transaction_temporal_behavior_graph"])
        frame["account_id"] = ["A", "B"]
        frame["label"] = [1, 0]
        frame["Is Laundering"] = 1
        result[name] = frame
    result["train"]["inbound_total"] = [1., 3.]
    result["validation"]["inbound_total"] = [np.nan, 100.]
    result["train"]["inbound_std"] = np.nan
    return result


@pytest.mark.parametrize("feature_set,width", [("transaction", 33), ("transaction_graph", 39),
                                               ("transaction_temporal_behavior", 67),
                                               ("transaction_temporal_behavior_graph", 73)])
def test_train_only_imputation_scaling_and_schema(feature_set, width):
    pipeline, prepared = prepare_model_inputs(tables(), feature_set)
    columns = FEATURE_SETS[feature_set]
    assert pipeline[0].statistics_[columns.index("inbound_total")] == 2
    assert pipeline[1].mean_[columns.index("inbound_total")] == 2
    assert prepared["validation"]["X"].iloc[0]["inbound_total"] == 0
    assert prepared["validation"]["X"].iloc[1]["inbound_total"] == 98
    assert pipeline[0].statistics_[columns.index("inbound_std")] == 0
    for split in prepared.values():
        assert split["X"].shape == (2, width)
        assert np.isfinite(split["X"]).all().all()
        assert not {"label", "account_id", "Is Laundering"} & set(split["X"].columns)
        assert split["y"].tolist() == [1, 0]
        assert split["account_ids"].tolist() == ["A", "B"]


def test_invalid_data_rejected():
    data = tables()
    data["test"].loc[0, "label"] = 2
    with pytest.raises(ValueError, match="Invalid labels"):
        prepare_model_inputs(data, "transaction")
    data = tables()
    data["validation"].loc[0, "inbound_total"] = np.inf
    with pytest.raises(ValueError, match="Infinite"):
        prepare_model_inputs(data, "transaction")
