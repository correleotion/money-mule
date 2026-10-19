# AML Investigation Prioritization System

> **Risk-based detection and investigation prioritization of potential money-mule / intermediary accounts in transaction networks.**

---

## 1. Project Overview

**AML Investigation Prioritization System** is a machine-learning and network-analytics project designed to identify and prioritize accounts that exhibit behavioral patterns consistent with **money-mule or intermediary accounts** within money-laundering transaction networks.

The system is **not intended to determine whether an account is definitively a money mule**.

Instead, it acts as an:

> **Investigation Prioritization System**

that assigns accounts a risk score and helps investigators identify which accounts should be reviewed first.

The core idea is to combine:

- Transaction behavior
- Temporal behavior
- Fund-flow patterns
- Network structure
- Typed Knowledge Graph relationships among accounts, owning entities,
  banks, and transactions
- Machine-learning risk scoring
- Explainability

into an account-level intelligence system.

---

# 2. Business Problem

Financial institutions process extremely large volumes of transactions.

Traditional AML systems commonly rely on predefined rules such as:

- unusually large transfers
- rapid movement of funds
- high transaction frequency
- transactions involving known risky entities

These rules may generate a large number of alerts.

The operational problem is therefore not simply:

> "Can we detect suspicious transactions?"

but:

> **"Among thousands or millions of accounts, which accounts should investigators examine first?"**

Money-mule accounts are particularly important because they may act as intermediaries between different parts of a laundering network.

A useful system should therefore help AML teams:

1. identify accounts exhibiting intermediary-like behavior,
2. rank them according to investigation priority,
3. explain why each account received a high risk score,
4. reduce the investigation workload required to find relevant accounts.

---

# 3. Core Research Question

The primary research question is:

> **Can transaction behavior and network structure be used to identify and prioritize accounts exhibiting money-mule-like intermediary behavior in laundering transaction networks?**

Secondary questions include:

- Which behavioral features best distinguish intermediary-like accounts?
- Do network features improve detection compared with transaction features alone?
- Do Entity/Bank Knowledge Graph relationships add useful signal beyond a
  simple Account-to-Account transaction graph?
- Can machine-learning models outperform simple rule-based approaches?
- Can the system produce explanations useful for AML investigators?
- How much more efficiently can investigators discover relevant accounts using model-based ranking?

---

# 4. Important Terminology

## 4.1 Suspicious Transaction

A transaction associated with laundering activity according to the dataset ground truth.

This is a **transaction-level concept**.

---

## 4.2 Suspicious Account

An account involved in suspicious or laundering-related transactions.

However, being involved in laundering activity does **not automatically mean the account is a money mule**.

---

## 4.3 Money-Mule / Intermediary-Like Account

For this project, a money-mule-like account refers to an account exhibiting characteristics consistent with acting as an **intermediary in the movement of suspicious funds**.

Examples may include:

- receiving funds from multiple sources,
- forwarding funds shortly afterward,
- maintaining relatively low balances,
- high inbound/outbound flow similarity,
- interacting with multiple parts of a suspicious network,
- occupying bridge-like positions in transaction graphs.

This definition is operational rather than legal.

---

# 5. Critical Label Limitation

This is one of the most important assumptions in the entire project.

The primary dataset does **not provide an explicit ground-truth label stating:**

```text
money_mule = 1
```

Instead, it provides information about laundering transactions.

Therefore, this project must construct an account-level:

```text
proxy_intermediary_label
```

The proxy label represents accounts whose observed behavior is consistent with an intermediary role within known laundering activity.

It must NEVER be interpreted as verified legal ground truth.

Correct language:

> "Accounts exhibiting money-mule-like intermediary behavior."

Incorrect language:

> "Confirmed money mule accounts."

---

# 6. Proxy Label Design

The proxy-label methodology must be designed carefully because it represents one of the largest methodological risks in the project.

