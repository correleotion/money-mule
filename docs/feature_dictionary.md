# Feature Dictionary

Every feature used by the model must be documented here: name, definition,
unit, window, source, leakage risk, owner. See `PLAN.md` Section 6.

Columns to fill per feature: **Definition**, **Unit**, **Window**,
**Source** (which `src/features/*.py` module), **Leakage risk**
(none / low / needs-review), **Owner**.

## 1. Transaction features (`src/features/transaction.py`)

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| inbound_txn_count | | | | | | |
| outbound_txn_count | | | | | | |
| inbound_total | | | | | | |
| outbound_total | | | | | | |
| inbound_mean | | | | | | |
| outbound_mean | | | | | | |
| inbound_median | | | | | | |
| outbound_median | | | | | | |
| inbound_max | | | | | | |
| outbound_max | | | | | | |
| inbound_std | | | | | | |
| outbound_std | | | | | | |
| net_flow | | | | | | |
| abs_total_flow | | | | | | |
| in_out_amount_ratio | smoothed ratio | | | | | |
| txn_type_channel_proportions | | | | | | |
| currency_count | | | | | | |
| cross_currency_share | | | | | | |
| rounded_amount_share | | | | | | |
| amount_concentration | | | | | | |
| inbound_value_quantiles | | | | | | |
| outbound_value_quantiles | | | | | | |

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
