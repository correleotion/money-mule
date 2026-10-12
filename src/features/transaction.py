"""Transaction aggregate features (counts, totals, ratios, quantiles).

See docs/feature_dictionary.md Section 1.
"""

from collections.abc import Mapping

import numpy as np
import pandas as pd

from src.data.currency import add_usd_amounts, usd_rates

FORMATS = {"ACH": "ach", "Cheque": "cheque", "Cash": "cash",
           "Credit Card": "credit_card", "Wire": "wire", "Bitcoin": "bitcoin",
           "Reinvestment": "reinvestment"}


def transaction_features(transactions: pd.DataFrame, snapshot: Mapping[str, str],
                         rates: pd.Series) -> pd.DataFrame:
    """Return 33 features indexed by account_id, using only the observation window.

    IDs are join keys, never model inputs. Shared account numbers remain excluded
    by the existing snapshot label builder. Rates must be fitted on train only.
    """
    timestamps = pd.to_datetime(transactions["Timestamp"], errors="raise")
    start, end = map(pd.Timestamp, (snapshot["observation_start"], snapshot["observation_end"]))
    if start > end:
        raise ValueError("Observation start must not exceed end")
    columns = ["From Bank", "From Account", "To Bank", "To Account", "Amount Paid",
               "Amount Received", "Payment Currency", "Receiving Currency", "Payment Format"]
    window = transactions.loc[timestamps.between(start, end), columns].copy()
    for column in ["Amount Paid", "Amount Received"]:
        window[column] = pd.to_numeric(window[column], errors="raise")
        if not np.isfinite(window[column]).all() or (window[column] < 0).any():
            raise ValueError(f"Invalid amounts in {column}")
    if not np.isfinite(rates).all() or (rates <= 0).any():
        raise ValueError("USD rates must be finite and positive")
    unknown = set(window["Payment Format"]) - set(FORMATS)
    if unknown:
        raise ValueError(f"Unknown payment formats: {sorted(unknown)}")
    window = add_usd_amounts(window, rates)
    accounts = pd.Index(sorted(set(window["From Account"]) | set(window["To Account"])), name="account_id")
    result = pd.DataFrame(index=accounts)
    self_transfer = window["From Account"] == window["To Account"]
    other = window.loc[~self_transfer]
    sides = []
    for direction, account, counterparty, bank, amount, currency in [
        ("inbound", "To Account", "From Account", "From Bank", "Amount Received", "Receiving Currency"),
        ("outbound", "From Account", "To Account", "To Bank", "Amount Paid", "Payment Currency"),
    ]:
        grouped = other.groupby(account)[amount + " USD"]
        aggregates = grouped.agg(["count", "sum", "mean", "median", "max", "std"])
        aggregates["std"] = aggregates["std"].fillna(0)
        aggregates.columns = [f"{direction}_{name}" for name in ["txn_count", "total", "mean", "median", "max", "std"]]
        result = result.join(aggregates)
        for name in ["txn_count", "total"]:
            result[f"{direction}_{name}"] = result[f"{direction}_{name}"].fillna(0)
        quantiles = grouped.quantile([.25, .75, .9]).unstack().reindex(columns=[.25, .75, .9])
        quantiles.columns = [f"{direction}_p25", f"{direction}_p75", f"{direction}_p90"]
        result = result.join(quantiles)
        side = other[[account, counterparty, bank, amount, amount + " USD", currency, "Payment Format"]].copy()
        side.columns = ["account_id", "counterparty", "counterparty_bank", "raw_amount", "usd_amount", "currency", "format"]
        side["cross_currency"] = (other["Payment Currency"] != other["Receiving Currency"]).to_numpy()
        side["rounded"] = np.isclose(side["raw_amount"] % 100, 0, rtol=0, atol=1e-8)
        sides.append(side)
    result["net_flow"] = result.inbound_total - result.outbound_total
    result["abs_total_flow"] = result.inbound_total + result.outbound_total
    result["in_out_amount_ratio"] = (result.inbound_total + 1) / (result.outbound_total + 1)
    sides = pd.concat(sides, ignore_index=True)
    grouped = sides.groupby("account_id")
    for payment_format, suffix in FORMATS.items():
        result[f"format_share_{suffix}"] = sides["format"].eq(payment_format).groupby(sides.account_id).mean()
    result["currency_count"] = grouped.currency.nunique().reindex(accounts, fill_value=0)
    result["cross_currency_share"] = grouped.cross_currency.mean()
    result["rounded_amount_share"] = grouped.rounded.mean()
    amounts = sides.groupby(["account_id", "counterparty_bank", "counterparty"]).usd_amount.sum()
    totals = amounts.groupby(level=0).transform("sum")
    result["amount_concentration"] = (amounts / totals.replace(0, np.nan)).pow(2).groupby(level=0).sum(min_count=1)
    result["self_transfer_count"] = window.loc[self_transfer].groupby("From Account").size().reindex(accounts, fill_value=0)
    assert result.shape[1] == 33
    return result


def build_transaction_tables(transactions, snapshots, labels):
    """Fit train FX rates once and join features to each snapshot's labels."""
    rates = usd_rates(transactions, until=snapshots["train"]["observation_end"])
    tables = {}
    for name, snapshot in snapshots.items():
        features = transaction_features(transactions, snapshot, rates)
        table = labels[name].merge(features, left_on="account_id", right_index=True,
                                   how="left", validate="one_to_one")
        if table["inbound_txn_count"].isna().any():
            raise ValueError(f"Labels without observed features in {name}")
        tables[name] = table
    return tables
