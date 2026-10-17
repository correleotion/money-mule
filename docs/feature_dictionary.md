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
  amounts are not comparable. Rates are median implied USD rates from cross-currency
  transactions up to the train observation end, frozen for every snapshot
  (`src/data/currency.py`).
- **Empty groups:** an account with no inbound (or outbound) transactions
  gets count 0, total 0, and missing (NaN) for mean/median/max/std/quantiles.
- **Output:** 23 feature definitions expand to 33 numeric columns. Reinvestment
  is the seventh payment format observed in HI-Small. Format/cross-currency/
  rounded shares and concentration are NaN with no external transactions;
  concentration is also NaN when total USD volume is zero. Std uses sample
  standard deviation, with 0 for one transaction. Counterparties use bank +
  account keys; account_id remains a join key, excluded from model inputs.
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
| txn_type_channel_proportions | Share of the account's inbound + outbound transactions in each Payment Format, one column per format (`format_share_ach`, `format_share_cheque`, `format_share_cash`, `format_share_credit_card`, `format_share_wire`, `format_share_bitcoin`, `format_share_reinvestment`) | share 0–1 | observation | transaction.py | low | A |
| currency_count | Number of distinct currencies the account paid or received in | count | observation | transaction.py | low | A |
| cross_currency_share | Share of inbound + outbound transactions whose paid and received currencies differ | share 0–1 | observation | transaction.py | low | A |
| rounded_amount_share | Share of inbound + outbound transactions whose amount in its original currency is a whole multiple of 100 | share 0–1 | observation | transaction.py | low | A |
| amount_concentration | Herfindahl index of inbound + outbound USD amounts by counterparty (1 = all money with one counterparty) | index 0–1 | observation | transaction.py | low | A |
| inbound_value_quantiles | 25th, 75th, 90th percentile of inbound amounts (`inbound_p25`, `inbound_p75`, `inbound_p90`) | USD | observation | transaction.py | low | A |
| outbound_value_quantiles | 25th, 75th, 90th percentile of outbound amounts (`outbound_p25`, `outbound_p75`, `outbound_p90`) | USD | observation | transaction.py | low | A |
| self_transfer_count | Number of self-transfers (sender = receiver) | count | observation | transaction.py | low (related to the open D/E label rule; review once decided) | A |

## 2. Temporal features (`src/features/temporal_behavior.py`)

Implemented 2026-10-12: 17 temporal + 17 behavioral columns. External transfers
only, with the same account-number self-transfer exclusion as Option E.
Each snapshot uses its inclusive observation window; USD rates are frozen from
train. Optional account selection reduces computation but does not remove
counterparty evidence. Shared-bank account numbers must be excluded first.
Times use the dataset clock without assuming a real-world timezone. All time
values below are seconds. Empty/undefined duration statistics are NaN.


| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| txn_per_hour | External transaction sides / full window hours | count/hour | observation | temporal_behavior.py | low; observation only | A |
| txn_per_day | External transaction sides / full window days | count/day | observation | temporal_behavior.py | low; observation only | A |
| max_txn_10min | Max count in a closed rolling 600-second interval; all ties included | count | observation | temporal_behavior.py | low; observation only | A |
| max_txn_1h | Max count in a closed rolling 3600-second interval | count | observation | temporal_behavior.py | low; observation only | A |
| max_txn_24h | Max count in a closed rolling 86400-second interval | count | observation | temporal_behavior.py | low; observation only | A |
| mean_inter_arrival | Mean gap between sorted transaction sides; NaN with fewer than 2 | seconds | observation | temporal_behavior.py | low; observation only | A |
| median_inter_arrival | Median gap between transaction sides | seconds | observation | temporal_behavior.py | low; observation only | A |
| min_inter_arrival | Minimum gap between transaction sides; ties give zero | seconds | observation | temporal_behavior.py | low; observation only | A |
| burstiness | (population std gap − mean gap) / (std + mean); 0 with no usable gap | ratio -1–1 | observation | temporal_behavior.py | low; observation only | A |
| active_hours_share | Distinct occupied calendar-hour bins / calendar-hour bins touched by window | share | observation | temporal_behavior.py | low; observation only | A |
| active_days_share | Distinct active calendar dates / calendar dates touched by window | share | observation | temporal_behavior.py | low; observation only | A |
| night_share | Share of transaction sides at 00:00–05:59 in dataset clock | share | observation | temporal_behavior.py | low; observation only | A |
| weekend_share | Share of transaction sides on Saturday/Sunday | share | observation | temporal_behavior.py | low; observation only | A |
| recency_inbound | Observation end minus last inbound timestamp; NaN if absent | seconds | observation | temporal_behavior.py | low; observation only | A |
| recency_outbound | Observation end minus last outbound timestamp; NaN if absent | seconds | observation | temporal_behavior.py | low; observation only | A |
| time_of_day_entropy | Shannon entropy of 24 hour-of-day shares, divided by ln(24) | index 0–1 | observation | temporal_behavior.py | low; observation only | A |
| recent_vs_earlier_window_change | (second-half side count + 1) / (first-half count + 1); equal-duration halves | ratio | observation | temporal_behavior.py | low; observation only | A |

