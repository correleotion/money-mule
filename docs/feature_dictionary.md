# Feature Dictionary

Every feature used by the model must be documented here: name, definition,
unit, window, source, leakage risk, owner. See `PLAN.md` Section 6.

Columns to fill per feature: **Definition**, **Unit**, **Window**,
**Source** (which `src/features/*.py` module), **Leakage risk**
(none / low / needs-review), **Owner**.

## 1. Transaction features (`src/features/transaction.py`)

Conventions for this section (decided 2026-10-06):

- **Window:** the snapshot's observation window in `configs/data.yml` (4
  days, e.g. train Sep 1–4). No transaction after `observation_end` is used.
- **Inbound / outbound:** inbound = the account is `To Account`; outbound =
  the account is `From Account`. **Self-transfers (sender = receiver) are
  excluded from inbound/outbound aggregates**, because no money moves to or
  from another account. They are counted separately in
  `self_transfer_count`.
- **Amounts:** inbound uses `Amount Received`, outbound uses `Amount Paid`,
  both converted to US dollars (USD). HI-Small has 15 currencies, so raw
  amounts are not comparable. Rates are derived from cross-currency
  transactions (method to be fixed and documented in the module).
- **Empty groups:** an account with no inbound (or outbound) transactions
  gets count 0, total 0, and missing (NaN) for mean/median/max/std/quantiles.
- Never used as inputs: `Is Laundering`, account/entity IDs, bank IDs as
  raw codes, and anything from `Patterns.txt` (see
  `docs/leakage_controls.md`).
- **References** (full list in `docs/references.md`):
  - in/out counts, amounts, and ratios follow the account-level mule model
    in Zhang et al., KDD 2026 workshop (R3);
  - payment formats and currencies are documented in Altman et al.,
    NeurIPS 2023 (R1);
  - rounded amounts are an industry red flag (W2, weak source);
  - `self_transfer_count` comes from our own data finding.

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| inbound_txn_count | Number of inbound transactions | count | observation | transaction.py | needs-review (overlaps in+out eligibility rule; check in E5) | A |
| outbound_txn_count | Number of outbound transactions | count | observation | transaction.py | needs-review (same as above) | A |
| inbound_total | Sum of inbound amounts | USD | observation | transaction.py | low | A |
| outbound_total | Sum of outbound amounts | USD | observation | transaction.py | low | A |
| inbound_mean | Mean inbound amount | USD | observation | transaction.py | low | A |
| outbound_mean | Mean outbound amount | USD | observation | transaction.py | low | A |
| inbound_median | Median inbound amount | USD | observation | transaction.py | low | A |
| outbound_median | Median outbound amount | USD | observation | transaction.py | low | A |
| inbound_max | Largest inbound amount | USD | observation | transaction.py | low | A |
| outbound_max | Largest outbound amount | USD | observation | transaction.py | low | A |
| inbound_std | Standard deviation of inbound amounts (0 if one transaction) | USD | observation | transaction.py | low | A |
| outbound_std | Standard deviation of outbound amounts (0 if one transaction) | USD | observation | transaction.py | low | A |
| net_flow | inbound_total − outbound_total | USD | observation | transaction.py | low | A |
| abs_total_flow | inbound_total + outbound_total | USD | observation | transaction.py | low | A |
| in_out_amount_ratio | (inbound_total + 1) / (outbound_total + 1); the +1 avoids division by zero | ratio | observation | transaction.py | low | A |
| txn_type_channel_proportions | Share of the account's inbound + outbound transactions in each Payment Format, one column per format (`format_share_ach`, `format_share_cheque`, `format_share_cash`, `format_share_credit_card`, `format_share_wire`, `format_share_bitcoin`) | share 0–1 | observation | transaction.py | low | A |
| currency_count | Number of distinct currencies the account paid or received in | count | observation | transaction.py | low | A |
| cross_currency_share | Share of inbound + outbound transactions whose paid and received currencies differ | share 0–1 | observation | transaction.py | low | A |
| rounded_amount_share | Share of inbound + outbound transactions whose amount in its original currency is a whole multiple of 100 | share 0–1 | observation | transaction.py | low | A |
| amount_concentration | Herfindahl index of inbound + outbound USD amounts by counterparty (1 = all money with one counterparty) | index 0–1 | observation | transaction.py | low | A |
| inbound_value_quantiles | 25th, 75th, 90th percentile of inbound amounts (`inbound_p25`, `inbound_p75`, `inbound_p90`) | USD | observation | transaction.py | low | A |
| outbound_value_quantiles | 25th, 75th, 90th percentile of outbound amounts (`outbound_p25`, `outbound_p75`, `outbound_p90`) | USD | observation | transaction.py | low | A |
| self_transfer_count | Number of self-transfers (sender = receiver) | count | observation | transaction.py | low (related to the open D/E label rule; review once decided) | A |

## 2. Temporal features (`src/features/temporal_behavior.py`)

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| txn_per_hour | velocity | | | | | |
| txn_per_day | velocity | | | | | |
| max_txn_10min | | | | | | |
| max_txn_1h | | | | | | |
| max_txn_24h | | | | | | |
| mean_inter_arrival | | | | | | |
| median_inter_arrival | | | | | | |
| min_inter_arrival | | | | | | |
| burstiness | (std_gap - mean_gap) / (std_gap + mean_gap) | | | | | |
| active_hours_share | | | | | | |
| active_days_share | | | | | | |
| night_share | | | | | | |
| weekend_share | | | | | | |
| recency_inbound | | | | | | |
| recency_outbound | | | | | | |
| time_of_day_entropy | | | | | | |
| recent_vs_earlier_window_change | | | | | | |

## 3. Behavioral / pass-through features (`src/features/temporal_behavior.py`)

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| inflow_outflow_ratio | out_value / (in_value + epsilon) | | | | | |
| pass_through_ratio | outgoing value within delta_t / incoming value | | | | | |
| holding_time_median | | | | | | |
| holding_time_quantiles | | | | | | |
| forwarded_within_10min | | | | | | |
| forwarded_within_1h | | | | | | |
| forwarded_within_24h | | | | | | |
| retained_amount_share | | | | | | |
| fan_in_to_fan_out_indicator | | | | | | |
| balance_proxy_volatility | | | | | | |
| new_counterparty_rate | | | | | | |
| counterparty_churn | | | | | | |
| dormancy_to_burst_indicator | | | | | | |
| near_equal_split_indicator | | | | | | |
| consolidation_indicator | | | | | | |

## 4. Network features (`src/features/network.py`)

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| in_degree | | | | | | |
| out_degree | | | | | | |
| weighted_in_degree | | | | | | |
| weighted_out_degree | | | | | | |
| unique_inbound_counterparties | | | | | | |
| unique_outbound_counterparties | | | | | | |
| unique_all_counterparties | | | | | | |
| degree_ratio | | | | | | |
| fan_imbalance | | | | | | |
| reciprocal_edge_share | | | | | | |
| two_hop_in_neighborhood_size | | | | | | |
| two_hop_out_neighborhood_size | | | | | | |
| clustering_coefficient | undirected projection | | | | | |
| pagerank | | | | | | |
| betweenness_centrality | or approximation | | | | | |
| closeness_centrality | if meaningful | | | | | |
| component_size | weak/strong | | | | | |
| community_id | non-identifying aggregate | | | | | |
| within_community_edge_share | | | | | | |
| cross_community_edge_share | | | | | | |
| community_bridge_score | participation coefficient | | | | | |
| ego_network_density | | | | | | |
| neighborhood_risk_score | share of neighbors linked to past laundering activity | | | | | |
