"""Convert transaction amounts to US dollars.

HI-Small has 15 currencies and ships no exchange-rate table. Rates are
derived from cross-currency transactions with US dollars on one side: paying
61.06 USD to receive 52.11 EUR implies 1 EUR = 61.06 / 52.11 USD. The median
per currency is used, because the simulator's rates are constant across days
(checked in ``notebooks/03_features.ipynb`` step 2).

Pass ``until`` (e.g. the train observation end) so that rates never use
transactions after a cutoff.
"""
from __future__ import annotations

import pandas as pd

USD = "US Dollar"


def usd_rates(
    transactions: pd.DataFrame, until: str | pd.Timestamp | None = None
) -> pd.Series:
    """Return USD per one unit of each currency, indexed by currency name."""
    observed = transactions
    if until is not None:
        observed = observed.loc[
            pd.to_datetime(observed["Timestamp"]) <= pd.Timestamp(until)
        ]
    cross = observed.loc[observed["Payment Currency"] != observed["Receiving Currency"]]
    paid_other = cross.loc[cross["Receiving Currency"] == USD]
    received_other = cross.loc[cross["Payment Currency"] == USD]
    implied = pd.concat(
        [
            pd.Series(
                paid_other["Amount Received"].astype(float).to_numpy()
                / paid_other["Amount Paid"].astype(float).to_numpy(),
                index=paid_other["Payment Currency"].to_numpy(),
            ),
            pd.Series(
                received_other["Amount Paid"].astype(float).to_numpy()
                / received_other["Amount Received"].astype(float).to_numpy(),
                index=received_other["Receiving Currency"].to_numpy(),
            ),
        ]
    )
    rates = implied.groupby(level=0).median()
    rates[USD] = 1.0
    return rates.rename("usd_per_unit")


def add_usd_amounts(transactions: pd.DataFrame, rates: pd.Series) -> pd.DataFrame:
    """Return a copy with ``Amount Paid USD`` and ``Amount Received USD``."""
    used = set(transactions["Payment Currency"]) | set(transactions["Receiving Currency"])
    missing = used - set(rates.index)
    if missing:
        raise ValueError(f"No USD rate for currencies: {sorted(missing)}")
    result = transactions.copy()
    if result.empty:
        result["Amount Paid USD"] = pd.Series(index=result.index, dtype=float)
        result["Amount Received USD"] = pd.Series(index=result.index, dtype=float)
        return result
    result["Amount Paid USD"] = result["Amount Paid"].astype(float) * result[
        "Payment Currency"
    ].map(rates)
    result["Amount Received USD"] = result["Amount Received"].astype(float) * result[
        "Receiving Currency"
    ].map(rates)
    return result