## 3. Behavioral / pass-through features (`src/features/temporal_behavior.py`)

| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| inflow_outflow_ratio | Outbound USD / (inbound USD + 1 USD) | ratio | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| pass_through_ratio | FIFO-matched USD forwarded within 24h / inbound USD; alias of forwarded_within_24h | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| holding_time_median | USD-weighted median duration of FIFO matches; NaN without matches | seconds | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| holding_time_quantiles | USD-weighted p25/p75/p90 durations: holding_time_p25/p75/p90; first cumulative weight reaching percentile | seconds | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| forwarded_within_10min | FIFO-matched USD with hold ≤600s / all inbound USD | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| forwarded_within_1h | FIFO-matched USD with hold ≤3600s / all inbound USD | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| forwarded_within_24h | FIFO-matched USD with hold ≤86400s / all inbound USD | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| retained_amount_share | 1 − all FIFO-matched USD / inbound USD; unmatched in-window inflow, not balance | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| fan_in_to_fan_out_indicator | FIFO allocations involve ≥2 distinct source counterparties and ≥2 destination counterparties | 0/1 | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| balance_proxy_volatility | Population std of cumulative signed USD after each event, starting at zero; may go negative | USD | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| new_counterparty_rate | Second-half counterparties unseen in first half / second-half counterparties; 0 if none | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| counterparty_churn | Symmetric difference of half-window counterparty sets / their union | share | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| dormancy_to_burst_indicator | At least 24h between observed events followed by ≥3 events in next closed 1h interval | 0/1 | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| near_equal_split_indicator | A single FIFO inflow funds ≥2 distinct destination counterparties; matched allocation amounts have population CV ≤0.1 | 0/1 | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |
| consolidation_indicator | One outgoing transaction is FIFO-funded by ≥2 distinct source counterparties | 0/1 | observation | temporal_behavior.py | needs-review (E5; rule-adjacent) | A |


### FIFO proxy and design limits

FIFO spends the oldest earlier observed inflow first, never reuses funds, and
ignores unknown opening funds. Outflows at a timestamp are processed before
inflows at the same timestamp, enforcing strict temporal order. Partial
allocations are allowed; duration quantiles are weighted by allocated USD.
Inbound ties retain ledger order. Funds are fungible: allocations are a
modeling convention, not proof of actual provenance or true holding time.

No future horizon is borrowed to complete a match: late-window inflows are
right-censored. Zero inbound value gives NaN forwarding/retention shares.
The 24h default, night hours, half-window split, dormancy threshold and split
CV threshold are explicit project design choices, not validated AML cutoffs.
These indicators are hypotheses pending sensitivity tests; they do not alter
proxy labels. pass_through_ratio duplicates forwarded_within_24h by definition.

## 4. Network features (`src/features/network.py`)

### Implemented Account graph projection (2026-10-12)

- One NetworkX DiGraph per snapshot, using only its inclusive observation
  window. Build on all observed accounts before selecting labeled rows.
