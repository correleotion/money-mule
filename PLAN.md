# AML Investigation Prioritization System — Execution Plan

> Detailed, execution-ready plan derived from the project's Google Doc.
> See `CONCEPT.md` for the high-level project overview. This document is
> the operational plan: gates, typologies, ablations, metrics, deliverables.

---

## 1. Objective

Rank accounts resembling money-mule intermediaries using transaction
behavior, temporal patterns, transaction-network structure, and typed
Knowledge Graph relationships among accounts, entities, and banks, to
support (not replace) investigator decision-making. The system produces a
**proxy-positive** risk ranking, never a confirmed money-mule
determination.

## 2. Core Research Questions

1. Can typology-derived intermediary roles be extracted from laundering
   subgraphs without circularity (label construction independent of
   predictive features)?
2. Do temporal/behavioral features improve rare-event ranking beyond
   transaction aggregates alone?
3. Do transaction-network features add incremental predictive value?
4. Do Entity/Bank Knowledge Graph relationships add value beyond an
   Account-to-Account transaction graph?
5. Which model best balances performance and interpretability under a
   fixed investigator review capacity?

---

## 3. Dataset Strategy

**Decision order:**

1. **Primary: IBM AMLworld** (NeurIPS 2023 benchmark) — subject to the
   Week 1 validation gate (Section 4).
2. **Fallback 1: Tide** — if IBM AMLworld fails the gate, run the same
   gate on Tide, capped at **2 working days**.
3. **Fallback 2: AMLGentex** — if Tide also fails.
4. **Last resort:** if all three fail, reframe the target to
   *suspicious-account ranking* and drop mule-specific claims entirely.

Tide/AMLGentex may otherwise be used for external validation/robustness,
not necessarily merged into the primary training set.

See `docs/dataset_landscape.md` for verified sources/citations on every
dataset considered (IBM, Tide, AMLGentex, TransXion, and others surveyed
but not planned for use).

**Status (2026-08-31): HI-Small and LI-Small variants of IBM AMLworld
downloaded** from Kaggle (`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`,
CDLA-Sharing-1.0 license) into `data/raw/`. Schema, typology labels (8
confirmed: fan-out, fan-in, gather-scatter, scatter-gather, cycle, random,
bipartite, stack), and laundering rates match the source paper — see
`docs/data_catalog.yml` and `docs/data_dictionary.md`. Medium/Large variants
(31-180M transactions each) are available on Kaggle but not yet downloaded;
pull on demand if Small-scale results warrant it.

**Update (2026-09-28): Week 1 validation gate PASSED for the primary
HI-Small dataset.** `src/data/validate.py` and `src/data/parse_patterns.py`
implement checklist items 1-9 as automated checks. Item 10 was completed by
human reviewer Phakpoom on a stratified 40-attempt HI-Small sample (five per
typology): 40 agreements, 0 disagreements, and 0 label corrections. LI-Small
passes automated items 1-9 and remains the secondary robustness dataset; it
was not included in this manual review pack. See `reports/dataset_gate.md`
for full evidence. Proceeding to Week 2 proxy-label and feature work.

---

## 4. Week 1 Dataset Validation Gate (mandatory, blocking)

Owner: dataset lead. Must complete by end of Week 1 and write results to
`reports/dataset_gate.md` as a pass/fail checklist covering:

1. **Access** — dataset obtainable and licensed for use.
2. **Schema** — transaction schema documented (accounts, timestamps,
   amounts, currency, type/channel, laundering label).
3. **Graph recoverability** — a directed transaction graph can be built
   from the raw data.
4. **Time recoverability** — timestamps are granular/reliable enough for
   temporal ordering and windowing.
5. **Pattern recoverability** — known laundering typologies (scatter-gather,
   gather-scatter, cycles) can be identified in the labeled subgraphs.
6. **Role recoverability** — intermediary-like accounts can be
   distinguished from source/destination accounts within those patterns.
7. **Negative semantics** — it is possible to define a defensible set of
   non-intermediary (negative/unknown) accounts.
8. **Scale** — dataset size is workable within the project's compute/time
   budget.
9. **Leakage feasibility** — features can be constructed strictly from
   pre-cutoff information; no unavoidable future leakage.
10. **Sanity audit** — manual audit of 40 flagged subgraphs (five attempts
    per typology) confirms the labels behave as expected.

**Gate rule:** "Intermediary proxy accounts can be recovered from laundering
subgraphs with reproducible, defensible rules." If not achievable on IBM
AMLworld, proceed per the fallback order in Section 3.

