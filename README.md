# AML Investigation Prioritization System

Risk-based detection and investigation prioritization of potential
money-mule / intermediary accounts in transaction networks.

- **Concept overview**: [`CONCEPT.md`](CONCEPT.md)
- **Execution plan** (dataset gate, ablation matrix, metrics, deliverables,
  week-by-week): [`PLAN.md`](PLAN.md)
- **Team update (2026-10-30)**: [`reports/team_update_2026-10-30.md`](reports/team_update_2026-10-30.md)
- **Agent/contributor context**: [`CLAUDE.md`](CLAUDE.md)

## Status

Week 1 validation and the 40-attempt HI-Small human audit are complete. Week
2 proxy-label construction is in progress.

| Area | Status |
|------|--------|
| Repo scaffold (`configs/`, `docs/`, `src/`, `app/`, `tests/`, `reports/`) | Done |
| Dataset acquired (IBM AMLworld HI-Small, LI-Small) | Done — see `docs/data_catalog.yml` |
| `docs/data_catalog.yml`, `docs/data_dictionary.md` | Filled in from the real downloaded files |
| `docs/labeling_protocol.md` | Option B primary rule and negative/unknown eligibility finalized |
| `docs/feature_dictionary.md` | Feature names listed, definitions/columns still TODO |
| **Week 1 dataset validation gate** (`reports/dataset_gate.md`) | **PASS** — HI-Small 10/10 complete; LI-Small automated items 1-9 pass |
| `src/data/parse_patterns.py`, `src/data/validate.py` | Implemented and tested (`tests/test_data_validation.py`) |
| `src/labels/build_proxy.py` | Option B implemented and tested on HI-Small; 735 proxy-positive accounts |
| Week 2 EDA | Reproducible tables/plots generated; 40-attempt HI-Small human review signed off (40 agreements, 0 disagreements, 0 corrections) |
| Transaction features | Implemented: 33 columns, train-only USD rates, snapshot label joins; notebook 03 writes snapshot CSVs |
| Account graph features | NetworkX snapshot graphs; six topology features joined to transaction tables via notebook 03 |
| Temporal/behavioral features | 34 columns; observation-only timing and FIFO proxy, notebook 03 steps 9–10 |
| Model inputs | Train-only imputation/scaling; 33/39/67/73-column X, separate labels and account IDs; notebook 03 |
| Visualization | One-hop account graph PNG via notebook 03 step 7 |
| Model training, evaluation modules | L2 Logistic Regression: baseline vs positive bootstrap vs SMOTE; validation AP and Precision/Recall/Lift@K |
| Dataset Medium/Large variants (31M-180M rows) | HI-Large downloaded; isolated validation experiment in `src/models/hi_large_experiment.py`; team September results remain in notebook 11 |

## Repository layout

```
configs/      dataset / feature / experiment configuration
data/         raw / interim / processed data (raw/interim/processed contents gitignored)
docs/         data dictionary, feature dictionary, labeling protocol,
              leakage controls, model card
notebooks/    EDA, data-gate, error-analysis notebooks
src/          data, labels, features, models, evaluation, visualization
app/          web/ = React investigation workspace (primary); the Streamlit apps are superseded
tests/        leakage / split / label tests
reports/      dataset gate, EDA memo, experiment results, final report
slides/       final presentation
```

## Dataset

Primary dataset: **IBM AMLworld** (NeurIPS 2023 Datasets & Benchmarks,
arXiv:2306.16424), downloaded from Kaggle
(`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`, the
IBM-recommended mirror per the `IBM/AML-Data` GitHub repo), license
CDLA-Sharing-1.0.

`data/raw/` currently holds **HI-Small**, **LI-Small**, and **HI-Large**:
`*_Trans.csv` (transaction ledger), `*_accounts.csv`
(account/entity metadata), `*_Patterns.txt` (ground-truth laundering
subgraphs labeled by typology). Raw files are gitignored — see
`docs/data_catalog.yml` for source, license, and checksums, and
`docs/data_dictionary.md` for the confirmed schema.