- Account node key: `(Bank ID, Account Number)` as strings. Self-only
  accounts remain isolated nodes; transfers between distinct bank/account
  keys are external transfers, even if their account numbers match.
- Edge: sender → receiver, aggregated over the window. Attributes:
  `txn_count`, `total_usd` (Amount Paid USD), and `total_received_usd`
  (Amount Received USD). Self-loops are removed. USD rates are fitted on
  train and frozen for all snapshots. This is an aggregated projection of
  the temporal transfer schema in PLAN.md §6.1.
- Bank IDs identify account nodes; Bank and Entity are not separate nodes
  in this first implementation. No labels, Patterns, typology, or hidden
  laundering fields enter the graph.
- Join to existing transaction tables by account_id only after checking
  uniqueness across bank nodes; ambiguous labeled IDs are rejected.
  Existing Option-E labels already exclude globally shared account numbers.
- Only the six features below are implemented; other rows remain planned.
  in_degree/out_degree duplicate unique-counterparty counts in this simple
  graph, so they are not emitted again. No component identifier is emitted.


| Feature | Definition | Unit | Window | Source | Leakage risk | Owner |
|---------|------------|------|--------|--------|---------------|-------|
| in_degree | | | | | | |
| out_degree | | | | | | |
| weighted_in_degree | | | | | | |
| weighted_out_degree | | | | | | |
| unique_inbound_counterparties | Distinct predecessor bank/account nodes | count | observation | network.py | low; cutoff-only topology | A |
| unique_outbound_counterparties | Distinct successor bank/account nodes | count | observation | network.py | low; cutoff-only topology | A |
| unique_all_counterparties | Union of predecessors and successors | count | observation | network.py | low; cutoff-only topology | A |
| degree_ratio | | | | | | |
| fan_imbalance | (outgoing counterparties − incoming counterparties) / (outgoing + incoming); 0 if isolated | ratio -1–1 | observation | network.py | low; cutoff-only topology | A |
| reciprocal_edge_share | Share of unique counterparties present in both incoming and outgoing sets; 0 if isolated (unweighted) | share 0–1 | observation | network.py | low; cutoff-only topology | A |
| two_hop_in_neighborhood_size | | | | | | |
| two_hop_out_neighborhood_size | | | | | | |
| clustering_coefficient | undirected projection | | | | | |
| pagerank | | | | | | |
| betweenness_centrality | or approximation | | | | | |
| closeness_centrality | if meaningful | | | | | |
| component_size | Number of account nodes in the weakly connected component, including the account itself | count | observation | network.py | low; cutoff-only topology | A |
| community_id | non-identifying aggregate | | | | | |
| within_community_edge_share | | | | | | |
| cross_community_edge_share | | | | | | |
| community_bridge_score | participation coefficient | | | | | |
| ego_network_density | | | | | | |
| neighborhood_risk_score | share of neighbors linked to past laundering activity | | | | | |

### Implemented Entity/Bank KG features, E4b (2026-10-17, `src/features/kg.py`)

Computed on the same observation-window Account graph. OWNS and HELD_AT relations have no timestamps, so
they are used only for accounts already observed in the window. Bank IDs are matched with leading zeros
stripped (the accounts file is unpadded). No labels, Patterns or hidden fields are used.

| Feature | Definition | Unit | Leakage risk |
|---------|------------|------|--------------|
| entity_active_account_count | Accounts of the focal account's entity observed in the window | count | low; cutoff-only |
| entity_bank_count | Distinct banks among those accounts | count | low |
| entity_external_counterparty_count | Distinct counterparties of all the entity's observed accounts, excluding its own accounts | count | low |
| same_entity_counterparty_share | Share of the account's counterparties owned by the same entity | share 0-1 | low |
| cross_bank_counterparty_share | Share of counterparties at a different bank | share 0-1 | low |
| counterparty_bank_count | Distinct banks among counterparties | count | low |
| counterparty_entity_count | Distinct entities among counterparties | count | low |
| bank_active_account_count | Observed accounts at the focal account's bank | count | low |

Result: no incremental validation value over the Account graph (`reports/tree_ablation.md`).