---

## 5. Target Construction — Proxy Label

### 5.1 Typology-based intermediary definition

Proxy-positive accounts are derived from **known laundering subgraphs**,
not from arbitrary behavioral thresholds. Intermediary roles are defined
structurally within these typologies:

- **Scatter-gather** — funds fan out from one source to many accounts,
  then re-converge to a destination; intermediaries are the fan-out/fan-in
  nodes.
- **Gather-scatter** — funds converge from many sources into one account,
  then fan out again; the convergence account is the intermediary.
- **Cycles** — funds move through a closed loop of accounts; all
  non-origin accounts in the cycle are candidate intermediaries.

Requirements for a positive label:
- Account **receives** suspicious funds and **subsequently forwards** them
  (temporal ordering enforced — inflow strictly precedes outflow).
- Account occupies a **role-clear** position between upstream and
  downstream laundering accounts (not merely present in a laundering
  transaction).

### 5.2 Avoiding circularity

- **Label-only zone**: rules used to construct the proxy label (e.g. "forwards
  ≥X% within Δt") live in `src/labels/build_proxy.py` and
  `docs/labeling_protocol.md` only.
- **Feature pipeline**: predictive features live in `src/features/*` and
  must not directly re-encode the label rule.
- Any unavoidable overlap must be documented in
  `docs/labeling_protocol.md` and tested via ablation **E5** (Section 7).

---

## 6. Feature Engineering

Four feature sets, each documented in full in `docs/feature_dictionary.md`
(name, definition, unit, window, source, leakage risk, owner):

1. **Transaction features** — counts, totals/mean/median/max/std of
   inbound/outbound, net flow, inbound/outbound ratio, type/channel
   proportions, currency mix, rounded-amount share, value quantiles.
2. **Temporal features** — velocity (per hour/day), burst windows
   (10min/1h/24h max), inter-arrival stats, burstiness score, active
   hours/days, night/weekend share, recency, time-of-day entropy, recent
   vs. earlier window drift.
3. **Behavioral / pass-through features** — inflow/outflow ratio,
   pass-through ratio within Δt, holding-time distribution, fraction
   forwarded within 10min/1h/24h, retained amount after matched
   inflow-outflow, fan-in-to-fan-out sequencing, balance-proxy volatility,
   new-counterparty rate/churn, dormancy-to-burst indicator, near-equal
   split/consolidation behavior.
4. **Network and Knowledge Graph features** — in/out degree (weighted + unweighted), unique
   counterparties, degree ratio/fan imbalance, reciprocal-edge share,
   two-hop neighborhood size, clustering coefficient, PageRank,
   betweenness (or approximation), closeness, component size, community
   ID + within/cross-community edge share, community-bridge score,
   ego-network density, ownership concentration, bank diversity,
   cross-bank transfer share, Entity/Bank two-hop relationships, and
   neighborhood risk based only on labels genuinely available before the
   prediction cutoff.

All feature windows must end at or before the account's prediction cutoff
(Section 8).

### 6.1 Knowledge Graph schema and scope

Knowledge Graph is an extension of the existing network-feature plan, not
a new prediction target or a replacement for supervised ML. The core graph
is a temporal, directed, heterogeneous property graph:

```text
(Entity)-[:OWNS]->(Account)
(Account)-[:HELD_AT]->(Bank)
(Account)-[:TRANSFERRED_TO {
  timestamp, amount_paid, payment_currency,
  amount_received, receiving_currency, payment_format
}]->(Account)
```

- **Node types:** `Account`, `Entity`, `Bank`.
- **Relationship types:** `OWNS`, `HELD_AT`, `TRANSFERRED_TO`.
- Repeated transfers remain separate temporal edges (for example, a
  `networkx.MultiDiGraph`) rather than being collapsed before temporal
  features are computed. Aggregated graph projections may then be derived
  for PageRank, centrality, community, and account-level ML features.
- `Transaction` may be reified as a node for visualization or query
  provenance, but doing so must preserve the same observable information
  and must not change the account-level prediction target.
- HI-Small contains Bank IDs/names but **does not contain bank-branch
  identifiers**. Branch nodes or branch-level claims are out of scope unless
  a separately documented, joinable source is acquired; branch values must
  never be inferred or fabricated.
- The initial implementation uses NetworkX and materialized account-level
  features. A graph database is optional and is not required for the core
  deliverable. GNN/graph embeddings remain E9 stretch work.

---

## 7. Ablation Matrix (E0–E9)

| Exp | Features | Purpose | Status |
|-----|----------|---------|--------|
| E0 | Prevalence / random | Floor baseline | Core |
| E1 | One transparent rule | Operational baseline | Core |
| E2 | Transaction aggregates | Tabular baseline | Core |
| E3 | Transaction + temporal/behavioral | Test H1 (temporal adds value) | Core |
| E4a | E3 + Account-to-Account transaction-network features | Test whether transaction topology adds value | Core |
| E4b | E4a + Entity/Bank Knowledge Graph features | Test whether heterogeneous relations add value beyond the transaction graph | Core |
| E5 | E4b excluding label-rule-adjacent features | Circularity check | Core |
| E6 | E4b with alternative proxy-label definition | Label robustness | Core |
| E7 | PU bagging | Contaminated-negative sensitivity | Optional |
| E8 | Anomaly ranking (unsupervised) | Label-free comparison | Optional |
| E9 | GNN | Learned graph representation | Stretch |

Run E2–E5 for Logistic Regression and the best tree model. Random Forest
may be evaluated on E4b plus one smaller ablation if compute is
constrained.

The key Knowledge Graph comparison is `E3 -> E4a -> E4b`. Report the
incremental change with confidence intervals; do not claim that Knowledge
Graph helps unless E4b improves the frozen evaluation metrics consistently.

---

## 8. Leakage Prevention & Temporal Splitting

- **Cutoff discipline**: every feature for an account at prediction time
  `t` must satisfy `max(feature_transaction_time) <= t`.
- **Graph cutoff discipline**: every edge and node property used by a
  prediction must have been observable by `t`; never construct a full-period
  graph and then split its derived features afterward.
- **Forbidden graph inputs**: `Is Laundering`, laundering-attempt ID,
  typology, Option-B status, human-audit color/status, and any future label
  must not appear as graph properties, relationships, embeddings, or model
  features. They remain label/evaluation metadata only.
- **Neighborhood-risk discipline**: neighbor labels may be used only when
  they represent prior, historically available outcomes. Evaluate this
  feature separately in E5; otherwise exclude it from the deployable set.
- **Embargo/gap** between train/validation/test partitions when
  observation windows could overlap.
- **Label-shuffle test**: shuffling labels must collapse model
  performance — used as an automated leakage sanity check
  (`tests/test_feature_cutoffs.py`, `tests/test_splits.py`).
- Model selection: optimize validation PR-AUC, choose an operating point
  using validation K, evaluate the frozen test set **once**.

---

## 9. Modeling Strategy

1. **Logistic Regression** — interpretable baseline.
2. **Random Forest** — nonlinear baseline, feature importance.
3. **LightGBM / XGBoost** — primary high-performance candidates.
4. **GNN** — stretch goal only (E9), not required for core deliverables.

---

## 10. Evaluation Metrics

- **PR-AUC** — primary metric (rare positive class), reported with
  bootstrap 95% confidence intervals.
- **Precision@K / Recall@K** — for multiple K values matched to
  investigator capacity (~25–100 accounts/period).
- **Lift@K** — precision@K vs. base positive rate; primary
  business-facing metric.
- **Capacity simulation** — compare Random vs. Rule-based vs. ML ranking
  under a fixed review budget, by period and by typology.

---

## 11. Robustness Checks

Across: random seeds, observation windows, alternative label definitions,
excluded rule-adjacent features (E5), temporal periods, typologies, class
weights, top-K sensitivity, and the label-shuffle test.

---

## 12. Explainability

- **SHAP** — summary plots + per-account waterfall explanations.
- Reason codes per alert (top risk drivers in plain language).
- Ego-network visualization per flagged account (upstream/downstream),
  including relevant Entity/Bank paths when they are observable.
- Counterexample analysis: high-scoring negatives, missed positives.

---

## 13. Deliverables

- `reports/dataset_gate.md` — 10-item pass/fail checklist (Section 4).
- `docs/data_catalog.yml` — immutable raw-data snapshot metadata.
- EDA artifacts: data-quality table, temporal activity plot,
  amount/count distributions, degree/counterparty distributions, positive
  prevalence by time and typology, ≥5 annotated laundering-subgraph
  diagrams, one-page EDA decision memo (`reports/eda_decisions.md`).
- Documented Knowledge Graph schema plus graph-feature lineage;
  `docs/feature_dictionary.md`, `docs/labeling_protocol.md`,
  `docs/leakage_controls.md`, `docs/model_card.md`.
- Feature-lineage table; documented train/validation/test splits with
  embargo; experiment log with seeds + confidence intervals
  (`reports/experiment_results.csv`).
- SHAP explanations, confusion matrix, score distribution.
- PR-AUC (with CIs), Precision@K/Recall@K/Lift@K, capacity-simulation
  results, robustness-check results (Section 11).
- **Streamlit dashboard** (`app/streamlit_app.py`) or static screenshots:
  alert queue, account profile, network explorer, transaction timeline,
  portfolio monitoring view, limitations panel.
- **Final report** (`reports/final_report.md`) with explicit limitations
  and governance warnings.
- **Slide deck** (`slides/`).
- Reproducible code repository with tests (`tests/`) and documentation.

---

## 14. Ethics / Limitations (must appear in report + dashboard)

> "Research prototype using synthetic data and proxy labels. A high score
> indicates similarity to simulated suspicious intermediary behavior; it
> does not establish that an account or person is a money mule or has
> committed wrongdoing. Human review is required."

Operational framing example that **is** defensible:
> "The model surfaces 18 proxy-positive accounts in 100 reviews versus 2
> under random ranking."

Framing that is **not** defensible without real operational validation:
> "The bank will prevent $X of laundering."

---

## 15. Phase / Week Plan

| Week | Focus | Key deliverables |
|------|-------|-------------------|
| 1 | Dataset validation gate + EDA start | `reports/dataset_gate.md`, initial graph stats |
| 2 | EDA completion + target/label construction | `docs/labeling_protocol.md`, proxy label dataset, subgraph diagrams |
| 3 | Feature engineering + Knowledge Graph construction | documented graph schema, `docs/feature_dictionary.md` filled in, `account_features.parquet` |
| 4 | Modeling (Logistic Regression, Random Forest, start LightGBM) | trained baselines, E0–E3 results |
| 5 | Modeling completion + network/KG intelligence + explainability | E4a/E4b–E6 results, SHAP analysis, relational case studies |
| 6 | Robustness & validation | E7–E9 (as feasible), robustness-check report, dataset comparison |
| 7 | Productization & presentation | dashboard, final report, slide deck, repo cleanup |

This reconciles with `CONCEPT.md` Section 20 (same 7-week shape); this
document is the authoritative execution-level detail.

---

## 16. Repository Structure

See the scaffold created in this repo (`configs/`, `data/`, `docs/`,
`notebooks/`, `src/`, `app/`, `tests/`, `reports/`, `slides/`,
`pyproject.toml`). Layout mirrors this plan's module responsibilities
1:1 (e.g. `src/labels/build_proxy.py` implements Section 5,
`src/evaluation/capacity.py` implements Section 10's capacity simulation).

---

## 17. Team & Ownership (4-person team)

Roles are split along the pipeline stages in this plan, not by sprint,
since the stages have real dependencies (labels must exist before most
feature work can be validated; features must exist before modeling).

| Person | Role | Owns |
|--------|------|------|
| **A — Data & Labeling Lead** | Runs the Week 1 validation gate; builds the proxy label from laundering-subgraph typologies | `src/data/`, `src/labels/`, `docs/labeling_protocol.md`, `reports/dataset_gate.md` |
| **B — Feature Engineer** | Builds transaction, temporal, behavioral, transaction-network, and Entity/Bank Knowledge Graph features | `src/features/`, `docs/feature_dictionary.md` |
| **C — Modeling & Evaluation** | Trains models, runs the E0-E9 ablation matrix, computes metrics | `src/models/`, `src/evaluation/` |
| **D — Explainability & Product** | SHAP explanations, dashboard, robustness suite, final report | `src/visualization/`, `app/streamlit_app.py`, `docs/model_card.md`, `reports/final_report.md` |
| **Team lead** | Owns `PLAN.md` and `reports/dataset_gate.md` as source of truth; unblocks the team; enforces Section 5/7 (no label-feature circularity) | cross-cutting |

### Week-by-week critical path

```text
Week 1  A: dataset validation gate (BLOCKING — everyone else waits on this)
        B, C, D: env setup, paper/dataset read-up, dashboard mockup
Week 2  A: proxy label + >=5 annotated subgraph diagrams
        B: start transaction + temporal features (does not need the label)
Week 3  B: finish feature sets + Knowledge Graph schema -> docs/feature_dictionary.md complete
        C: start baselines E0-E2 (needs label from A + first features from B)
Week 4  C: E3-E4a/E4b (core model and Knowledge Graph comparison)
        D: dashboard skeleton (can start in parallel, doesn't need final model)
Week 5  C: E5 (circularity check) + E6 (label robustness)
        D: SHAP explanations, case studies
Week 6  D: full robustness suite (Section 11)
        A: supports label-sensitivity checks D needs for E6/robustness
Week 7  All: assemble dashboard, final report, slide deck
```

### Risks the team lead should actively watch

1. **Week 1 is a hard bottleneck.** If A doesn't clear the gate in Week 1,
   the whole team slips — the fallback rule (Tide, capped at 2 working
   days, per Section 3) exists precisely so this doesn't cascade
   uncontrolled.
2. **A and B must sync weekly** on which behavioral signals are
   label-defining vs. predictive (Section 5.2 / Section 7's E5). This is
   the most likely place circular labeling creeps in silently.
3. **C freezes the test set exactly once**, at the end (Section 8). No
   one — including the team lead — should look at test-set scores before
   that freeze point.
4. **B and C must prevent graph leakage.** Graph construction is performed
   independently inside each time cutoff. Ground-truth pattern, typology,
   human-audit, and future-neighbor labels never enter the feature graph.

---

## 18. Stretch Goal: Cross-Benchmark Evaluation (TransXion)

**Not part of the core 7-week deliverable.** Evaluated and explicitly
deferred to a timeboxed spike so it cannot silently consume the team's
schedule buffer.

### Why it was considered

TransXion (KDD '26, `github.com/chaos-max/TransXion`, ~3M transactions /
50K entities, profile-conditioned anomalies) is positioned by its authors
as a harder benchmark than template-driven generators like IBM AMLworld —
useful as a generalization test ("does the model learn real mule behavior
or just overfit IBM's injection templates?"). Other newer options
considered and also deferred: AMLNet (2025), Elliptic2 (2024), SAML-D
(2023).

### Why it is not the primary dataset

Released April 2026 with no tutorials, baseline code, Kaggle notebooks, or
community Q&A — every integration problem must be debugged from the paper
and source alone. For a 4-person, 7-week team where Week 1 is already the
critical-path bottleneck (Section 17), that risk profile is incompatible
with the core deliverable. IBM AMLworld remains the sole dataset for all
of Sections 1-17.

### Timeboxed spike — run only after core baselines exist (Week 5-6 earliest)

1. Assign to whichever team member is **not** on the Week 1-4 critical
   path (not A, since A owns the blocking gate).
2. **Hard timebox: 1 working day.** Clone the repo, determine whether it
   ships pre-generated data or requires running its 3-stage generator
   (normal backbone -> anomaly synthesis -> profile embedding), and
   attempt to produce a usable transaction file.
3. **Exit criteria — decide within that 1 day, no extension:**
   - **Pass** (data obtained, schema readable): proceed to the adaptation
     work below, on top of whatever schedule slack exists after core
     deliverables.
   - **Fail** (generator broken, dependency/CUDA issues, or unclear after
     1 day): stop immediately. Document the attempt and outcome in
     `reports/final_report.md` as a "future work" note. Do not spend
     further time on it.

### If the spike passes: adaptation work required (do not shortcut this)

- **Schema adapter**: unify to `tx_id, sender_id, receiver_id, amount,
  timestamp, label, dataset_source` before any feature code sees either
  dataset. Every feature in `docs/feature_dictionary.md` must be
  computable identically on both sources.
- **Label redefinition**: IBM's ground truth is pattern-injection
  ("this transaction is in a fan-out pattern"); TransXion's is
  profile-deviation ("this transaction is out-of-character for this
  entity's demographic/behavioral profile"). The proxy-label rule in
  `docs/labeling_protocol.md` does **not** transfer as-is — treat this as
  a genuinely different labeling protocol, not a reformatting exercise.
- **Profile features decision**: TransXion's demographic/socioeconomic
  features have no IBM equivalent. Using them breaks apples-to-apples
  comparison; excluding them discards TransXion's main point of
  difference. Decide explicitly and document the choice.
- **Cross-benchmark evaluation** (the actual payoff): train on IBM, test
  on TransXion, and vice versa. Expect a performance drop on TransXion —
  that drop, if it appears, is the novelty result: evidence that a model
  overfit to template-injected patterns fails to generalize to
  profile-conditioned anomalies. Write this up regardless of outcome —
  a null result here is still a defensible finding.
- **Class imbalance mismatch**: TransXion's positive rate will differ from
  IBM HI/LI (~0.1%) — do not assume the same thresholds/class weights
  transfer.

### Hard constraint

If at any point this spike is pulling focus from Sections 1-16's core
deliverables, the team lead stops it — the core pipeline, dashboard, and
report are the deliverable; this is not.