The label should primarily be derived from the **structural role of accounts inside known laundering flows**, rather than simply labeling any account involved in laundering.

Conceptually:

```text
Laundering Transaction Ground Truth
            ↓
Construct Laundering Subgraph
            ↓
Analyze Account Roles
            ↓
Identify Intermediary-Like Accounts
            ↓
proxy_intermediary_label
```

Potential evidence of intermediary behavior includes:

- receiving suspicious funds,
- subsequently sending suspicious funds,
- appearing between upstream and downstream laundering accounts,
- participating in multi-hop laundering paths.

---

# 7. Avoid Circular Labels

A critical requirement is avoiding **label leakage / circular reasoning**.

If a behavioral feature is directly used to define the proxy label, the same feature should not automatically be used as a predictive feature without careful justification.

For example, if the label definition explicitly requires:

```text
out_degree > X
```

and `out_degree` is then used as a model feature, the model may simply learn the labeling rule.

This would produce artificially strong performance without demonstrating useful generalization.

Therefore:

> **Label construction and predictive feature construction must remain conceptually separated whenever possible.**

Any overlap must be explicitly documented and tested through sensitivity or ablation analysis.

---

# 8. Primary Dataset

## IBM AMLworld

The primary dataset is **IBM AMLworld**, a synthetic financial transaction dataset designed for anti-money-laundering research.

It contains large-scale transaction networks with laundering-related ground truth.

The dataset is suitable because it provides:

- transaction-level records,
- account relationships,
- transaction timestamps,
- transaction amounts,
- currencies,
- payment-related information,
- laundering labels,
- network structures representing laundering activity.

The dataset is used as the primary environment for:

- exploratory data analysis,
- proxy-label construction,
- feature engineering,
- model training,
- model evaluation,
- network analysis.

---

# 9. Comparison / Validation Datasets

The project may additionally use:

## Tide

Used as a secondary dataset for comparison or robustness testing.

## AMLGentex

Used as another AML-oriented synthetic dataset for evaluating whether insights generalize beyond a single transaction generator.

The goal is **not necessarily to combine all datasets into one training dataset**.

Instead, secondary datasets may be used for:

- external validation,
- robustness analysis,
- methodological comparison,
- checking whether discovered behavioral patterns are dataset-specific.

---

# 10. Unit of Analysis

The primary prediction unit is:

> **Account**

Raw data exists at the transaction level.

Therefore, the pipeline transforms:

```text
Transactions
      ↓
Account-Level Aggregation
      ↓
Account Feature Table
      ↓
Risk Model
      ↓
Account Risk Ranking
```

Each account ultimately receives:

```text
account_id
risk_score
risk_rank
predicted_risk
explanation
```

---

# 11. Feature Engineering

Feature engineering should capture multiple dimensions of account behavior.

## 11.1 Transaction Features

Examples:

- transaction count
- total incoming amount
- total outgoing amount
- average transaction amount
- median transaction amount
- maximum transaction amount
- amount variance
- inbound transaction count
- outbound transaction count

---

## 11.2 Flow Features

Examples:

```text
inflow
outflow
flow_ratio
net_flow
turnover_ratio
```

A useful conceptual measure is:

```text
flow_similarity =
min(inflow, outflow) / max(inflow, outflow)
```

Accounts acting as intermediaries may receive and redistribute similar amounts of funds.

---

## 11.3 Temporal Features

Potential features include:

- average holding time
- median holding time
- rapid forwarding frequency
- burstiness
- transaction intervals
- transaction velocity
- active-hour distribution
- active-day distribution

These features attempt to capture whether funds move through an account unusually quickly.

---

## 11.4 Counterparty Features

Examples:

- unique incoming counterparties
- unique outgoing counterparties
- counterparty concentration
- counterparty diversity
- repeated counterparty interactions

---

## 11.5 Network and Knowledge Graph Features

Represent transactions as a directed graph:

```text
Account A → Account B
```

