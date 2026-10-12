"""Temporal and behavioral/pass-through features.

See docs/feature_dictionary.md Sections 2-3.
"""

from collections import deque

import numpy as np
import pandas as pd

from src.data.currency import add_usd_amounts

TEMPORAL_COLUMNS = ["txn_per_hour", "txn_per_day", "max_txn_10min", "max_txn_1h",
                    "max_txn_24h", "mean_inter_arrival", "median_inter_arrival",
                    "min_inter_arrival", "burstiness", "active_hours_share",
                    "active_days_share", "night_share", "weekend_share",
                    "recency_inbound", "recency_outbound", "time_of_day_entropy",
                    "recent_vs_earlier_window_change"]
BEHAVIORAL_COLUMNS = ["inflow_outflow_ratio", "pass_through_ratio", "holding_time_median",
                      "holding_time_p25", "holding_time_p75", "holding_time_p90",
                      "forwarded_within_10min", "forwarded_within_1h", "forwarded_within_24h",
                      "retained_amount_share", "fan_in_to_fan_out_indicator",
                      "balance_proxy_volatility", "new_counterparty_rate", "counterparty_churn",
                      "dormancy_to_burst_indicator", "near_equal_split_indicator",
                      "consolidation_indicator"]
FEATURE_COLUMNS = TEMPORAL_COLUMNS + BEHAVIORAL_COLUMNS


def _fifo(times, amounts, inbound, counterparties):
    """Allocate outgoing USD to earlier incoming USD once; ignore opening funds."""
    # shortcut: opening funds are unknown; replace FIFO when balance/provenance data is available.
    queue = deque()
    holds, weights, source_partners, destination_partners = [], [], set(), set()
    allocations = {}
    consolidated = False
    for index, (time, amount, is_inbound) in enumerate(zip(times, amounts, inbound)):
        if is_inbound:
            if amount > 0:
                queue.append([index, time, amount])
            continue
        remaining = amount
        funding = set()
        while remaining > 0 and queue:
            source, received_at, available = queue[0]
            taken = min(remaining, available)
            holds.append(time - received_at)
            weights.append(taken)
            funding.add(counterparties[source])
            source_partners.add(counterparties[source])
            destination_partners.add(counterparties[index])
            allocations.setdefault(source, []).append((index, taken))
            remaining -= taken
            if available <= taken:
                queue.popleft()
            else:
                queue[0][2] -= taken
        consolidated |= len(funding) >= 2
    split = False
    for parts in allocations.values():
        destinations = {counterparties[index] for index, _ in parts}
        values = np.array([amount for _, amount in parts])
        split |= len(destinations) >= 2 and values.std() / values.mean() <= .1
    return (np.array(holds), np.array(weights),
            len(source_partners) >= 2 and len(destination_partners) >= 2,
            split, consolidated)