The separate HI-Large validation experiment uses 34 train / 33 validation positives
in early-August snapshots. E3 RF + SMOTE found 0/33 positives in Top 100 for all three
seeds. See [the August review](reports/hi_large_august_validation.md) for baselines, exclusions,
SHAP, seed stability and the unsigned 40-attempt audit pack. This does not train on
Large's full calendar or re-evaluate the used Small test set.

See `docs/dataset_landscape.md` for every other AML dataset considered
during planning (Tide, AMLGentex, TransXion, SAML-D, AMLNet, Elliptic2),
with verified sources and why each was or wasn't selected.

## Quickstart

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

Dataset re-download (requires a Kaggle account + `~/.kaggle/kaggle.json`):

```bash
.venv/bin/kaggle datasets download -d ealtman2019/ibm-transactions-for-anti-money-laundering-aml \
  -f HI-Small_Trans.csv -p data/raw
```

## Positive resampling comparison

After running `notebooks/03_features.ipynb`, run
`notebooks/05_resampling_comparison.ipynb` with the project `.venv` kernel,
or from the repository root on Windows:

```powershell
.venv\Scripts\python.exe -m src.models.train
```

Configuration: `configs/resampling.yml`. The first comparison uses 33 transaction
features and L2 Logistic Regression, with no class weighting. It compares the
original train set against positive sampling with replacement (called bootstrap
here) and SMOTE at matching positive targets, across three C values and three
random seeds. Preprocessing is fitted on the original train only, before sampling.
Validation is never resampled; test is not loaded or scored.

Results, scores, metadata and the selected local model are written under the
gitignored `data/processed/resampling_comparison/`. Re-running replaces these
outputs. `comparison.md` summarizes each method's best mean validation AP;
`validation_summary.csv` includes all configurations and top-K metrics. AP means
average precision, and seed variation is not a confidence interval. These scores
measure recovery of proxy labels, not independently confirmed money mules.
Bootstrap confidence intervals, other model families and final test evaluation
remain pending. The follow-up below adds L1/L2 and label-shuffle diagnostics.

## Feature and regularization follow-up

Run `notebooks/06_feature_followup.ipynb`, or:

```powershell
.venv\Scripts\python.exe -m src.models.feature_followup
```

`configs/feature_followup.yml` defines the same baseline/bootstrap/SMOTE grid
for 33, 67 and 73 inputs, with L1/L2, C=0.01/1 and three seeds. Sampler targets
are 2,250 positive rows; max_iter=100 and a 20-second isolated fit timeout are
shared compute budgets. Nonconverged/timed-out fits are recorded and excluded;
a configuration must converge for every seed
to be eligible. This is a preliminary bounded grid, not exhaustive tuning.

The input audit checks IDs/labels against CSVs and across feature sets and
reproduces the saved matrices by fitting preprocessing on train only. Positive
rank files, coefficients, top-100 examples and five train-label shuffles per
feature set are saved under gitignored `data/processed/feature_followup/`.
Tied top-K scores use expected hits under random ordering, so label-sorted rows
cannot inflate the metrics. Rank diagnostics include average/min/max tied ranks.
The shuffle is a diagnostic, not proof of absence of leakage. Temporal/behavioral
features require the planned rule-adjacent E5 ablation. Test stays untouched.

## E5 and validation uncertainty

Run `notebooks/07_robustness.ipynb` or
`.venv\Scripts\python.exe -m src.models.robustness` after notebook 03.
`configs/robustness.yml` defines the fixed-setting 67/64/48/46-input ablations,
500 paired class-stratified validation-account bootstrap replicates and targeted
longer-budget retries. This confidence-interval bootstrap is distinct from
positive training oversampling. Intervals are conditional on frozen models and
observed class counts and exclude model-selection and graph/time dependence.
Outputs are gitignored under `data/processed/robustness/`; test is not evaluated.
See `reports/robustness.md` for results and remaining limitations.

## Same-RF imbalance comparison for sparse false positives

Run `notebooks/08_rf_sparse_balance.ipynb`, or from the repository root:

```powershell
.venv\Scripts\python.exe -m src.models.rf_sparse_balance
```