Potential network features include:

- in-degree
- out-degree
- weighted degree
- PageRank
- betweenness centrality
- connected-component information
- neighborhood risk
- community membership
- bridge-like behavior

Network features are particularly important because intermediary accounts may be identifiable by their **position within the transaction network**, rather than transaction statistics alone.

The project extends the transaction graph into a lightweight, typed
Knowledge Graph:

```text
(Entity)-[:OWNS]->(Account)
(Account)-[:HELD_AT]->(Bank)
(Account)-[:TRANSFERRED_TO {timestamp, amount, currency, method}]->(Account)
```

This does not change the prediction unit: the model still ranks accounts.
It adds relational context that can produce features such as:

- number of accounts owned by the same entity,
- number and diversity of connected banks,
- cross-bank transaction share,
- two-hop Entity/Bank neighborhood size,
- community-bridge score,
- cross-community edge share,
- relational paths supporting an investigator explanation.

IBM AMLworld provides Bank and Entity identifiers but no bank-branch
identifier. Branch-level nodes and conclusions are therefore outside the
core project unless a separately documented and reliably joinable source is
added. The core implementation uses NetworkX-derived features; Neo4j, graph
embeddings, and GNNs are optional rather than required.

---

# 12. Leakage Prevention

Leakage prevention is a core methodological requirement.

Potential leakage sources include:

- future transactions influencing past predictions,
- laundering labels leaking into features,
- proxy-label rules appearing directly as features,
- the same network structures appearing across train and test sets,
- aggregation over periods extending beyond prediction time.
- adding `Is Laundering`, pattern typology, laundering-attempt membership,
  proxy-label status, or human-audit results to the feature graph.

For every prediction cutoff, the Knowledge Graph must be rebuilt or filtered
to contain only relationships and properties observable by that time. A graph
built from the full dataset must not be used to derive earlier features.

Where possible, evaluation should use:

> **Time-based splitting**

rather than only random splitting.

Conceptually:

```text
Past → Train
Future → Validation/Test
```

All account features for a prediction point must be constructed only from information available before that point.

---

# 13. Modeling Strategy

The project should begin with simple baselines before using complex models.

## Baseline

### Logistic Regression

Purpose:

- interpretable baseline,
- verify whether the signal exists,
- establish minimum performance.

---

## Tree-Based Models

Potential models:

### Random Forest

Useful for nonlinear relationships and feature importance.

### LightGBM / XGBoost

Primary candidates for high-performance tabular modeling.

Advantages:

- strong performance on structured data,
- nonlinear interactions,
- handling of heterogeneous features,
- compatible with SHAP explanations.

Deep learning is **not required** unless experiments demonstrate a clear reason for using it.

---

# 14. Class Imbalance

Money-mule-like accounts are expected to represent a small minority of accounts.

Therefore, raw accuracy is not an appropriate primary metric.

The project should consider:

- class weighting,
- threshold optimization,
- careful sampling,
- ranking-based evaluation.

Synthetic oversampling methods should be used cautiously because transaction-network data has structural relationships that may not be preserved by naive oversampling.

---

# 15. Evaluation Metrics

## 15.1 PR-AUC

Primary classification metric.

Preferred over accuracy when the positive class is rare.

---

## 15.2 Precision@K

Measures how many true proxy-positive accounts appear among the top K accounts recommended for investigation.

Example:

```text
Precision@100
```

asks:

> Among the 100 highest-risk accounts, how many satisfy the proxy intermediary definition?

---

## 15.3 Recall@K

Measures how many proxy-positive accounts are captured within the investigation budget.

---

## 15.4 Lift@K

One of the most important business-oriented metrics.

Conceptually:

```text
Lift@K =
Precision@K / Base Positive Rate
```

Example:

If only 1% of accounts are proxy-positive but 20% of the top-ranked accounts are proxy-positive:

```text
Lift = 20x
```

