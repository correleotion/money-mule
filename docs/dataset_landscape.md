# Dataset Landscape

Every AML/money-laundering dataset surveyed during project planning, with
verified sources. **IBM AMLworld is the only one in active use** (see
`docs/data_catalog.yml` for the downloaded snapshot's provenance/checksums).
Everything else here is either a documented fallback (`PLAN.md` Section 3)
or a deferred stretch goal (`PLAN.md` Section 18) — kept here so the choice
is traceable and doesn't need re-researching later.

## In use

### IBM AMLworld — primary dataset

- Paper: Altman, Egressy, et al., "Realistic Synthetic Financial
  Transactions for Anti-Money Laundering Models," NeurIPS 2023 Datasets &
  Benchmarks. [arXiv:2306.16424](https://arxiv.org/abs/2306.16424)
- Official repo (points to the actual data): [github.com/IBM/AML-Data](https://github.com/IBM/AML-Data)
- Data (recommended mirror, used by this project): [Kaggle — ealtman2019/ibm-transactions-for-anti-money-laundering-aml](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml)
- Data (original): [IBM Box](https://ibm.box.com/v/AML-Anti-Money-Laundering-Data)
- License: CDLA-Sharing-1.0
- 6 variants (HI/LI x Small/Medium/Large); HI-Small + LI-Small downloaded
  — see `docs/data_catalog.yml`.

## Documented fallbacks (`PLAN.md` Section 3)

### Tide — fallback 1

- Paper: "Tide: A Customisable Dataset Generator for Anti-Money
  Laundering Research." [arXiv:2603.01863](https://arxiv.org/pdf/2603.01863)
- What it adds over IBM: models **temporal dynamics** (timing/frequency of
  laundering patterns), not just static graph structure. Ships 2
  reference datasets: LI (0.10% illicit), HI (0.19% illicit).
- License: CC BY 4.0.
- Not downloaded. Use only if IBM AMLworld fails the Week 1 validation
  gate (`PLAN.md` Section 4), capped at 2 working days of evaluation.

### AMLGentex — fallback 2

- Paper: Östman, Callisen, et al., "AMLgentex: Mobilizing Data-Driven
  Research to Combat Money Laundering." [arXiv:2506.13989](https://arxiv.org/abs/2506.13989)
- What it adds over IBM: deliberately models **partial observability,
  uncertain/noisy labels, and controllable class imbalance** — IBM's
  labels are unrealistically complete by comparison. Includes
  country-specific configurable datasets.
- Not downloaded. Use only if both IBM and Tide fail the gate.

## Deferred stretch goal (`PLAN.md` Section 18)

### TransXion

- Repo: [github.com/chaos-max/TransXion](https://github.com/chaos-max/TransXion)
- KDD 2026. ~3M transactions, 50K entities, each with a real
  demographic/behavioral profile.
- What's different: labels **profile-deviation** ("out-of-character"
  behavior for a given entity), not pattern-injection like IBM/Tide/
  SAML-D/AMLGentex/AMLNet. Positioned by its authors as a harder
  generalization test.
- License: CC BY-NC-ND 4.0.
- Status: timeboxed 1-day spike only, earliest Week 5-6, with explicit
  pass/fail exit criteria — see `PLAN.md` Section 18. Not a core
  dependency.

## Surveyed, not planned for use

Listed for reference only — no current role in this project.

| Dataset | Source | What it is |
|---------|--------|------------|
| SAML-D | Oztas et al., IEEE ICEBE 2023. [IEEE Xplore](https://ieeexplore.ieee.org/document/10356193/) · [Kaggle](https://www.kaggle.com/datasets/berkanoztas/synthetic-transaction-monitoring-dataset-aml) | Synthetic, 12 features, 28 typologies (broader than IBM's 8), includes geographic/high-risk-country signals. |
| AMLNet | Huda et al., Expert Systems with Applications, 2025. [arXiv:2509.11595](https://arxiv.org/abs/2509.11595) · [Zenodo](https://zenodo.org/records/16736515) | Synthetic, ~1.09M transactions, 0.16% illicit, generated to align with AUSTRAC (Australian regulator) rules. |
| Elliptic2 | Bellei et al., 2024. [arXiv:2404.19109](https://arxiv.org/abs/2404.19109) · [Kaggle](https://www.kaggle.com/datasets/ellipticco/elliptic2-data-set) | **Real** Bitcoin blockchain data (not synthetic) — 122K labeled subgraphs from a 49M-node/196M-edge background graph, focused on "peeling chain" (crypto smurfing) patterns. |
| Elliptic1 (2019), PaySim (2016), Berka (1999) | Pre-2023, not individually re-verified for this project | Older / different-domain datasets (Bitcoin, mobile-money simulation, real Czech bank data respectively); not considered further. |

## Two axes that actually distinguish these datasets

1. **Synthetic vs. real**: IBM, Tide, AMLGentex, SAML-D, AMLNet, TransXion
   are all synthetic; Elliptic1/2 and Berka are real transaction data.
2. **How "suspicious" is defined**: IBM/Tide/SAML-D/AMLGentex/AMLNet use
   **pattern injection** (a known laundering structure is inserted into
   the graph); TransXion uses **profile deviation** (a transaction is
   flagged for breaking the entity's own established behavior). This is
   also the crux of TransXion's critique of template-driven benchmarks
   like IBM AMLworld — see `PLAN.md` Section 18.