Uses existing notebook-03 train/validation outputs. The same E3 RF is compared
with class weights 1/5/10/50 and SMOTE 2,250, with unchanged features and seeds.
`configs/rf_sparse_balance.yml` fixes the sparse threshold and success gates.
Outputs under gitignored `data/processed/rf_sparse_balance/` include tie-neutral
sparse-FP/TP counts and 500 paired conditional bootstrap draws. Test is not loaded.
See `reports/rf_sparse_balance.md`: weight 5 reduces observed sparse FP from
57 to 50 while retaining 12 hits, but total FP remains 88 and the full AP evidence
criteria are not met. Main-model configuration is unchanged.

## Sparse-account feature reliability experiment

Run `notebooks/09_rf_sparse_features.ipynb` or:

```powershell
.venv\Scripts\python.exe -m src.models.rf_sparse_features
```

Compares original E3 RF + SMOTE with masking 11 share/rate/inter-arrival columns
for accounts with <=3 observation-window transactions, and masking plus a sparse
indicator. Imputation/scaling is fitted on train only; all accounts remain.
The main comparison uses 67 columns; the indicator arm uses 68. Seeds, RF and
SMOTE target stay fixed. Config: `configs/rf_sparse_features.yml`; local outputs:
`data/processed/rf_sparse_features/`. Test is not loaded. Results and limitations:
`reports/rf_sparse_features.md`.
Both variants worsen validation ranking: sparse FP@100 rises 57 -> 79/81 and
hits fall 12 -> 11/10. Neither candidate is promoted; the main model is unchanged.

## HI-Medium experiment in one notebook

Open `notebooks/10_hi_medium_experiment.ipynb` using the repository `.venv`
kernel. It requires `data/raw/HI-Medium_Trans.csv` and
`data/raw/HI-Medium_Patterns.txt`. Run All with the default `MODE = 'profile'`
to scan time coverage and count Option-E positives with bounded CSV chunks.
Set `MODE = 'experiment'` and Run All to build E3 67 features and compare the
same RF with baseline, positive bootstrap, SMOTE and class weight 5, using
three seeds and 500 paired conditional validation-account bootstrap draws.

Each run creates a new folder under `data/processed/hi_medium_experiment/`.
The notebook reuses `src/`; it is a single entry point within this repository,
not a standalone notebook that can be copied without its dependencies.
Feature extraction still materializes one observation window and can use much
more RAM than HI-Small. Cross-dataset comparisons are descriptive; equal review
fractions and class prevalence are reported alongside Top-100 metrics. No Test
is evaluated and no existing HI-Small result is overwritten. HI-Medium has not
yet completed its human dataset audit.

## HI-Large experiment in one notebook

Open `notebooks/11_hi_large_experiment.ipynb` with the repository `.venv` kernel.
The downloaded `HI-Large_Trans.csv` and `HI-Large_Patterns.txt` must be in
`data/raw/`. The default `MODE = 'profile'` scans coverage and counts Option-E
positives. Change to `MODE = 'experiment'` and Run All for E3's 67 features,
the same four RF balancing arms, three seeds and 500 paired validation bootstrap
draws. Each run writes a new folder under `data/processed/hi_large_experiment/`.

The notebook includes saved HI-Small results and the latest compatible completed
HI-Medium run in descriptive comparison tables. Set `MEDIUM_REFERENCE_DIR` to
freeze a specific Medium run; selected configurations must match. References are
read-only and their hashes are recorded. Top-100 and Top-0.1% results use each
dataset's own validation population; bootstrap pairing stays within Large.

Large includes August transactions; the notebook deliberately keeps the same
September calendar windows as Small/Medium. This changes the phase of the
simulation being sampled. It does not train on the entire source history or
isolate dataset size as the cause of performance differences. Profile reads in
chunks but retains account-bank pairs and count aggregates; feature extraction
still materializes a full observation window and can need substantial RAM.
Hashing/scanning the 17 GB source can take time. No Large results or completed
dataset audit are claimed before running it. Test and existing models are unchanged.

Completed real-data results are now recorded in `reports/hi_large_experiment.md`:
SMOTE AP 0.179409, 38 hits and 5 sparse FP in Top 100, but no sparse positives
retrieved (0/6), and the within-Large AP improvement interval crosses zero.
Compare populations and review fractions before interpreting cross-dataset gains.