This means investigators searching the model-ranked accounts are approximately twenty times more likely to encounter relevant accounts than random investigation.

---

# 16. Business Evaluation

The system should be evaluated as an **investigation prioritization system**, not merely as a classifier.

Assume investigators can review only:

```text
K accounts/day
```

Compare:

### Random Review

```text
Random K accounts
```

### Rule-Based Review

```text
Accounts selected by AML heuristic
```

### ML-Based Review

```text
Top K accounts by risk score
```

Then measure:

```text
Relevant accounts discovered
Precision@K
Recall@K
Lift@K
```

This connects machine-learning performance directly to AML investigation capacity.

---

# 17. Explainability

A high risk score alone is insufficient for an investigation-support system.

Each prediction should include explanations.

Primary approach:

## SHAP

Possible output:

```text
Account: X123
Risk Score: 0.87

Top Risk Drivers:
1. High rapid-forwarding frequency
2. High inflow/outflow similarity
3. Large number of outgoing counterparties
4. High network betweenness
```

The objective is to answer:

> "Why should an investigator inspect this account?"

---

# 18. Final System Concept

The complete system can be viewed as:

```text
Transaction Data
       ↓
Data Cleaning
       ↓
Account Aggregation
       ↓
Transaction Features
Temporal Features
Flow Features
Transaction-Network Features
Entity/Bank Knowledge Graph Features
       ↓
ML Risk Model
       ↓
Risk Score
       ↓
Account Ranking
       ↓
SHAP Explanation
       ↓
Investigation Dashboard
```

---

# 19. Dashboard

The final prototype may contain an AML investigation dashboard.

Possible components:

## Risk Queue

```text
Rank | Account | Risk Score | Key Reason
```

## Account Profile

- transaction statistics
- flow behavior
- temporal behavior
- major counterparties

## Network View

Display:

```text
upstream accounts
        ↓
target account
        ↓
downstream accounts
```

Where available before the prediction cutoff, the view may also show typed
`OWNS`, `HELD_AT`, and `TRANSFERRED_TO` paths so investigators can understand
how the target account relates to entities, banks, and counterparties.

## Explanation Panel

Display SHAP-based risk drivers.

The dashboard is intended to demonstrate how the analytical system could support real investigation workflows.

---

# 20. Seven-Week Development Plan

## Week 1 — Data Understanding & EDA

Goals:

- acquire IBM AMLworld,
- understand schema,
- inspect laundering labels,
- analyze class distribution,
- inspect transaction behavior,
- construct initial transaction graph.

Deliverables:

```text
EDA notebook
dataset documentation
initial graph statistics
```

---

## Week 2 — Proxy Label Construction

Goals:

- construct laundering subgraph,
- define intermediary behavior,
- create `proxy_intermediary_label`,
- inspect positive accounts,
- validate label logic,
- perform sensitivity analysis.

Deliverables:

```text
labeling methodology
proxy label dataset
label validation report
```

This is a **critical milestone**.

Do not proceed blindly to modeling until the proxy-label methodology is defensible.

---

## Week 3 — Feature Engineering

Create:

- transaction features,
- flow features,
- temporal features,
- counterparty features,
- network features.
- Knowledge Graph schema and Entity/Bank relational features.

Deliverable:

```text
account_features.parquet
```

---

## Week 4 — Modeling

Train:

```text
Logistic Regression
Random Forest
LightGBM / XGBoost
```

Evaluate:

```text
PR-AUC
Precision@K
Recall@K
Lift@K
```

Deliverables:

```text
trained models
model comparison
evaluation results
```

---

## Week 5 — Network Intelligence & Explainability

Implement:

- network analysis,
- Knowledge Graph analysis and relational reason paths,
- SHAP explanations,
- account-level investigation profiles,
- case studies of high-risk accounts.

Deliverables:

```text
network analysis
SHAP analysis
investigation case studies
```

---

## Week 6 — Robustness & Validation