def _account_features(group, start, end):
    times = group.Timestamp.to_numpy(dtype="datetime64[s]").astype("int64")
    amounts = group.amount.to_numpy(dtype=float)
    inbound = group.inbound.to_numpy(dtype=bool)
    counterparties = list(zip(group.bank, group.counterparty))
    duration = (end - start).total_seconds() + 1
    cutoff = end.timestamp()
    midpoint = start.timestamp() + duration / 2
    gaps = np.diff(times)
    counts = {}
    for seconds, name in [(600, "max_txn_10min"), (3600, "max_txn_1h"), (86400, "max_txn_24h")]:
        # Closed intervals [t - width, t], including all transactions tied at t.
        counts[name] = int((np.searchsorted(times, times, side="right") -
                            np.searchsorted(times, times - seconds, side="left")).max())
    gap_mean, gap_std = (gaps.mean(), gaps.std()) if len(gaps) else (np.nan, np.nan)
    hours = (times // 3600) % 24
    frequencies = np.bincount(hours, minlength=24) / len(group)
    positive = frequencies[frequencies > 0]
    early = {cp for cp, time in zip(counterparties, times) if time < midpoint}
    recent = {cp for cp, time in zip(counterparties, times) if time >= midpoint}
    union = early | recent
    dormancy = False
    for index in np.flatnonzero(gaps >= 86400) + 1:
        dormancy |= np.searchsorted(times, times[index] + 3600, side="right") - index >= 3
    inbound_total, outbound_total = amounts[inbound].sum(), amounts[~inbound].sum()
    holds, weights, fan, split, consolidated = _fifo(times, amounts, inbound, counterparties)
    quantiles = np.full(4, np.nan)
    if len(weights):
        order = np.argsort(holds)
        cumulative = np.cumsum(weights[order])
        quantiles = holds[order][np.searchsorted(cumulative, np.array([.5, .25, .75, .9]) * cumulative[-1])]
    forwarded = [weights[holds <= seconds].sum() / inbound_total if inbound_total else np.nan
                 for seconds in [600, 3600, 86400]]
    total_matched = weights.sum()
    result = {
        "txn_per_hour": len(group) / (duration / 3600),
        "txn_per_day": len(group) / (duration / 86400), **counts,
        "mean_inter_arrival": gap_mean,
        "median_inter_arrival": np.median(gaps) if len(gaps) else np.nan,
        "min_inter_arrival": gaps.min() if len(gaps) else np.nan,
        "burstiness": (gap_std - gap_mean) / (gap_std + gap_mean) if gap_std + gap_mean > 0 else 0.,
        "active_hours_share": len(np.unique(times // 3600)) / ((end.floor("h") - start.floor("h")).total_seconds() / 3600 + 1),
        "active_days_share": len(np.unique(times // 86400)) / ((end.normalize() - start.normalize()).days + 1),
        "night_share": (hours < 6).mean(),
        "weekend_share": (((times // 86400 + 3) % 7) >= 5).mean(),
        "recency_inbound": cutoff - times[inbound][-1] if inbound.any() else np.nan,
        "recency_outbound": cutoff - times[~inbound][-1] if (~inbound).any() else np.nan,
        "time_of_day_entropy": -(positive * np.log(positive)).sum() / np.log(24),
        "recent_vs_earlier_window_change": ((times >= midpoint).sum() + 1) / ((times < midpoint).sum() + 1),
        "inflow_outflow_ratio": outbound_total / (inbound_total + 1),
        "pass_through_ratio": forwarded[2],
        "holding_time_median": quantiles[0], "holding_time_p25": quantiles[1],
        "holding_time_p75": quantiles[2], "holding_time_p90": quantiles[3],
        "forwarded_within_10min": forwarded[0], "forwarded_within_1h": forwarded[1],
        "forwarded_within_24h": forwarded[2],
        "retained_amount_share": max(0., 1 - total_matched / inbound_total) if inbound_total else np.nan,
        "fan_in_to_fan_out_indicator": int(fan),
        "balance_proxy_volatility": np.cumsum(np.where(inbound, amounts, -amounts)).std(),
        "new_counterparty_rate": len(recent - early) / len(recent) if recent else 0.,
        "counterparty_churn": len(early ^ recent) / len(union),
        "dormancy_to_burst_indicator": int(dormancy),
        "near_equal_split_indicator": int(split), "consolidation_indicator": int(consolidated),
    }
    return result


def temporal_behavior_features(transactions, snapshot, rates, account_ids=None):
    """34 features using external transfers only, local dataset clock and FIFO proxy.

    Optional account_ids limits output/computation, not counterparty evidence.
    No label fields or opening balance are used; equal-time outflows are processed
    before inflows so funds must arrive strictly earlier to be matched.
    """
    start, end = map(pd.Timestamp, (snapshot["observation_start"], snapshot["observation_end"]))
    if start > end:
        raise ValueError("Observation start must not exceed end")
    timestamps = pd.to_datetime(transactions.Timestamp, errors="raise", format="mixed")
    if timestamps.isna().any():
        raise ValueError("Missing timestamps")
    columns = ["From Bank", "From Account", "To Bank", "To Account", "Amount Paid",
               "Amount Received", "Payment Currency", "Receiving Currency"]
    in_window = timestamps.between(start, end)
    observed = transactions.loc[in_window, columns].copy()
    observed["Timestamp"] = timestamps.loc[in_window].to_numpy()
    keys = columns[:4]
    if observed[keys].isna().any().any():
        raise ValueError("Missing bank/account identifiers")
    observed[keys] = observed[keys].astype(str)
    if observed[keys].eq("").any().any():
        raise ValueError("Empty bank/account identifiers")
    for column in ["Amount Paid", "Amount Received"]:
        observed[column] = pd.to_numeric(observed[column], errors="raise")
        if not np.isfinite(observed[column]).all() or (observed[column] < 0).any():
            raise ValueError(f"Invalid amounts in {column}")
    if not np.isfinite(rates).all() or (rates <= 0).any():
        raise ValueError("USD rates must be finite and positive")
    observed = observed.loc[observed["From Account"].ne(observed["To Account"])]
    observed = add_usd_amounts(observed, rates)
    sides = []
    for inbound, account, account_bank, cp, bank, amount in [
        (True, "To Account", "To Bank", "From Account", "From Bank", "Amount Received USD"),
        (False, "From Account", "From Bank", "To Account", "To Bank", "Amount Paid USD"),
    ]:
        selected = observed if account_ids is None else observed.loc[observed[account].isin(account_ids)]
        side = selected[["Timestamp", account, account_bank, cp, bank, amount]].copy()
        side.columns = ["Timestamp", "account_id", "account_bank", "counterparty", "bank", "amount"]
        side["inbound"] = inbound
        sides.append(side)
    events = pd.concat(sides, ignore_index=True).sort_values(["account_id", "Timestamp", "inbound"], kind="stable")
    if events.groupby("account_id").account_bank.nunique().gt(1).any():
        raise ValueError("Ambiguous account numbers; exclude them before feature computation")
    rows = {account: _account_features(group, start, end)
            for account, group in events.groupby("account_id", sort=False)}
    return pd.DataFrame.from_dict(rows, orient="index").reindex(columns=FEATURE_COLUMNS).rename_axis("account_id")