Thai consolidated tables and recommended next steps:
`reports/dataset_comparison_summary.md`.

## Large results dashboard (local August reference)

### Run the workspace on your own computer (demo bundle, no raw data)

For teammates who only want to *see and use* the workspace. You need **Python 3.11+**, this repository on
branch `ui/command-center`, and `aml-demo-bundle.zip` from whoever shared it. No raw data, Node, Docker or Neo4j.

```sh
git clone https://github.com/correleotion/money-mule.git && cd money-mule
git switch ui/command-center
# unzip aml-demo-bundle.zip at the repository root (data/ and app/ folders merge into the project)
python scripts/run_demo.py        # Windows: py scripts/run_demo.py
```

The script creates `.venv-demo`, installs `deploy/requirements.txt` (first run, needs internet), starts the server
and opens `http://127.0.0.1:8765`. Stop with Ctrl+C. Use `--port 8766` if the port is busy.

What the demo contains: the complete ownership inventory (all accounts, owners, banks) and saved ranking scores
of HI-Small, LI-Small and HI-Large, plus observation transfers of HI-Small and LI-Small. HI-Large transfers are not
included, so HI-Large accounts open as ownership-only. Without Neo4j the home graph panel shows the same kind of preview
from the local index (titled "ดัชนีในเครื่อง"). Scores are research ranking scores, not probabilities.

**Optional: real Neo4j (Docker).** `python scripts/run_demo.py --neo4j` also imports the catalog into Neo4j and
starts it (first run: several minutes, about 2.5 GB disk). It checks Docker first and, if Docker is missing, stopped
or short of memory, prints the reason and carries on without Neo4j. Needs Docker Desktop with about 6 GB or more of
memory (Windows/WSL2: set `memory=` in `%UserProfile%\.wslconfig`, then `wsl --shutdown`). The Neo4j panel title
changes from "ดัชนีในเครื่อง" to "Neo4j" when it is running; Neo4j Browser is at `http://127.0.0.1:7474`.

**Windows checklist.** Python 3.12 or 3.13 from python.org (tick "Add to PATH"; 3.11 is the minimum, very new
releases may lack wheels), about 3 GB free disk (6 GB with Neo4j), internet on the first run, allow the firewall
prompt for Python. Run from Git Bash, PowerShell or cmd with `py scripts/run_demo.py`. Not yet verified on a real
Windows machine: please send the full console output if anything fails.

**Do not rebuild the catalog from raw data on another machine.** Raw files alone are not enough:
`system_catalog --build` also needs the saved HI-Small model outputs
(`data/processed/tree_uncertainty/seed_averaged_scores.csv`, `HI-Small_validation_all_features_kg.csv`) and, for
HI-Large, the prepared partitions in `data/interim/hi_large_experiment/`; without them the build stops. Use the
bundle instead.

**Maintainer: building the bundle** (needs the full catalog and a built frontend on your machine):
`python scripts/make_demo_bundle.py` writes `data/processed/demo-bundle/aml-demo-bundle.zip` and prints its size and
SHA-256. Share the zip outside git (it is too large for the repository) and send the checksum with it.

### React / Cytoscape investigation workspace

The primary dashboard lives in `app/web/` (it replaces the two Streamlit apps, which are no longer used): a graph-first workspace with a
searchable review queue, typed Entity/Account/Bank graph, node/edge inspector,
draggable nodes, zoom/fit, layout and visibility controls, account refocusing,
observation-window activity table, and JSON export. The home page inventories every Account, Entity and Bank in all locally available
datasets, with a grouped system graph and a complete searchable, paginated node
registry. Available sources currently include HI-Small, LI-Small and HI-Large.
Variants without source files are shown as unavailable. Investigation transfers
remain restricted to explicitly stated observation windows; no model fitting or
new test evaluation occurs.
The known local Small checksum mismatch remains disclosed in the data dialog.

Build the frontend (Node 22.12+ or another Vite-supported version):

```bash
cd app/web
npm ci
npm run build
```

From the repository root, first build the disk-backed catalog (streaming source
ownership and bounded observation transfers; allow several minutes and several
GB of disk space):