Perform:

- time-based validation,
- feature ablation,
- proxy-label sensitivity tests,
- dataset comparison where possible.

Important ablation:

```text
Transaction Features Only
        vs
Transaction + Temporal
        vs
Transaction + Temporal + Account Transaction Network
        vs
Transaction + Temporal + Account Transaction Network
        + Entity/Bank Knowledge Graph
```

This determines separately whether transaction topology and heterogeneous
Knowledge Graph relationships add predictive value.

---

## Week 7 — Productization & Presentation

Build:

- risk-ranking pipeline,
- investigation dashboard,
- final visualizations,
- research report,
- presentation/demo.

Final deliverables:

```text
Risk Scoring System
Investigation Dashboard
Research Report
Presentation
Reproducible Repository
```

---

# 21. Suggested Repository Structure

> **Superseded.** The structure below was the original suggestion; the
> repo actually implements `PLAN.md` Section 16's layout instead (see
> `README.md` "Repository layout" for the accurate, current structure —
> e.g. the dashboard lives at `app/streamlit_app.py`, not `dashboard/`,
> and there is no top-level `models/` directory). Kept here only for
> historical context.

```text
money-mule-intelligence/
│
├── concept.md
├── README.md
├── requirements.txt
│
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
│
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_proxy_label.ipynb
│   ├── 03_feature_engineering.ipynb
│   ├── 04_modeling.ipynb
│   └── 05_evaluation.ipynb
│
├── src/
│   ├── data/
│   ├── features/
│   ├── labeling/
│   ├── models/
│   ├── network/
│   └── evaluation/
│
├── dashboard/
│
├── models/
│
├── reports/
│   ├── figures/
│   └── results/
│
└── tests/
```

---

# 22. Project Principles

Any AI assistant or developer working on this repository should follow these principles.

### Principle 1 — Do Not Overclaim

Never describe proxy-positive accounts as confirmed money mules.

Use:

```text
money-mule-like
intermediary-like
proxy-positive
high-risk account
```

---

### Principle 2 — Prevent Leakage

Always ask:

> "Would this information actually be available at prediction time?"

---

### Principle 3 — Avoid Circular Prediction

The model must learn meaningful behavioral patterns rather than simply reconstructing the proxy-label rules.

---

### Principle 4 — Business Metrics Matter

Do not optimize only for statistical metrics.

Prioritize:

```text
PR-AUC
Precision@K
Recall@K
Lift@K
```

because investigation capacity is limited.

---

### Principle 5 — Start Simple

Always establish interpretable baselines before adding complexity.

---

### Principle 6 — Explain Predictions

Every high-risk account should have understandable reasons supporting its ranking.

---

### Principle 7 — Reproducibility

Data processing, label construction, feature engineering, training, and evaluation should be reproducible from code.

Avoid undocumented manual transformations.

---

# 23. What This Project Is NOT

This project is **not**:

- a legal determination system,
- an automatic account-blocking system,
- a production AML replacement,
- a system for accusing individuals of criminal activity,
- a transaction-only fraud detector,
- a generic anomaly-detection project.

It is:

> **An account-level AML intelligence and investigation-prioritization research system focused on identifying intermediary-like behavior within transaction networks.**

---

# 24. Expected Final Outcome

The final system should be capable of transforming raw transaction data into a ranked investigation queue:

```text
Raw Transactions
        ↓
Behavior + Transaction-Network + Knowledge Graph Intelligence
        ↓
Account Risk Model
        ↓
Risk Ranking
        ↓
Explainable Investigation Queue
```

The central measure of success is not simply whether the model predicts a proxy label accurately.

The more important question is:

> **Can the system help investigators find relevant intermediary-like accounts substantially faster than random or simple rule-based investigation?**

If the answer can be demonstrated quantitatively through metrics such as **Precision@K, Recall@K, and Lift@K**, the project provides both research value and a clear practical AML use case.
