import pandas as pd
import pytest

from src.features.kg import FEATURE_COLUMNS, kg_features, load_ownership
from src.features.network import build_account_graph

WINDOW = {"observation_start": "2022-09-01", "observation_end": "2022-09-04 23:59:59"}
RATES = pd.Series({"US Dollar": 1.})
COLUMNS = ["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
           "Amount Received", "Receiving Currency", "Amount Paid", "Payment Currency"]


def accounts():
    # Ledger banks are zero-padded ("010"); the accounts file is not ("10").
    return pd.DataFrame([["10", "A", "E1"], ["10", "B", "E1"], ["20", "C", "E2"],
                         ["30", "D", "E3"], ["40", "FUTURE", "E4"]],
                        columns=["Bank ID", "Account Number", "Entity ID"])


def ledger():
    rows = [["2022-09-01", "010", "A", "010", "B", 5, "US Dollar", 5, "US Dollar"],
            ["2022-09-02", "010", "A", "020", "C", 5, "US Dollar", 5, "US Dollar"],
            ["2022-09-03", "030", "D", "010", "A", 5, "US Dollar", 5, "US Dollar"],
            ["2022-09-05", "010", "A", "040", "FUTURE", 5, "US Dollar", 5, "US Dollar"]]
    return pd.DataFrame(rows, columns=COLUMNS)


def test_kg_features_use_only_observed_accounts_and_typed_relations():
    graph = build_account_graph(ledger(), WINDOW, RATES)
    features = kg_features(graph, load_ownership(accounts())).set_index("account_id")
    a = features.loc["A"]
    assert a.entity_active_account_count == 2          # A and B; not the post-cutoff FUTURE
    assert a.entity_bank_count == 1
    assert a.same_entity_counterparty_share == pytest.approx(1 / 3)   # B of {B, C, D}
    assert a.cross_bank_counterparty_share == pytest.approx(2 / 3)
    assert a.counterparty_bank_count == 3 and a.counterparty_entity_count == 3
    assert a.entity_external_counterparty_count == 2   # C and D
    assert a.bank_active_account_count == 2            # A and B at bank 10
    assert "FUTURE" not in features.index
    assert list(features.columns[1:]) == FEATURE_COLUMNS


def test_missing_owner_is_rejected():
    graph = build_account_graph(ledger(), WINDOW, RATES)
    with pytest.raises(ValueError):
        kg_features(graph, load_ownership(accounts().iloc[:2]))