```bash
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.visualization.system_catalog --build
```

The database is gitignored at
`data/processed/investigation_catalog/catalog.sqlite`. A build is published by
atomic rename only after all datasets and indexes finish. If a `.building`
file remains after interruption, inspect/archive it before retrying. Rebuild
and restart the server when source artifacts change.

Then start the read-only Python server:

```bash
.venv/bin/python -m src.visualization.investigation_server
```

Open `http://127.0.0.1:8765`. The first home visualization draws one WebGL point for every indexed source
node (4,614,111 currently), with no cluster replacement or sampling. Vertices
are generated from stable primary-key ordinals; clicking uses a GPU ID-picking
pass and resolves the exact row through `/api/node-at`. Coordinates distribute
points for inventory browsing, not graph communities, geography or risk. No
full-system edges are drawn; account relationship edges open in the focused KG.
Zoomed-out points inevitably overlap when node count exceeds screen pixels.
WebGL 2 is required; unsupported devices see an error rather than a grouped
substitute. A separate grouped diagram below is a supplementary navigation tool;
clicking a dataset/type expands it into its banks and registry. Each bank graph shows
up to 60 banks, with the full bank count disclosed; all remaining banks and
nodes are available through registry search/pagination. Account identity is
(dataset, bank, account), so repeated account numbers never merge across banks
or datasets. Unobserved/unscored accounts remain in the registry. Investigation
uses indexed local transfers, with up to 30 direct accounts per graph. Activity shows up to 100 latest focal-account transactions,
with the total count displayed; amounts retain sender payment currency. Graph
transfer amounts use train-frozen USD conversion. Clicking a neighboring account
and choosing the explore action replaces the focal graph rather than merging a
multi-hop graph. HI-Large uses the independent August observation window (Aug 3–6), with
existing August seed-mean scores only. Small/LI-Small transfer observations use
Sep 3–6. LI-Small has no saved ranking scores. Ownership is full-file static
context, not evidence that every account was active in those windows. Large
September/Calendar scores are not substituted for August. Medium and LI-Large
remain unavailable until their source files are provided and indexed.

For frontend development, run `npm run dev` inside `app/web/` alongside the Python
server; Vite proxies `/api` requests to port 8765. The Streamlit entry points
below are superseded and kept only for history.

> **Superseded 2026-11-01:** the two Streamlit pages described below are no longer used; use the React workspace above.

Local dashboards now have Thai navigation, a shared light theme, summary cards,
and searchable account selection. The investigation dashboard supports queue CSV
downloads; the Large dashboard defaults to Calendar validation and can read the
tracked `reports/hi_large_calendar_evidence/` summaries when local outputs are
absent. Account queues require the corresponding score NPZ; missing files are
reported explicitly.

```bash
.venv/bin/python -m streamlit run app/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
.venv/bin/python -m streamlit run app/large_dashboard.py --server.address 127.0.0.1 --server.port 8502
```

Run each command in a separate terminal. These pages use validation results.

In the investigation dashboard, select **เครือข่ายบัญชี** to view the typed
Knowledge Graph: purple Entity nodes `OWNS` blue Account nodes, Accounts are
`HELD_AT` green Bank nodes, and orange `TRANSFERRED_TO` edges show transaction
counts and sender-paid USD. Click a node for details; use +/−/Reset for zoom.
The account limit selects strongest direct counterparties by observed USD flow,
with hidden-account counts displayed. Download relations as CSV or the interactive
graph as a standalone HTML file. This explorer currently uses local HI-Small
validation data and does not load Large transactions or test snapshots.

The team September run remains authoritative in [reports/hi_large_experiment.md](reports/hi_large_experiment.md)
(209 validation positives, six sparse cases, threshold <=3). The independent August
reference has 33 validation positives and threshold <=4; these results are not interchangeable.
The September six-case audit is now complete using the matching frozen run artifacts;
see [Plan B pre-test review](reports/hi_large_september_pretest.md). The four-snapshot
calendar extension is reported separately below; it does not re-score the B test.

Only the compact review ZIP is tracked, including CSV/NPZ scores, metrics and the unsigned
40-attempt audit. Full raw transactions, interim caches and feature pickles stay ignored.
(Superseded 2026-11-01: the Streamlit Large dashboard in this block is no longer used; the review ZIP and `reports/` files remain valid.) To inspect results after cloning, from the repository root:

```bash
unzip -n data/processed/hi_large_experiment/hi_large_review_pack.zip -d data/processed/hi_large_experiment
.venv/bin/python -m streamlit run app/large_dashboard.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
# Optional temporary public sharing (keep both processes running):
cloudflared tunnel --url http://127.0.0.1:8501
```

The dashboard reads saved artifacts only. It does not fit models or load the full raw ledger.
Calendar validation results are now available in [the Plan C report](reports/hi_large_calendar.md). The original
review ZIP keeps its unsigned checklist; the completed signed audit is in
`reports/hi_large_human_audit_sample.csv`.

## HI-Large September Plan B completion

Poom selected B on 2026-10-27 before test scoring. September test (observation
Sep 5-8 / label Sep 10, 2022): RF+SMOTE AP 0.113826 and 20/189 hits@100;
RF baseline AP 0.126833 and 28/189; Rule B AP 0.002355 and zero hits.
SMOTE exceeds Rule B under the frozen conditional AP-interval rule, but no gain
over RF baseline is established; both learned arms retrieve 0/10 sparse positives.
Ambiguity exclusion loses no eligible proxy positives in any September split,
while other coverage limitations remain.

[Full result](reports/hi_large_september_completion.md) ·
[Frozen plan and execution commands](docs/hi_large_september_runbook.md).
The test has been scored once; use the `report` stage for saved-score diagnostics.
Original Small/Large artifacts are retained; C and its reserved November test remain separate.

## HI-Large calendar Plan C completion (2026-10-28)

The frozen one-versus-four training-snapshot comparison is complete on the same
October 10 validation (372,099 accounts / 232 proxy positives). Both arms use
RF+SMOTE 2,250, 67 features and seeds 42/43/44, retaining all eligible negatives.
AP of seed-averaged scores rises from 0.106495 to 0.147170: delta +0.040674,
conditional paired-bootstrap 95% CI [0.019284, 0.063974]. All three seeds improve,
meeting the frozen primary criterion. Hits@100 rise from 27 to 34 (gain CI [1,14]);
sparse positives retrieved rise from 2/13 to 4/13 (C threshold <=4).

Adding snapshots also changes recency, negative counts, repeated accounts and the
SMOTE multiplier; this does not isolate the effect of positive count or establish
SMOTE superiority over plain RF. B uses a different cohort and sparse threshold.
At validation completion, the November 4 test remained reserved. Its separate
evaluation completed on November 15 after Poom explicitly authorized proceeding
despite one excluded eligible proxy positive (197 retained / 198 before exclusion).
On 397,717 retained accounts, four versus single training snapshots gives AP
0.150122 versus 0.110177, difference +0.039945 [0.019328, 0.059675], and hits@100
32 versus 27. All three seed pairs improve. The no-positive-loss coverage gate
remains failed; the result applies only to the retained cohort, not all accounts.
See the [November test report](reports/hi_large_calendar_test.md),
[pre-test coverage review](reports/hi_large_calendar_test_pretest.md), and
[authorized coverage decision](docs/hi_large_calendar_test_coverage_decision.md).
No refitting or test-driven tuning was performed. This test is now used.

[Full report](reports/hi_large_calendar.md) ·
[Reviewable evidence manifest](reports/hi_large_calendar_evidence/manifest.json) ·
[Execution runbook](docs/hi_large_calendar_runbook.md).

### Dedicated Knowledge Graph tooling (Neo4j)

Neo4j Community + Neo4j Browser now stores the complete local ownership graph
and frozen observation transfers. Run `.venv/bin/python scripts/start_kg.py`
with Docker Desktop running. Open http://127.0.0.1:7474/browser/ or use the
Neo4j panel on the investigation homepage. The dashboard shows actual Neo4j
relationships above the complete individual-node inventory.
See [local KG setup, credentials and Cypher examples](docs/local_knowledge_graph.md).
