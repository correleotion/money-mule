# CLAUDE.md

Context for AI assistants (and human contributors) working in this repo.
Read this first, then `README.md` -> `PLAN.md` -> `CONCEPT.md` as needed.

## What this project is

AML Investigation Prioritization System (Thai: ระบบจัดลำดับการตรวจสอบบัญชีที่เสี่ยงต่อการฟอกเงิน;
renamed from "Money Mule Intelligence" on 2026-10-19): an account-level AML
risk-ranking / investigation prioritization system, not a money-mule
identification system. See
`CONCEPT.md` Section 22-23 for the non-negotiable framing rules
(proxy-positive, never "confirmed mule"; leakage prevention; business
metrics over raw accuracy). Any code or writing in this repo must follow
those principles.

The prediction target remains account-level proxy-positive risk ranking.
The project includes a lightweight Knowledge Graph feature layer
(`Entity -> Account -> Bank` plus temporal Account-to-Account transfers) to
test whether typed relational context adds value beyond ordinary transaction
and network features. This extends feature engineering; it is not a new
target, an unsupervised-only project, or a requirement to use a GNN or graph
database.

## Dashboard decision (2026-11-01, user's instruction)

**Use ONE dashboard: the React workspace** (`app/web/` + `src/visualization/investigation_server.py`, port 8765,
branch `ui/command-center`). **The two older Streamlit dashboards are not used any more:**
`app/streamlit_app.py` (Small validation) and `app/large_dashboard.py` (Large results). Do not run, extend,
fix or demo them, and do not move new features into them. The files stay in the repo for history (not deleted
unless the user asks); old notes below that mention them describe the past.
- Run it: build `npm ci && npm run build` in `app/web`, build the catalog
  (`python -m src.visualization.system_catalog --build`, needs raw data), then
  `python -m src.visualization.investigation_server`. Teammates without raw data use the demo bundle:
  `python scripts/make_demo_bundle.py` (maintainer) and `python scripts/run_demo.py` (everyone else);
  see README "Run the workspace on your own computer".
- **Friends on Windows use the demo bundle, not a rebuilt catalog.** `system_catalog --build` needs more than raw
  data (HI-Small: `data/processed/tree_uncertainty/seed_averaged_scores.csv` + `HI-Small_validation_all_features_kg.csv`;
  HI-Large: `data/interim/hi_large_experiment/` partitions), so it stops on a machine that only has raw files.
  Optional Neo4j for them: `python scripts/run_demo.py --neo4j` (checks Docker: installed, running, >= 6 GB).
  Windows is still untested; the two Windows risks found in review (SQLite file URIs, `.js` MIME type, CSV UTF-8) are fixed.
- The disclaimer rule still applies to the workspace: keep the limitations text verbatim wherever scores are
  shown (home disclaimer + About dialog) and never present a score as a probability or a confirmed mule.
- Not yet ported from the old dashboards: SHAP explanations and the Large/Calendar result tabs. If a task needs
  them, add them to the workspace rather than reviving Streamlit.

## Teammate setup: why the dashboard would not run for them, and what they must do (2026-11-01)

**The problem (verified in the code, not guessed).** git contains code only. The dashboard also needs three things
that are gitignored and live only on the maintainer's machine:
1. `data/processed/investigation_catalog/catalog.sqlite` (2.4 GB): **required**, every API call fails without it.
2. `app/web/dist` (the built web app): **required**, needs Node + `npm run build`.
3. Neo4j in Docker: **not required.** A teammate's assistant listed it as a blocker; that was wrong. Without Neo4j
   the graph panel falls back to the local catalog (title "Knowledge Graph · ดัชนีในเครื่อง").
Also: raw data alone is NOT enough to rebuild the catalog (`system_catalog --build` also reads
`data/processed/tree_uncertainty/seed_averaged_scores.csv`, `HI-Small_validation_all_features_kg.csv` and, for HI-Large,
`data/interim/hi_large_experiment/`; it stops without them), and `main` still has the OLD UI, so the teammate must use
branch `ui/command-center`.

**What was built to fix it:** `scripts/make_demo_bundle.py` (maintainer) makes `aml-demo-bundle.zip` (~270 MB: slim
catalog with all ownership + saved scores of HI-Small / LI-Small / HI-Large and transfers of HI-Small / LI-Small only,
plus the built frontend); `scripts/run_demo.py` (teammate) creates `.venv-demo`, installs `deploy/requirements.txt`,
starts the server and opens the browser; `--neo4j` optionally starts Neo4j (checks Docker first); the catalog
fallback for the graph panel; Windows fixes (SQLite file URI via `Path.as_uri()`, fixed `.js` MIME type, UTF-8 CSV).

**What the teammate must do (Windows, in order):**
1. Install Python 3.12 or 3.13 from python.org (tick "Add to PATH"; 3.11 is the minimum). Docker Desktop only if they
   want real Neo4j (give it >= 6 GB memory: WSL2 `.wslconfig` `memory=`; ~2.5 GB disk extra).
2. `git clone https://github.com/correleotion/money-mule.git`, `cd money-mule`, `git switch ui/command-center`
   (already cloned: `git fetch` then `git switch ui/command-center` and `git pull`).
3. Get `aml-demo-bundle.zip` from the maintainer (too large for git) and unzip it at the repository root so that
   `data/` and `app/` merge into the project. Check its SHA-256 against the one the maintainer sends.
4. `py scripts/run_demo.py` (add `--neo4j` for real Neo4j). First run installs packages and needs internet.
5. Open http://127.0.0.1:8765 (the browser opens by itself; `--port 8766` if the port is busy; Ctrl+C stops it).
6. If anything fails, send the **whole console output** to the maintainer.

**What the maintainer must do:** share the zip outside git (Drive etc.) with its SHA-256 (printed by the script; the
2026-11-01 build was `9efd8c3d48ad5ed99688d5920d632dc4250c76f75bbc2b1d84575ecf815fa71e`, rebuilding changes it);
rebuild the bundle after changing the frontend (`cd app/web && npm run build`, then `python scripts/make_demo_bundle.py`)
or the catalog; push the branch.

**Status of testing (be honest about it):** verified on macOS with a clean-folder simulation of a teammate (no raw
data, system Python, bundle unzipped): all APIs 200, UI renders, `--neo4j` imports 4,614,111 nodes / 9,976,168
relationships in ~49 s, falls back automatically when Neo4j stops and recovers when it returns. **Never run on real
Windows.** Known unknowns there: Python version (very new releases may lack wheels), firewall/antivirus prompts,
Docker Desktop memory settings. The old public Cloudflare quick-tunnel link expired ("Tunnel not found"); a new one needs
`! cloudflared tunnel --url http://127.0.0.1:8765` run by the user (the harness blocks the assistant from opening it).

## Source of truth for planning

- `CONCEPT.md` — high-level concept explainer (original).
- `PLAN.md` — the authoritative, execution-level plan: dataset strategy
  (Section 3), Week 1 validation gate (Section 4), proxy-label typology
  (Section 5), feature dictionary pointers and Knowledge Graph schema
  (Section 6), E0-E9 ablation matrix including E4a transaction-network
  versus E4b Entity/Bank KG features (Section 7), metrics (Section 10),
  deliverables (Section 13),
  7-week schedule (Section 15), **4-person team ownership + critical path
  (Section 17)**, **TransXion stretch-goal spike rules (Section 18)**.
  When in doubt about scope, methodology, or who owns what, defer to
  `PLAN.md`.
- `docs/dataset_landscape.md` — verified sources for every AML dataset
  considered (not just IBM AMLworld), with citations and why each was or
  wasn't selected. Check here before re-researching a dataset question.

## Repo structure (see README.md for the short version)

- `configs/` — YAML toggles for dataset choice, feature sets, ablations.
- `data/` — raw/interim/processed data. Raw dataset files are **gitignored**
  (see `.gitignore`); only `data/README.md` and `.gitkeep` placeholders are
  tracked. Provenance for whatever is currently in `data/raw/` lives in
  `docs/data_catalog.yml`.
- `docs/` — data dictionary, feature dictionary, labeling protocol, leakage
  controls, model card, dataset landscape. Some are filled in with real
  content already (see Progress Log below); others are still templates
  with `TODO` markers.
- `src/` — pipeline code, one module per `PLAN.md` responsibility
  (data / labels / features / models / evaluation / visualization).
  **`src/data/parse_patterns.py`, `src/data/validate.py`, and
  `src/labels/build_proxy.py` are implemented and tested on HI-Small.**
  Transaction, temporal/behavioral, six Account graph features, preprocessing
  and ego-network rendering are implemented (items 28–32). Model training and
  evaluation remain stubs; additional network/KG features remain planned.
  `src/features/network.py` owns both Account-to-Account network features
  and typed Entity/Bank Knowledge Graph features, with cutoff-safe graph
  construction.
- `app/streamlit_app.py` — **SUPERSEDED (see "Dashboard decision"; not used)** dashboard stub, already carries the required
  limitations disclaimer text (`PLAN.md` Section 14) — keep that text
  verbatim wherever the dashboard surfaces a risk score.
- `tests/` — data validation, labels/splits, transaction/graph/temporal
  features, preprocessing and visualization are implemented. Latest completed
  suite: 29 passed, 1 skipped (optional full-period label CSV unavailable),
  one visualization font warning. Data-dependent tests skip if raw files
  are unavailable; these counts describe the local 2026-10-12 run.
- `reports/` — `dataset_gate.md` (Week 1 checklist — **scored, PASS 10/10**
  on HI-Small and LI-Small), `eda_decisions.md`, `final_report.md`,
  `experiment_results.csv` (still templates/empty).

## Dataset

Primary: **IBM AMLworld** (NeurIPS 2023, arXiv:2306.16424), from Kaggle
(`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`), the mirror
the official `IBM/AML-Data` GitHub repo recommends over the original IBM
Box link. License: CDLA-Sharing-1.0.

Raw-data history: the team reports HI-Medium/HI-Large runs on 2026-10-19.
This checkout independently downloaded HI-Large on 2026-10-20 (179,702,229 rows).
The team September experiment and local August validation use different dates;
keep their metrics separate. See reports/hi_large_experiment.md (team September)
and reports/hi_large_august_validation.md (local August).

Schema (confirmed against the actual downloaded files, documented in
`docs/data_dictionary.md`):
- `*_Trans.csv`: Timestamp, From Bank, Account, To Bank, Account, Amount
  Received, Receiving Currency, Amount Paid, Payment Currency, Payment
  Format, Is Laundering (0/1, transaction-level label).
- `*_accounts.csv`: Bank Name, Bank ID, Account Number, Entity ID, Entity
  Name.
- `*_Patterns.txt`: ground-truth laundering subgraphs, delimited by
  `BEGIN/END LAUNDERING ATTEMPT - <TYPOLOGY>`. All 8 typologies from the
  source paper are confirmed present: FAN-OUT, FAN-IN, GATHER-SCATTER,
  SCATTER-GATHER, CYCLE, RANDOM, BIPARTITE, STACK. This file is the
  primary input for `src/labels/build_proxy.py` (proxy-label
  construction) — see `docs/labeling_protocol.md`.

The available schema supports Account, Entity, Bank, and Transaction
relationships. It does **not** include bank-branch identifiers, devices, IP
addresses, phone numbers, or physical addresses; do not infer or fabricate
those nodes or relationships.

Re-download instructions and a Kaggle CLI setup note are in `README.md`
Quickstart.

## Environment

- Python: project-local `.venv/` (created because the system Homebrew
  Python is externally managed / PEP 668 — do not `pip install` into
  system Python for this project).
- Dependencies: `pyproject.toml` (pandas, numpy, scikit-learn, lightgbm,
  networkx, shap, streamlit, pyyaml; dev: pytest). `streamlit` is only needed by the superseded Streamlit dashboards.
- Kaggle CLI: installed in `.venv`, credentials at `~/.kaggle/kaggle.json`
  (already present on this machine).

## Git conventions used in this repo

- Commits are made in small, logically-scoped steps (one area at a time:
  gitignore, then plan docs, then configs+docs, then src, then
  app/tests/notebooks, then reports/slides/pyproject) rather than one
  large commit — continue this pattern for future scaffold-sized work.
  For substantive feature/model work, normal commit granularity applies.
- Never commit raw/interim/processed dataset files — `.gitignore` already
  excludes `data/raw/*`, `data/interim/*`, `data/processed/*` (keeping
  `.gitignore`d dirs alive via `.gitkeep`). Provenance goes in
  `docs/data_catalog.yml` instead, not the data itself.
- `__pycache__/`, `.venv/`, `.pytest_cache/`, `.ipynb_checkpoints/` are
  gitignored.

## Progress log

Chronological summary of what has actually been done in this repo (update
this section as work progresses — most recent at the bottom). Older counts,
TODOs and open decisions describe their historical date; use the current
status and next-session sections for active work.

1. **Initial commit** (pre-existing): `CONCEPT.md` + base `.vscode/.gitignore`.
2. **Repo scaffold created**: full directory/file layout per `PLAN.md`
   Section 16 (`configs/`, `data/`, `docs/`, `notebooks/`, `src/`, `app/`,
   `tests/`, `reports/`, `slides/`, `pyproject.toml`, root `.gitignore`).
   Doc stubs (`docs/feature_dictionary.md`, `reports/dataset_gate.md`)
   pre-filled with real content extracted from the project's planning doc
   (Google Doc) rather than left empty.
3. **`PLAN.md` written**: reconciles `CONCEPT.md` with the more rigorous
   planning doc — dataset validation gate, proxy-label typology, E0-E9
   ablation matrix, capacity-aware metrics, robustness checks, ethics
   disclaimer, 7-week schedule.
4. **Dataset acquired**: IBM AMLworld HI-Small + LI-Small downloaded from
   Kaggle into `data/raw/` (~1.16 GB). Verified against the official
   `IBM/AML-Data` GitHub repo's README, which points to this same Kaggle
   mirror as the recommended source. `docs/data_catalog.yml` and
   `docs/data_dictionary.md` updated with real checksums, row counts,
   typology counts, and confirmed schema. `docs/labeling_protocol.md`
   updated with the 8 confirmed typology definitions.
5. **Pushed to GitHub in 6 staged commits** (gitignore -> plan/README ->
   configs+docs -> src -> app/tests/notebooks -> reports/slides/pyproject),
   each committed and pushed individually rather than as one batch.
6. **README.md rewritten** with a per-area status table (done / TODO) and
   dataset/quickstart sections; **`CLAUDE.md` created** (this file) to
   carry forward context between sessions.
7. **`PLAN.md` Section 17 (Team & Ownership) added**: 4-person role split
   (Data & Labeling Lead, Feature Engineer, Modeling & Evaluation,
   Explainability & Product) mapped to the modules each person owns, a
   week-by-week critical path, and the team-lead risk-watch list (Week 1
   bottleneck, label/feature circularity sync, single test-set freeze).
8. **`PLAN.md` Section 18 (Stretch Goal: TransXion) added**: newer AML
   benchmarks were surveyed (TransXion, AMLNet, Elliptic2, SAML-D);
   decided IBM AMLworld stays the sole dataset for the core deliverable
   because TransXion (Apr 2026, no tutorials/community yet) is too risky
   for a 4-person/7-week team where Week 1 is already the bottleneck.
   TransXion is captured as a strictly timeboxed (1 working day) spike,
   earliest Week 5-6, with explicit pass/fail exit criteria and a note
   that the team lead kills it if it pulls focus from the core pipeline.
9. **`docs/dataset_landscape.md` created**: verified (via actual paper/
   repo lookups, not just recalled summaries) sources for every dataset
   discussed — IBM AMLworld, Tide (arXiv:2603.01863, adds temporal
   dynamics), AMLGentex (arXiv:2506.13989, adds label noise/partial
   observability), TransXion (github.com/chaos-max/TransXion,
   profile-deviation labeling), plus SAML-D, AMLNet, and Elliptic2 which
   were surveyed but have no planned role. Linked from `README.md` and
   `PLAN.md` Section 3.
10. **Week 1 dataset validation gate implemented and PASSED.**
    `src/data/parse_patterns.py` parses `*_Patterns.txt` into structured
    `LaunderingAttempt` records (typology, params, transactions,
    accounts). `src/data/validate.py` implements 9/10 gate checklist
    items as automated checks (graph/time/pattern/role recoverability,
    negative semantics, scale, leakage feasibility, schema, access) plus
    a supported-but-manual item 10 (sanity audit). Ran against both
    HI-Small and LI-Small: **10/10 pass on both**. Real results recorded
    in `reports/dataset_gate.md`, including the caveat that the manual
    sanity-audit sample (n=5, reviewed by the assistant) should be
    expanded by an actual human team member (the target was later raised
    from 20+ to 40; see progress item 18) before Week 2
    label construction leans on it. Tests added in
    `tests/test_data_validation.py` (4 tests, all passing, skipped
    automatically if `data/raw/` isn't populated). Installed project deps
    into `.venv` via `pip install -e .` to make this runnable.

11. **Drafted 3 candidate proxy-label rules** in
    `docs/labeling_protocol.md` Section 2, for the team to choose from
    (not decided by the assistant): Option A (loose, structural
    inflow-before-outflow, any typology), Option B (typology-differentiated
    — recommended starting point, excludes FAN-IN/FAN-OUT endpoints and
    RANDOM by default), Option C (B + quantitative pass-through
    threshold, closest to the true mule definition but highest risk of
    Section 7 label/feature circularity since it reuses
    pass_through_ratio-style features). Explicitly flagged: this is a
    domain/business decision for the team, not something to default on.

12. **Fresh-eyes documentation audit** (an Explore agent read all docs as
    a zero-context newcomer would) found 3 real gaps, now fixed:
    - `reports/dataset_gate.md` item 10 showed a plain "☑ Pass" in the
      table even though only 5/20+ target attempts were actually
      human-reviewed — the caveat was only in the Notes section, easy to
      miss on a skim. Now the table cell itself reads "⚠ Pass
      (provisional)" and the overall result line says "9/10 fully, 1/10
      provisional."
    - `docs/labeling_protocol.md`'s proxy-label decision had no visible
      sign-off slot — added an explicit fill-in-before-coding table
      (option chosen, Δt/threshold, conflict rule, decided-by, date).
    - `CONCEPT.md` Section 21 (old suggested repo structure) still named
      `dashboard/` and `models/`, which don't match the actual layout
      (`app/streamlit_app.py`, no top-level `models/`) — marked
      "Superseded" with a pointer to `README.md`'s accurate layout.
    No contradictions or broken cross-references were found otherwise;
    the audit's verdict was "mostly correctly orients a newcomer," these
    fixes close the gap to "yes."

13. **Primary proxy-label rule finalized and implemented.** The team selected
    Option B (typology-differentiated roles), with account-level positive if
    any attempt qualifies. Negative/unknown accounts must never occur in a
    laundering attempt and must have at least one inbound and one outbound
    transaction before the cutoff. Laundering endpoints and insufficiently
    observed accounts remain unlabeled. `src/labels/build_proxy.py` implements
    the rule with auditable status/evidence columns and a CSV command-line
    entry point. Synthetic test data was removed at the user's request;
    `tests/test_labels.py` now tests against the real HI-Small pattern file.

14. **First real-data proxy-label run completed.** The verified HI-Small
    snapshot produced 735 positives, 399,454 negative/unknown accounts,
    112,456 accounts excluded for insufficient observability, and 2,435
    laundering non-intermediaries left unlabeled. Results and the output MD5
    are recorded in `reports/proxy_label_summary.md`; the generated CSV is
    gitignored at `data/processed/HI-Small_proxy_labels.csv`.

15. **Week-2 automated EDA completed.** `src/data/run_eda.py` generates data
    quality, activity, amount, account-degree, label-composition, and temporal
    qualification artifacts plus a stratified human-review pack.
    EDA exposed a severe synthetic tail after Sep 10, so model evaluation is
    capped at that date. `configs/data.yml` freezes four-day observations,
    one embargo day, and one-day label horizons for train/validation/test;
    `tests/test_splits.py` checks those boundaries. E6 is pre-registered as
    Option A. The human audit was unsigned at this stage and was completed
    afterward in item #19.

16. **Advisor feedback received (2026-09-26) on the human-audit graphs and
    network feature plan**, interpreted into 5 action points:
    1. Document *why* the model ranks an account as risky (criteria, not just
       output) — deferred to `src/evaluation/` + SHAP (already in
       `pyproject.toml`) once modeling starts.
    2. The proxy label is derived from `Patterns.txt`/`Is Laundering`, i.e.
       "hidden" ground truth unavailable in a real deployment — already
       covered by `docs/leakage_controls.md`, re-confirmed as correct.
    3. **Human audit (`reports/human_audit_sample.csv`) must
       actually be completed by a person** — this was raised as a hard
       blocker and was completed afterward in item #19.
    4. The human-audit diagrams (`src/data/run_eda.py::_render_attempt`)
       label nodes with only the raw account ID — advisor wants richer node
       context (e.g. Bank ID; branch is unavailable in this dataset) and edge context (typology) so
       reviewers can read *why* a pattern looks the way it does, not just
       *that* it does.
    5. Before writing `src/features/network.py` (still an empty stub),
       explicitly write down the graph schema (node class `Account` +
       properties, edge class `Transaction` + properties) rather than
       inventing it ad hoc while coding. Checked this against
       `docs/feature_dictionary.md` Section 4 (Network features): the
       feature list there (in_degree, pagerank, betweenness_centrality,
       community_id, etc.) already assumes this schema implicitly, so
       writing it down formalizes rather than replaces the existing plan.
       One real gap found: `neighborhood_risk_score` ("share of neighbors
       linked to past laundering activity") is not yet listed in
       `docs/labeling_protocol.md` Section 4's label/feature leakage-check
       table and should be added there and tested via E5 before use, since
       it depends on other accounts' labels the same way the primary rule
       does.

17. **Knowledge Graph feature extension documented (2026-09-26).** The
    project objective and supervised account-level proxy label remain
    unchanged. `PLAN.md` Section 6.1 defines the core typed graph as
    `Entity-OWNS-Account`, `Account-HELD_AT-Bank`, and temporal
    `Account-TRANSFERRED_TO-Account` relationships. The network ablation is
    split into E4a (Account transaction graph) and E4b (additional
    Entity/Bank KG relations), so the project must demonstrate incremental
    value rather than assume it. HI-Small has bank-level but no branch-level
    identifiers. Label-derived fields (`Is Laundering`, attempt/typology,
    Option-B/human-audit status) are forbidden feature-graph inputs, and all
    graph relationships must respect the prediction cutoff. NetworkX remains
    the core implementation; graph databases, embeddings, and GNNs remain
    optional/stretch work.

18. **Human-audit pack expanded from 20 to 40 attempts (2026-09-26).**
    `src/data/run_eda.py::_review_sample` now selects five attempts from each
    of the eight typologies at evenly spaced positions across the
    transaction-count distribution, including the smallest and largest.
    `src/data/validate.py` now requires at least 40 available attempts. A
    regression test enforces 40 unique attempts and five per typology. The
    generated pack was subsequently signed off in item #19.

19. **HI-Small human audit completed (2026-09-28).** Human reviewer Phakpoom
    reviewed all 40 stratified attempts across 2026-09-27 and 2026-09-28,
    using the diagrams plus transaction-level evidence. The result was 40
    agreements, 0 disagreements, and 0 label corrections. The signed record
    is `reports/human_audit_sample.csv`; `reports/dataset_gate.md` item 10 is
    now complete for the primary HI-Small dataset. LI-Small was not part of
    this review pack and remains a secondary robustness dataset.

20. **Snapshot (modeling) label rules decided (2026-10-05).** Teammate plan
    `docs/proxy_label_plan.md` (its Section 10 is the label roadmap) was pulled
    and its stale audit text fixed. Rules are recorded in
    `docs/labeling_protocol.md` Section 3.1: label 1 = Option-B `qualified_at`
    on the snapshot's label day plus inbound and outbound transactions inside
    the 4-day observation window; label 0 = never in any attempt plus the same
    in+out check; everything else unlabeled. Accounts that qualified earlier
    stay positive if they qualify again on the label day. The in+out check
    uses only the observation window, because "all data before cutoff" made
    about 41% of val/test negatives inactive in the window, a shortcut.
    `ipykernel` added to dev dependencies. `notebooks/02_eda.ipynb` Part 2
    (Thai) steps 1-3 built.

21. **Per-snapshot proxy labels built (2026-10-06).** Notebook Part 2 step 4
    combines the pieces into `labels[snapshot]`. Results (train / validation /
    test): label 1 = 83 / 55 / 41, label 0 = 395,651 / 84,512 / 84,362.
    Checks: unique accounts per snapshot, no account both 1 and 0. Recorded in
    `reports/proxy_label_summary.md`. Logic is still notebook-only, not yet in
    `src/labels/`.
    **Open team decision:** Sep 1 (1.1M transactions, likely simulator start)
    inflates only the train window. 32.8% of train label-0 accounts have no
    transactions on Sep 2-4 versus 7.2% of label-1, a possible "quiet =
    negative" shortcut. Options A-D with counts are in
    `reports/proxy_label_summary.md`. Proposed: D, applied to every snapshot.
    An account must have at least one transaction in the last 3 days of the
    observation window. Results: train 77 / 265,870; validation 55 / 84,434;
    test 41 / 84,275 (validation and test lose no positives). Not decided yet.

22. **Self-transfer gap found; label logic moved into `src/labels/`
    (2026-10-06).** Notebook Part 2 step 5 collects the evidence (daily
    counts, quiet accounts by label, self-transfers, three example accounts).
    The in+out check counts a self-transfer (sender = receiver) as both
    inbound and outbound. This was a code gap, not a rule decision. 99% of
    the quiet train label-0 accounts pass only this way. Self-transfers are
    11.6% of transactions and only 11 of the 5,177 laundering transactions.
    Excluding them (option E) also removes the Sep 1 problem: label 1 =
    46 / 52 / 41. The same gap exists in `build_proxy.py`. The NeurIPS 2023
    dataset paper explains neither self-transfers nor the Sep 1 spike.
    `src/labels/snapshot.py` (`build_snapshot_labels`,
    `build_all_snapshot_labels`) ports notebook step 4. The open rules are
    options: `count_self_transfers` (default True; False = E) and
    `recent_activity_days` (default None; 3 = D).
    `tests/test_snapshot_labels.py` (8 tests, ~3 min) pins the counts for
    the default, D, and E. Dev dependencies (pytest) are installed into
    `.venv`.

23. **Feature engineering started; the team has no Feature Engineer (B)
    (2026-10-06).** `PLAN.md` §17 assumes four people, but there is no B. The
    Data & Labeling Lead (A) is taking over `src/features/` and
    `docs/feature_dictionary.md`. `docs/feature_dictionary.md` §1 is filled:
    23 transaction features (32 columns once format shares and quantiles are
    expanded). Conventions:
    - observation window only;
    - self-transfers excluded from inbound/outbound aggregates and counted
      as `self_transfer_count`;
    - amounts converted to USD;
    - in/out counts marked needs-review for E5.
    `notebooks/03_features.ipynb` steps 1-2:
    - load transactions with `Is Laundering` dropped;
    - derive USD rates from cross-currency transactions up to the train
      observation end. All 15 currencies are covered and rates are
      constant across days (Bitcoin varies <0.1%).
    `03_error_analysis.ipynb` was renamed to `04_error_analysis.ipynb` so
    the notebooks follow pipeline order.
    Supporting references, not yet cited in the repo:
    - Zhang et al., KDD 2026 workshop, arXiv:2607.17586 (account-level mule
      detection with in/out counts, amounts, and ratios);
    - Altman et al., NeurIPS 2023 (payment formats, currencies);
    - industry red-flag write-ups (round amounts; weaker sources).

24. **Label code hardened (2026-10-06, commit d837eb6).** Two changes:
    - With `count_self_transfers=False`, `src/labels/snapshot.py` also
      drops the 11 self-transfers inside laundering attempts when finding
      intermediaries. Attempt membership still uses the full attempts.
      E is now 45 / 52 / 41.
    - 8 account numbers occur at more than one bank (labels are keyed by
      account number), so `build_all_snapshot_labels` leaves them unlabeled
      via `ambiguous_account_numbers()`. Callers must pass the `From Bank` /
      `To Bank` columns.
    Current counts (label 1 / label 0, train; validation and test
    unchanged):
    - default 83 / 395,647;
    - D 77 / 265,866;
    - E 45 / 141,321;
    - E + second train snapshot (Sep 2-5 → Sep 7): 85 rows (82 accounts) /
      254,023.
    The 37 positives lost under E are real intermediaries. Most have window
    activity (median ~7 transaction sides) but lack a transfer to or from
    another account. They are unlabeled, not label 0. This corrects the
    earlier claim that they had "nothing to learn from". Items #21-22 keep
    their original numbers as history. `reports/proxy_label_summary.md` has
    the current ones.

25. **Option E adopted (2026-10-06).** The user decided not to wait for the
    advisor.
    - `src/labels/snapshot.py` now defaults to `count_self_transfers=False`.
      Labels are 45 / 52 / 41 positives and 141,321 / 82,360 / 82,216
      label 0.
    - `docs/labeling_protocol.md` §3.1 is amended: in/out must be with
      another account (decision 3: self-transfers; decision 4: shared
      account numbers). The reason is recorded as "a self-transfer does not
      forward money", not model performance.
    - `tests/test_snapshot_labels.py` was deleted as agreed.
    - Advisor update for 2026-10-07 covers four points: labels done
      (45 / 52 / 41), EDA updated (USD amounts; self-transfers not counted;
      the old "positives more active" finding no longer holds), transaction
      feature definitions, and references. It asks one question: are 45
      train positives enough, or should a second train snapshot be added
      (85 rows)?

26. **EDA corrected for self-transfers and currencies (2026-10-06).**
    - `src/labels/build_proxy.py` applies the same self-transfer rule as
      the snapshot labels, through shared helpers
      `without_self_transfers` and `attempts_without_self_transfers`.
      `--count-self-transfers` restores the old rule. Accounts with only
      self-transfers stay in the table as insufficiently observed.
    - The full-period table was rebuilt: 735 positives (same accounts),
      164,923 negative/unknown (was 399,454), and 346,987 insufficiently
      observed. The new MD5 is in `reports/proxy_label_summary.md`.
    - New `src/data/currency.py` (`usd_rates`, `add_usd_amounts`) converts
      amounts to USD. `run_eda.py` uses it, and `reports/figures/` was
      regenerated; the human-audit pack was left untouched.
    - Key consequence: positives and negatives now look similar on basic
      activity. Median total transactions are 29 vs 34, and median inbound
      totals are ~84k vs ~94k USD. The old "positives are more active"
      finding was an artifact.
    - Recorded in `reports/eda_decisions.md` ("Found after EDA").
      `docs/proxy_label_plan.md` §5 is updated.

27. **Advisor prep and slide follow-ups (2026-10-06, end of session).**
    Prepared answers (cite `docs/references.md`):
    - *Why a temporal split?* Real use predicts the future from the past,
      and random splits leak (Kaufman et al. 2012; Pendlebury et al. 2019).
      The dataset authors also split by time (60/20/20). Each snapshot has
      4 observation days (features), 1 embargo day (López de Prado 2018),
      and 1 label day. Only Sep 1-10 is usable, so snapshots are 2 days
      apart and test is latest. The 4-day length has no source: it is a
      design choice to fit three snapshots in 10 days, not
      sensitivity-tested.
    - *Overlapping observation windows?* Fine. Label days (6/8/10) never
      overlap, and labels never enter features.
    - *Are 45 train positives enough? Can we add more?* At most one more
      train snapshot (obs Sep 2-5 → label Sep 7). It adds 40 positives
      (85 rows, 82 accounts) and does not leak, since Sep 7 is before
      validation's Sep 8. It needs `configs/data.yml` and
      `tests/test_splits.py` changes, and 3 accounts appear in both train
      snapshots.
    - *Why weren't self-transfers and currencies handled in EDA?* EDA did
      not check them. They were found during label QA and feature
      definition, and EDA was corrected (item #26).
    Slide follow-up: the Canva deck may still show old EDA numbers or
    figures, such as "คู่ค้า 7 vs 4" and "positives more active". The
    current values are 7 vs 6 counterparties and 29 vs 34 median
    transactions. Replace `account_activity_by_label.png` and
    `amount_distribution.png` with the regenerated versions.

28. **Transaction feature baseline implemented and verified (2026-10-12).**
    `src/features/transaction.py` implements `transaction_features` and
    `build_transaction_tables`. The 23 definitions expand to **33 columns**,
    because actual HI-Small data includes a seventh format, Reinvestment,
    omitted from the earlier 32-column estimate. USD rates use only train
    observation data and are frozen for validation/test. Only observation
    transactions enter aggregates; self-transfers are counted separately.
    `notebooks/03_features.ipynb` steps 3–5 call the shared implementation,
    join Option-E labels, and write gitignored snapshot CSVs.
    Real-data run: train 141,366 rows (45 positive), validation 82,412
    (52 positive), test 82,257 (41 positive), each with account_id, label,
    and 33 features. Independent ledger check for train account 8001419A0:
    inbound 250.117178 USD, outbound 43,621.291289 USD; both match.
    Full test suite: 15 passed, 1 skipped. Feature tests cover
    post-cutoff exclusion, hidden-label independence, USD conversion,
    train-only FX, self-only/empty windows, and one-to-one label joins.
    Network/temporal features and model comparisons remain unimplemented.

29. **NetworkX Account graph baseline implemented (2026-10-12).**
    `src/features/network.py` builds bank/account-keyed directed graphs from
    observation windows, retaining unlabeled neighbors and aggregating repeated
    transfers. Self-loops are removed; frozen train FX rates are reused.
    Six features: unique inbound/outbound/all counterparties, fan_imbalance,
    reciprocal_edge_share, and weak component_size. Notebook 03 step 6 joins
    these to transaction tables and writes three gitignored CSVs (39 features
    plus account_id and label). Rows/positives remain unchanged.
    Real-data counts, independent ledger check, timing (11.16 / 6.29 / 7.34
    seconds including CSV) and process peak RSS (2.367 GiB, not graph-only)
    are in `reports/graph_feature_summary.md`. Full suite: 18 passed, 1 skipped
    because the optional processed full-period label CSV is unavailable.
    Entity/Bank KG relations and trained-model comparisons remain pending.

30. **Real-data ego graph visualization added (2026-10-12).**
    `src/visualization/network_view.py::render_ego_graph` renders the focal
    account and immediate incoming/outgoing counterparties, retaining edges
    between those nodes. Notebook 03 step 7 demonstrates train account
    8001419A0 (Bank 020). The verified PNG is
    `reports/figures/account_8001419A0_train_graph.png`; arrows show direction,
    edge labels show transfer counts and sender-paid USD, and dark color marks
    only the focal account, not risk. Two incoming and one outgoing
    counterparties match the feature check. Renderer test passed; the PNG was
    visually inspected. Large neighborhoods need filtering before use.

31. **Model-input preparation completed (2026-10-12).**
    `src/models/preprocessing.py` selects explicit 33/39-column baselines,
    separates X/y/account IDs, and fits median imputation + StandardScaler
    on train only. Notebook 03 step 8 saves six NPZ input files plus two
    trusted-local preprocessing pipelines under gitignored data/processed.
    All outputs were read back: finite X, matching IDs/labels across baselines,
    and unchanged 45/52/41 positives. Actual labeled features have no NaNs;
    train-only imputation and all-missing handling are tested safeguards.
    Full suite: 22 passed, 1 skipped, one visualization font warning.
    See `reports/model_input_summary.md`. No model was trained.

32. **Temporal/behavioral baseline implemented (2026-10-12).**
    `src/features/temporal_behavior.py` implements 17 temporal + 17 behavioral
    columns (34 total). Dictionary definitions and design thresholds are now
    explicit. FIFO is a strictly earlier-inflow, USD-weighted proxy with no
    fund reuse or unknown opening balance; same-time outflows come first.
    All computation is observation-only; rates are frozen on train. Late
    inflows are censored at cutoff. Behavioral group is flagged for E5.
    Notebook 03 steps 9–10 write three all-features tables (73 inputs plus
    ID/label) and model-ready 67/73-column matrices, with train-only imputation
    and scaling. Real-data rows/positives unchanged; missing TB values were
    55,260 / 11,700 / 5,988 before imputation. All saved X matrices are finite
    after preprocessing. See `reports/temporal_behavior_summary.md`.
    FIFO provenance and indicator thresholds remain hypotheses requiring
    sensitivity tests; no model was trained. Entity/Bank KG work is pending.
    Full suite: 29 passed, 1 skipped, one existing visualization font warning.
    Independent train ledger check: 8001419A0 has 4 transactions, 1/day and
    mean gap 52,180 seconds. Its outflows precede inflows, so no FIFO match
    exists in this observation window; missing holding time is expected.

33. **FE baseline committed and pushed (2026-10-12).**
    Commit `68bb6c4` (`feat: add cutoff-safe feature engineering and model
    inputs`) was pushed to `origin/main`. It includes code, tests, notebook,
    feature definitions, reports and the example graph PNG. Raw/processed
    data, NPZ inputs and preprocessing pickle files remain gitignored and
    must be regenerated locally. This handoff refresh is a separate documentation-only change following
    the FE implementation commit.

34. **Positive bootstrap/SMOTE comparison completed (2026-10-13).**
    Notebook 03 outputs were generated locally. `src/models/train.py` now runs
    validation-only L2 Logistic Regression on 33 transaction inputs: baseline,
    positive RandomOverSampler (bootstrap with replacement), and SMOTE. Matching
    sampler targets are 450/2,250 positives, with C=0.01/0.1/1 and seeds 42/43/44.
    All 45 runs completed. Best mean validation AP: baseline 0.003435,
    bootstrap 0.003516, SMOTE 0.003680; all runs have zero hits at K=25/50/100.
    No test data was loaded/scored. Seed SD is not a confidence interval.
    `src/evaluation/metrics.py` implements AP and Precision/Recall/Lift@K.
    Settings: `configs/resampling.yml`; UI entry: notebook 05; report:
    `reports/resampling_comparison.md`. Outputs and the selected model remain
    gitignored. L1, other feature sets/models, label-shuffle checks and confidence
    intervals are pending. The stale local full-period label CSV was backed up
    and regenerated; this did not change modeling snapshot inputs.

35. **Input/ranking audit and feature/L1/L2 comparison completed (2026-10-13).**
    `src.models.feature_followup` and notebook 06 audit CSV/NPZ IDs, labels,
    feature order and original-train-fitted transforms, then compare 33/67/73
    inputs with baseline/bootstrap/SMOTE, L1/L2, C=0.01/1 and three seeds.
    A tied-score evaluation defect was found: positive-first rows inflated
    Top-K for constant-score L1 models. Metrics now use expected hits within
    boundary ties; rank files include average/min/max tied ranks.
    Completed 108 attempts: 74 successful, 34 timed out under the shared
    max_iter=100 / 20-second fit budget. Only settings successful for every
    seed are eligible. Best eligible: 67 inputs + SMOTE + L1, C=0.01, mean AP
    0.062126, Top-100 hits=10 for each seed (Recall 19.23%); 21–23 active
    coefficients. Best 33/73 inputs have mean AP 0.003680/0.053023 and mean
    hits@100 0/9. All 15 train-label shuffles completed with lower AP than
    actual-label fits, a diagnostic rather than proof of no leakage.
    Saved scores were reproduced for all three feature sets. Full suite:
    40 passed. Report: `reports/feature_followup.md`; settings:
    `configs/feature_followup.yml`; detailed outputs under gitignored
    `data/processed/feature_followup`. No test evaluation or new train
    snapshot. E5, uncertainty checks and more real positives remain pending.

36. **Initial E5, cleaning and uncertainty checks completed (2026-10-14).**
    `src.models.robustness` and notebook 07 compare fixed L1/C=0.01 on original
    67, cleaned 64, initial E5 48 and cleaned E5 46 inputs. E5 removes all 17
    behavioral columns plus inbound/outbound counts flagged in the dictionary.
    All 36 fits converged with max_iter=1,000 and a 60-second budget. SMOTE mean
    AP: 0.062126 / 0.060239 / 0.088936 / 0.088880; hits@100: 10 / 10 / 11 / 11
    in every seed. This is an initial tabular E5, not the future KG E4b ablation.
    500 paired class-stratified validation-account bootstraps per variant show
    wide conditional intervals; E5-minus-original AP interval crosses zero
    (-0.013949 to +0.095057). Intervals exclude training/selection uncertainty
    and network/time dependence. All six targeted high-C budget retries now
    converged; no full repeat of the 34 timeouts was performed.
    Post-hoc validation-horizon typologies show STACK (22/25 membership missed)
    and CYCLE (13/15) remain main gaps; account memberships can overlap.
    All 12 saved models reproduced their scores; full suite 44 passed, with
    four focused robustness tests passing after final analysis edits.
    Report: `reports/robustness.md`; config: `configs/robustness.yml`;
    outputs under gitignored `data/processed/robustness/`. Train still has
    45 real positives, labels unchanged, no new snapshot and no test scoring.

37. **Advisor balance questions answered: SMOTE vs class weight (2026-10-14).**
    Advisor asked whether ~2,000 added rows are enough, whether more distorts
    the model, and SMOTE vs class weight; macro F1 was dropped by the user
    (ranking metrics stay primary). Notebook 03 was rerun locally (rows and
    positives unchanged); imbalanced-learn was installed via `pip install -e .`.
    `src/models/balance_comparison.py` compares baseline / class weight /
    bootstrap / SMOTE at six matched levels (2,250 to 1:1; class weight =
    level / 45) on 67 and E5 48 inputs, L1 C=0.01, three seeds: 114 fits,
    all converged. `fit_classifier`/`fit_with_budget` take optional
    `class_weight` (default unchanged). Best level is the smallest for every
    method; AP falls as rows/weight rise (67 SMOTE 0.062 -> 0.017 at 1:1).
    At 2,250, SMOTE leads (67: AP 0.062 / 10 hits@100 vs class weight 0.050 / 9;
    48: 0.089 / 11 vs 0.046 / 10), not established without intervals.
    Distortion: mean validation score 0.023 -> ~0.30, top-10 coefficient overlap
    30-37% at 1:1; 100% of SMOTE rows have fractional whole-number columns.
    Decision: RF/LightGBM use class weight tuned over low weights (1/5/10/50),
    with SMOTE 2,250 as one comparison arm. Report: `reports/balance_comparison.md`;
    config: `configs/balance_comparison.yml`. Full suite 47 passed. No test scoring.

    Summary tables for the advisor (validation, mean of 3 seeds, 52 positives):

    | Advisor question | Answer |
    |---|---|
    | Are ~2,000 added rows enough? | More is worse; 2,250 best of tested levels |
    | Does it distort the model? | Yes |
    | SMOTE or class weight? | SMOTE slightly better, not established |
    | Train / validation / test split? | Done; test untouched |

    | 67-col SMOTE positives | AP | Hits@100 |
    |---:|---:|---:|
    | 2,250 | 0.062 | 10 |
    | 7,066 | 0.039 | 8 |
    | 14,132 | 0.027 | 7 |
    | 35,330 | 0.024 | 4 |
    | 70,661 | 0.022 | 4 |
    | 141,321 (1:1) | 0.017 | 4 |

    | Inputs, level 2,250 | Method | AP | Hits@100 |
    |---|---|---:|---:|
    | 67 | SMOTE | 0.062 | 10 |
    | 67 | Class weight | 0.050 | 9 |
    | 48 (E5) | SMOTE | 0.089 | 11 |
    | 48 (E5) | Class weight | 0.046 | 10 |

    | Distortion, 67 cols | 2,250 | 1:1 |
    |---|---:|---:|
    | Mean validation score (true prevalence 0.06%) | 0.023 | ~0.30 |
    | Top-10 features unchanged vs 2,250 | 100% | 30–37% |
    | SMOTE rows with impossible fractional counts | 100% | 100% |

38. **E0/E1 baselines done; paper reviewed; second
    train snapshot discussed but NOT implemented (2026-10-16).** Nothing below
    was committed by the assistant (the user makes their own commits; see
    "Handoff notes for the next person").
    - **E1 rule decided by the user:** B (`unique_all_counterparties`, higher =
      review first) is the primary E1. ML models may use A
      (`forwarded_within_24h`) as a feature (it is already in the 67/73 sets and
      removed in E5); A is also reported alone as a flagged rule-adjacent
      reference. Rule and direction were fixed before any result was seen.
    - **Implemented:** `src/evaluation/baselines.py` (E0 = 1,000 random draws,
      E1, reference), `tests/test_baselines.py` (3 tests), `reports/baselines.md`.
      Validation only (82,412 accounts, 52 positives); test not loaded. Results:

      | Ranking | AP | Hits@100 |
      |---|---:|---:|
      | E0 random | 0.00073 | 0.05 |
      | E1 unique_all_counterparties | 0.00180 | 0 |
      | Reference forwarded_within_24h | 0.00069 | 0.11 |
      | Best LR (E5 48, SMOTE, L1; earlier result) | 0.0889 | 11 |

      Reading: the best LR is ~50x the E1 AP and finds 11/52 in Top 100 where E1
      finds 0. E1 has a weak signal overall (positives median 4 vs 3
      counterparties) but its top-100 accounts are hubs, none positive. The
      reference A alone is ~random, so no sign of label circularity through that
      one feature (combinations can still be rule-adjacent; E5 stays necessary).
      With 52 positives these AP values are imprecise; no CI was computed for
      E0/E1.
    - **Full suite after this change: 50 passed (~3.5 min).** Run it in the
      background; Git Bash tool calls time out at 120 s.
    - **Advisor summary:** a detailed Thai summary was drafted for the Wednesday
      advisor meeting and then deleted at the user's request (it was never
      committed). Rebuild it from this file and the `reports/*.md` files if needed.
    - **Dataset paper read (Altman et al., NeurIPS 2023).** PDF text was
      extracted with `pdftotext` (Git for Windows ships it; `pypdf`/`nbconvert`
      are not in `.venv`). Confirmed: 60-20-20 temporal split in the paper;
      account IDs not used as features; 8 patterns; Entity -> Account -> Bank
      structure; synthetic labels are complete while real labels are not; LI is
      harder than HI (minority F1 LI-Small ~16-27% vs HI-Small ~57-63%).
      Important caveats: (a) the `Is Laundering` tag is *transitive* (illicit
      funds forwarded onward are also tagged) and some laundering is "natural",
      so transaction labels are not the same as our account-level pattern
      intermediaries; (b) laundering entities "own or control all accounts" in a
      pattern, so Entity features (E4b) may look better than they would on real
      data (simulator artifact); (c) the paper's F1 is transaction-level and
      cannot be compared to our account-level AP/Top-K; (d) the paper does NOT
      explain self-transfers, the Reinvestment format, the Sep 1 spike or the
      tail after Sep 10. Table 4 text in the PDF extracts badly: the reading
      "Small spans 10 days, Medium 16, Large 97" is consistent with our data and
      with the paper's "a little over 3 months" for LI-Large; the Medium/Large
      laundering counts (about 35K and 223K for HI) were read from garbled text
      and must be checked against the paper before being cited.
    - **Second train snapshot: edits were made and then fully reverted** at the
      user's request (`git checkout` of `configs/data.yml`,
      `tests/test_splits.py`, `src/models/preprocessing.py`,
      `tests/test_preprocessing.py`). Nothing about `train_2` exists in the
      repo now. Details, pass criteria and lessons are in "Open decisions".
    - **Discussion outcomes the next person should know** (details under
      "Open decisions"): LI-Small is not a replacement for HI-Small; Medium is a
      conditional fallback only; cross-validation can supplement but must not
      replace the temporal validation; the train snapshot is wanted because 45
      real positives is the main weakness the user and the advisor both flag.

39. **Learning curve over real train positives (2026-10-16).** Purpose: a cheap
    check of whether more real positives would help, before anyone builds the
    second train snapshot. `src/models/learning_curve.py`,
    `configs/learning_curve.yml`, `tests/test_learning_curve.py`,
    `reports/learning_curve.md`; outputs in gitignored
    `data/processed/learning_curve/`. Fixed best-LR setting (E5 48 inputs, L1,
    C=0.01, SMOTE 2,250); all train negatives kept; 15/25/35 positives with 10
    random subsets each, 45 with seeds 42/43/44; preprocessing not refit per
    subset; validation only; 33/33 fits converged.

    | Train positives | Mean AP | AP range | Mean hits@100 |
    |---:|---:|---|---:|
    | 15 | 0.0392 | 0.0023-0.0855 | 5.9 |
    | 25 | 0.0564 | 0.0178-0.1193 | 8.5 |
    | 35 | 0.0684 | 0.0374-0.1166 | 9.8 |
    | 45 | 0.0889 | 0.0733-0.1006 | 11.0 |

    - The 45 level reproduces the earlier result exactly (AP 0.088936, 11 hits).
    - **Pre-registered reading = "flat"** (rise 45 vs 25 = 0.0325, not above the
      subset SD at 25 = 0.0375). Report this as the formal result.
    - **The rule was badly designed** (SD of single runs instead of uncertainty of
      a mean, so "still rising" was nearly impossible). Recorded as a design error,
      not used to overturn the result. If a curve is rerun, pre-register a rule
      based on the standard error or a paired comparison instead.
    - **Descriptive, post hoc:** mean AP and hits@100 rise at every step and do
      not level off at 45. Supporting evidence (not proof) that more real
      positives help. Limits: all subsets come from the same 45 positives, and the
      curve stops at 45 so it cannot size the gain at ~85.
    - **Decision with the user:** the second train snapshot is the main next step
      (not optional); a teammate will build it. No dataset change now (not LI, not
      Medium); Medium only if, after train-2, results are still indistinguishable
      from noise because validation/test have 52/41 positives (train-2 cannot fix
      that, Medium could). Cheap first step for Medium: count attempts in
      `HI-Medium_Patterns.txt` only.
    - Bug found and fixed: `ranking_metrics` returns a `positives` key (validation
      count) that overwrote the level column, so the first automatic summary was
      wrong while per-run metrics were fine. The level column is now
      `train_positives`; the run was repeated with the same seeds.
    - Resources: the run used one CPU core and ~0.5 GB RAM; safe to run alongside
      light work.

40. **E0/E1 baselines, RF/LightGBM, bootstrap and one-shot test evaluation
    (2026-10-17).** `src/models/tree_baselines.py`, `tree_uncertainty.py` and
    `tree_test_eval.py` (config `configs/tree_baselines.yml`, report
    `reports/tree_baselines.md`). E1 rule B (`unique_all_counterparties`) was
    fixed before results; rule A is a flagged reference. RF/LightGBM used class
    weight 1/5/10/50 plus SMOTE 2,250 on E2 (33) and E3 (67) inputs, hyperparameters
    fixed. Validation: models beat rule B (paired intervals exclude zero); RF E3
    vs E2 hits@100 +4 [1, 8], AP crossed zero. Test (41 positives, evaluated once on
    arms frozen from validation): AP E2 RF 0.011, E2 LGBM 0.034, E3 RF 0.052,
    E3 LGBM 0.047; rule B 0.0013; E3 RF hits@100 = 8 (19.5% recall). E3 beats E2
    on test (RF AP +0.041 [+0.002, +0.132]). Test is now used: a second train
    snapshot or config change would make it a selection set. E5 for trees, tuning
    and E4/E4b remain pending.

41. **E4a/E4b/E5 ablation and tree tuning completed on validation (2026-10-17).**
    `src/features/kg.py` and `kg_tables.py` add 8 Entity/Bank KG features (E4b, 81
    inputs; ownership used only for accounts observed in the window; ledger vs accounts
    bank IDs matched with leading zeros stripped). `src/models/tree_ablation.py`
    compares E2/E3/E4a/E4b and E5 variants (48/54/62) for RF and LightGBM, validation
    only. Account graph (E4a) adds AP over E3; Entity/Bank KG (E4b) adds about zero
    over E4a (e.g. RF SMOTE +0.001 [-0.012, +0.016]). Hits@100 stays at 12-13 of 52.
    E5 variants score at least as well as full sets. RF default hyperparameters are
    the best of the grid; tuned LightGBM is not distinguishable from default. The test
    set was not touched again, and no second train snapshot was added, since either
    would turn the used test set into a selection set. Report:
    `reports/tree_ablation.md`; feature definitions in `docs/feature_dictionary.md` §4.

42. **E6, label-shuffle, error analysis, SHAP, dashboard and final report completed
    (2026-10-18).** `qualifying_events(..., rule="A")` and `positive_rule="A"` implement the
    pre-registered Option A. It gives 49 / 52 / 39 positives (B: 45 / 52 / 41), nearly the same
    accounts, so E6 is a weak stress test; trained-A vs trained-B AP difference is about zero.
    Label-shuffle fits fall to the random floor. Error analysis: 40 of 52 validation positives
    sit outside the top 100, mainly STACK (22/25) and CYCLE (13/15). SHAP's top feature is
    `recent_vs_earlier_window_change` (label-adjacent behavioral column). New:
    `src/models/e6_label_robustness.py`, `explain_and_errors.py`,
    `src/visualization/dashboard_data.py`, a working `app/streamlit_app.py` [now superseded, not used] (validation only;
    disclaimer kept verbatim), `reports/explain_and_robustness.md` and a filled
    `reports/final_report.md`. The test set was not touched again.

43. **Post-pull review, ranking inspection and false-positive analysis (2026-10-18,
    validation only, no repo code changed).** After pulling items 40-42 the user (Romnalin)
    reviewed what the teammate did and why. Nothing here was committed by the assistant.
    - **Order of work vs. the earlier plan.** The 2026-10-16 plan said: train-2 first, then
      RF/LightGBM on the final train set, then test once. The teammate instead ran trees, KG,
      E6, SHAP, dashboard and the one-shot test on the 45-positive train set. So the train-2
      question is now a conflict with the used test set (see "Open decisions").
    - **Dataset decision re-confirmed: do not change dataset.** The PLAN §2 research questions
      are all answerable on HI-Small: (1) label without circularity: yes (audit 40/40, E5,
      label-shuffle); (2) temporal/behavioral helps: yes (E3 > E2 on test, RF AP +0.041
      [+0.002, +0.132]); (3) Account graph helps: yes on validation (E4a > E3); (4) Entity/Bank
      KG adds value: no (about zero; a negative result is a valid answer); (5) under a fixed
      review capacity, RF + SMOTE finds about 20% of positives in Top 100 vs 0 for rule B (test
      lift about 160). PLAN §3 makes Medium pull-on-demand only; wide intervals are a
      documented limitation, not a reason to switch. LI-Small is not a replacement.
    - **Explained to the user (useful framing for slides/advisor):** train = learn, validation
      = choose, test = final one-shot measurement. For this project a clean test matters most,
      because the deliverable is honest answers to the research questions. Train-2 would make
      the model better (more real positives) but would NOT make measurement more precise,
      because validation/test still have only 52/41 positives; a small real gain would likely
      read "no evidence of a gain". Precise measurement needs more positives in
      validation/test (a bigger dataset), which is not a project goal.
      Plain-language version of the research questions: "which kinds of information actually
      help find mule-like accounts?" One-sentence pitch: the system ranks risky accounts for
      investigators, finds about 160x more than random in the top 100; transfer timing and the
      transfer network help, ownership (Entity/Bank) data does not.
    - **Reproduced locally (outputs gitignored):** `python -m src.features.kg_tables` and
      `python -m src.models.tree_uncertainty` (about 4 min). Validation numbers match the
      teammate's reports (E3_RF AP 0.0965, hits@100 12). `tree_test_eval` was NOT run.
      Dashboard: superseded (do not use) `streamlit run app/streamlit_app.py`; use the React workspace (see "Dashboard decision").
    - **Validation alert queue (E3 RF + SMOTE 2,250, 3-seed average; 82,412 accounts, 52
      positives).** Top 20 contains 8 positives (ranks 4, 5, 6, 7, 9, 11, 13, 18). Capacity:
      K=25 -> 8 found (precision 32%, recall 15%); 50 -> 12 (24%, 23%); 100 -> 12; 250 -> 12;
      500 -> 13; 1,000 -> 14 (27%). The model finds its positives early, then almost nothing:
      about 38 positives are scored like normal accounts (mostly STACK/CYCLE, as in item 42).
    - **False-positive case study: ranks 1-3 (label 0) vs rank 4 (label 1).** Ranks 1-3 are
      805D13150 (score 0.68), 809EC36F0 (0.58), 80FDBF100 (0.53); rank 4 is 812A09D40 (0.52,
      positive). Higher score = higher rank; the ranking is correct, the issue is that normal
      accounts outscore a positive. Validation observation window Sep 3-6:
      - Ranks 1-3 have only 2-3 transactions each, all ACH, same pattern: one small outbound on
        Sep 3, then a larger inbound late in the window (805D13150: out 70,467 Rupee, in
        199,224 and 691,245 Rupee on Sep 5-6; 809EC36F0: out 4,362 CAD, in 56,187 CAD on Sep 6;
        80FDBF100: out 12,233 Shekel, in 18,931 Shekel on Sep 6). Money arrives and is not
        forwarded inside the window.
      - Rank 4 has 22 transactions: repeated in/out with one counterparty (812A09CF0), five
        outbound transfers on Sep 6, and identical repeated inbound amounts from 811EFA110
        (2,234.88 / 4,289.02 twice). Clearly mule-like.
    - **Per-account SHAP (seed 42 single model, so scores differ slightly from the 3-seed
      queue; base value 0.016).** Script: a temporary scratchpad `shap4.py` (not in the repo,
      lost after the session); reproduce with `dashboard_data.fit_final_model(42)` then
      `explain_account(model, columns, idx, account_id)` for each account.
      - Ranks 1-3 are pushed up by the same features: `format_share_ach` = 1.0 (+0.08 to +0.11),
        `recency_inbound` = last inbound 7-12 h before cutoff (+0.08 to +0.09),
        `new_counterparty_rate` = 1.0 (+0.05 to +0.06), and `*_inter_arrival` features (gaps of
        1.5-3 days computed from only 1-2 gaps; up to +0.15 combined).
      - Rank 4 is pushed up by `format_share_ach` 0.82 (+0.18), `recent_vs_earlier_window_change`
        2.43 (+0.08), `recency_inbound` 5 h (+0.06), `active_hours_share` and inbound amount
        spread. In seed 42 its score (0.567) is above rank 3 (0.545): scores in ranks 1-4 are
        close (0.52-0.68) and the order there is unstable; judge by Top-K hits, not rank 1.
      - **Correction recorded:** the assistant first guessed `recent_vs_earlier_window_change`
        drove ranks 1-3. That was wrong (their values are 1.5 / 1.0 / 1.0, lower than rank 4's
        2.4); SHAP shows ACH share + recent inbound + all-new counterparties instead. Always
        check SHAP before explaining a single account.
    - **Global SHAP (from `reports/explain_and_robustness.md`):** `recent_vs_earlier_window_change`
      0.055 mean |SHAP| (about 6x the next), then `recency_inbound` 0.010, `weekend_share` 0.008,
      `format_share_ach` 0.006, `new_counterparty_rate` 0.006. Plain reading of what the model
      treats as risky: "recently became active, just received money, mostly ACH, transacts with
      new counterparties". Individual accounts can score high for different subsets of these.
    - **Why few-transaction accounts score high (counted on validation):** the label rule only
      requires at least one inbound and one outbound with another account in the observation
      window, so 2-transaction accounts are eligible both as label 1 and label 0; whether an
      account is positive depends on its role on the label day (Sep 8). Accounts with <= 3
      window transactions: 3 of 52 positives (5.8%) vs 1,657 of 82,360 negatives (2.0%). Window
      transaction count: positives min 2 / median 22 / max 71; negatives min 2 / median 16 /
      max 94. So "few transactions + ACH + recent inbound + new counterparties" really is a
      (weak) risk signal, about 3x more common among positives proportionally, but normal
      accounts with it outnumber positives about 550 to 1. The model is not mistrained; 2-3
      transactions are too little evidence to separate them. Conversely "frequent in/out" is
      common among normal accounts too (median 16 vs 22), so rank 4's obvious-to-a-human
      pattern earns only a moderate-high score. The model never sees labels at scoring time.
    - **Conclusion given to the user:** the model is trained correctly (beats random about 160x
      on test, beats rule B, label-shuffle falls to random, cutoff-safe). The features are not
      wrong but incomplete and not specific enough. The false positives at ranks 1-3 come
      mainly from *little data per account*, not from too few training positives, so train-2
      would probably not fix them. Label 0 means "not in a simulator pattern", not "certainly
      normal". False positives are expected at 0.06% prevalence; the system supports, not
      replaces, investigators. (Partly superseded: see "Correction" below; few training
      positives also contribute, so train-2 might help.)
    - **Mechanism: sparse accounts get extreme feature values.** With 2 transactions, share and
      rate features can only be 0% or 100% (both ACH -> `format_share_ach` = 1.0; both
      counterparties new -> `new_counterparty_rate` = 1.0), and gap features come from a single
      gap. The forest treats these extreme values as strong risk signals, and a sparse account
      has no other behavior that could pull its score down. A 22-transaction account gets mixed
      values (ACH 0.82, some cheque/credit card) plus some normal-looking behavior, so its score
      is diluted. Analogy used with the user: a restaurant with 2 five-star reviews averages 5.0
      and outranks one with 22 reviews averaging 4.5. The model never sees labels when scoring.
    - **Confirmed on the whole validation top of the queue, not just ranks 1-3** (window
      transactions = inbound + outbound counts; accounts with <= 3 are 2.0% of all validation
      accounts):

      | Queue | False positives | of which <= 3 transactions | True positives | TP median transactions |
      |---|---:|---:|---:|---:|
      | Top 25 | 17 | 16 (94%) | 8 (2 with <= 3) | 24.5 |
      | Top 100 | 88 | 57 (65%) | 12 (3 with <= 3) | 23.5 |

      False-positive median transactions: 2 (Top 25), 3 (Top 100). So almost all early false
      positives are sparse accounts, while the positives the model does find are active ones.
      This finding is not yet in `reports/final_report.md` and should be added there.
      The teammate's live dashboard (screenshot of the Alert queue tab, 2026-10-18) shows the
      same top 10 as the local run (scores differ in the third decimal, e.g. rank 1 0.6798 vs
      0.6759 locally, run-to-run randomness; ranks identical): all five label-0 accounts in the
      top 10 (ranks 1, 2, 3, 8, 10) have 1-2 inbound and 1 outbound transactions; four of the
      five positives have 22-27 transactions. Minor UI note: the table shows a 0-based index
      column next to `rank`; `hide_index=True` would remove it.
    - **Why sparse positives exist: rank 6 (8027EC510, label 1) checked in
      `HI-Small_Patterns.txt`.** It is an intermediary in a STACK attempt: received
      10,705.02 EUR from 80F1C1CE0 on Sep 6 16:22 (inside the validation observation window)
      and forwarded exactly 10,705.02 EUR to 8025DCE40 on Sep 8 15:43 (the label day). In the
      window the model sees only that inbound plus one unrelated outbound (1 in / 1 out), so
      it looks exactly like ranks 1-3: quiet, then money arrives at the end. The forwarding
      happens after the cutoff and is invisible by design. This is why the model learned
      "sparse + recent inbound = risky": the signal is genuine but weak (validation: 3 sparse
      positives vs 1,657 sparse negatives). The problem in this item therefore stays open and
      is not withdrawn: the model must separate sparse mules from sparse normal accounts
      rather than lift the whole group, and sparse accounts must not simply be dropped.
      Label 1 is proxy-positive (meets the Option-B rule), not a confirmed mule.
    - **Fix options specific to this mechanism (none implemented):** A. dashboard "low evidence
      (n transactions)" flag for accounts with <= 3 transactions (ranking unchanged; safest,
      small); B. separate review queue for sparse accounts; C. leave share/rate/gap features
      missing when <= 3 transactions (needs a rerun, validation-only). Caution for B/C: 3 of the
      12 positives in Top 100 are sparse, so excluding sparse accounts would also drop real
      positives. A was first recommended, but the user rejected it as a band-aid: the model
      should learn correctly instead (see "Correction" below).
    - **Correction: the small training set IS part of the cause (user's point, checked on
      train).** The conclusion bullet above said the sparse false positives come "mainly from
      little data per account, not from too few training positives". That was wrong. Train
      accounts with <= 3 window transactions: 7 of 45 positives (15.6%) vs 12,873 of 141,321
      negatives (9.1%); positive median 20 vs negative 14 transactions. So the model learned
      "sparse = risky" from only 7 positive accounts, and SMOTE 2,250 (50x per positive) turns
      those 7 into roughly 350 synthetic rows. Cause = both together: sparse accounts produce
      extreme feature values AND the pattern was learned from a handful of positives,
      amplified by SMOTE.
    - **Sparse false positives differ by arm (validation Top 100, 3-seed-averaged scores from
      `data/processed/tree_uncertainty/seed_averaged_scores.csv`; ties broken arbitrarily):**

      | Arm | Hits@100 | False positives | of which <= 3 transactions |
      |---|---:|---:|---:|
      | E3 RF + SMOTE 2,250 (final model) | 12 | 88 | 57 |
      | E3 LightGBM + class weight 50 (no SMOTE) | 10 | 90 | 33 |
      | E2 RF + SMOTE | 8 | 92 | 34 |
      | E2 LightGBM + SMOTE | 10 | 90 | 15 |
      | E1 rule B | 0 | 100 | 0 |

      The no-SMOTE arm has about half the sparse false positives of the final model, but model
      type and imbalance method change together, so this does NOT show SMOTE is the cause.
    - **"Then we can't measure anything with 45 positives?" (user's question) — answer:** not
      quite. We can measure that the model beats random and rule B (intervals exclude zero) and
      we can diagnose how it fails (this analysis). We cannot measure small differences between
      models.
    - **Ways to make the model learn correctly (to discuss with the team; none implemented;
      all need reruns and validation-only reporting because test is used):**
      1. Feature fix (option C): leave share/rate/gap features (`format_share_*`,
         `new_counterparty_rate`, `*_inter_arrival`) missing when an account has <= 3 window
         transactions, so the model never sees the misleading 100% values.
      2. Class weight instead of SMOTE on the same model (E3 RF), so only the imbalance method
         changes and the 7 sparse positives are not multiplied into synthetic rows.
      3. Train-2 (about 85 positives): more examples may let the model see that most sparse
         accounts are not risky. This gives train-2 a concrete, checkable goal beyond AP: does
         the number of sparse false positives in the validation Top 100 fall from 57?
      The user decided to record this first and discuss with the team before choosing.
    - **Should the label decide the ranking? No.** Labels are used to train and to evaluate,
      never to rank or as features: a real bank has no answer key, and using it would be
      leakage (CONCEPT §22-23; the "No feature inputs may include..." rule at the end of this
      file). The dashboard's `proxy_label (evaluation only)` column exists only so we can check
      the ranking. When label and model disagree, the label wins *in this project*: the paper
      states the simulator's labels are complete, and ranks 1-3 are label 0 because they are in
      no attempt at all. So ranks 1-3 are model errors (false positives). On real bank data a
      label 0 can mean "not caught yet", which is why the system only prioritises for human
      review and uses "proxy-positive", never "confirmed mule".
    - **Agreed reading: the model is wrong at ranks 1-3, and wrong in a ranking sense.** It does
      not claim "this is a mule"; it claims "review this first", and the error is the order
      (three normal accounts above an obvious mule at rank 4). Validation hits vs misses: Top 10
      5 / 5, Top 25 8 / 17, Top 100 12 / 88. Expected at 0.06% prevalence (random Top 100 finds
      under 1), but 16 of the 17 Top-25 errors share one cause, so it is fixable in principle.
    - **How the conclusion was reached (chain of evidence, in order):**
      1. Dashboard/queue: ranks 1-3 are label 0 yet outrank positive rank 4.
      2. Raw transactions: ranks 1-3 have 2-3 transactions (one small out early, one larger in
         late); rank 4 has 22 with repeated in/out.
      3. Per-account SHAP: ranks 1-3 are lifted by ACH share 1.0, recent inbound, all-new
         counterparties and one-gap inter-arrival features (first guess about
         `recent_vs_earlier_window_change` was wrong and corrected).
      4. Mechanism: with 2-3 transactions share/rate features become 0 or 100% and nothing
         pulls the score down (restaurant analogy).
      5. Whole top of queue: 16/17 Top-25 and 57/88 Top-100 false positives are sparse, while
         sparse accounts are 2% of validation.
      6. Train check (user challenged "not a training-size problem"): only 7 of 45 train
         positives are sparse and SMOTE multiplies them, so the small train set contributes.
      7. Arm comparison: the no-SMOTE LightGBM arm has 33 sparse false positives vs 57
         (confounded with model type).
      8. Rank 6 (sparse positive, STACK, forwards on the label day) shows the signal is real
         but weak, so the problem stays open and sparse accounts must not be dropped.
      9. A dashboard warning flag was rejected by the user as a band-aid; the model itself
         should learn better.
    - **Fix plan, try in this order, cheapest first (proposed to the team; NOT started; wait
      for the user's explicit go-ahead):**
      1. *Class weight instead of SMOTE*, same E3 RF and inputs, only the imbalance method
         changes (weights 1/5/10/50 as in `configs/tree_baselines.yml`). Why: SMOTE multiplies
         the 7 sparse train positives into about 350 rows. Effort: config/arm change and a rerun
         of minutes; no feature changes. Early hint: 33 vs 57 sparse false positives in the
         no-SMOTE LightGBM arm (confounded).
      2. *Feature fix*, if 1 is not enough: set `format_share_*`, `new_counterparty_rate` and
         `*_inter_arrival` to missing when an account has <= 3 window transactions, so the model
         never sees the misleading 100% values. Effort: edit `src/features/transaction.py` /
         `temporal_behavior.py`, add tests, rerun notebook 03 and the tree modules (about half a
         day, unmeasured). Imputation is train-fitted median, so also consider an explicit
         "sparse" indicator; decide before running.
      3. *Train-2* (about 85 positives), the largest: full rerun (about a day, unmeasured);
         steps and caveats in "Open decisions".
      **Success criteria for every option (validation only, fixed before running):** sparse
      false positives in the validation Top 100 fall below 57; hits@100 does not fall below 12;
      AP difference vs the current final model reported with the paired, class-stratified
      500-draw bootstrap (PLAN §7/§10 rule: "helps" only if the interval is entirely above
      zero and AP improves in every seed). Report any result as a validation-only
      supplementary experiment; the existing test result stays the main result and test is
      not re-scored.
    - **Two kinds of "too little data":** (1) per-account data (2-3 transactions; extreme
      feature values); (2) few training positives (45; train-2 or a bigger dataset). The rank
      1-3 false positives come from both acting together (see "Correction" above).
    - **Fix options for per-account sparsity (none implemented; user chose to defer):**
      1. Longer observation window (for example 7 days): more evidence per account, but only
         Sep 1-10 is usable, so fewer snapshots, and everything must be rerun.
      2. Use neighbors' behavior (the multi-hop features below): compensates for thin own data
         and also targets STACK/CYCLE. Most promising for future work.
      3. Leave `*_inter_arrival` missing when an account has fewer than 3 transactions: needs a
         rerun; may help little because counts are already inputs.
      4. Show a "low evidence (n transactions)" flag in the dashboard: does not change ranking,
         small change, fits the "support investigators" framing.
      5. Accept and document as a limitation.
      Recommended for submission: 5, plus 4 if time allows. 1-3 would be validation-only
      supplementary experiments because test is used.
    - **Multi-hop money-path features (deferred by the user, "เก็บไว้ก่อน"; future work).**
      Current six graph features look only one hop (who the account transacts with), not what
      counterparties do next. Candidates, easiest first:
      1. Downstream forwarding share: share of the account's recipients that forward money
         within 24 h (targets STACK; start here; STACK is the biggest miss, 22/25).
      2. Longest time-respecting path through the account (each hop after the previous one).
      3. Cycle membership: money returns to the account within 3-4 hops (CYCLE).
      4. Amount preservation along the path (forwarded amount close to received amount).
      Plan: reuse the cutoff-safe graph in `src/features/network.py`, compute with NetworkX,
      add tests for no post-cutoff data and no neighbor labels, score on validation only, compare
      with paired bootstrap, check whether missed STACK/CYCLE positives move up. Caveats: these
      resemble how the simulator defines STACK/CYCLE, so treat them as label-adjacent (report
      with and without, E5-style) and do not over-claim a gain; bound cycle length (graph has
      about 250k nodes); rough unmeasured estimate half a day for 1 and 4, another half to one
      day for 2 and 3.

44. **Item-43 step 1 executed after explicit user go-ahead (2026-10-18).**
    Same E3 RF (300 trees, leaf=5, sqrt), 67 features, seeds 42/43/44; only
    imbalance handling changes: class weight 1/5/10/50 vs SMOTE 2,250. All 15
    fits completed. Reproduced reference ensemble: AP 0.096537, Top-100 hits
    12, sparse FP 57; Top-25 hits 8, sparse FP 16. Weight 5: AP 0.096355,
    hits 12, sparse FP 50; Top-25 hits 8, sparse FP 11; all three sparse
    positives retained. Total FP@100 is still 88 (composition changes).
    Weights 1/10/50: AP 0.093536/0.090537/0.071018; hits 12/11/10;
    sparse FP 64/54/54. Five hundred paired stratified account bootstraps:
    weight-5 AP difference -0.000182 [-0.058674, +0.052573]; sparse-FP@100
    difference -7 [-17.525, +3]. No arm improves AP in every seed, and no AP
    interval is entirely positive. Weight 5 passes the point operational
    criteria only; **no arm passes all predeclared success criteria**.
    Reference false positives at ranks 1/2/3 move to 9/4/10 with weight 5;
    positive reference rank 4 moves to 7, so those case errors persist.
    New CLI: `python -m src.models.rf_sparse_balance`; config/report:
    `configs/rf_sparse_balance.yml`, `reports/rf_sparse_balance.md`; notebook
    08; outputs gitignored under data/processed/rf_sparse_balance. Full suite
    61 passed (three existing SHAP pending-deprecation warnings). No feature
    edits, dataset change, train-2, main-model config change or test scoring.
    User authorized step 1 first; steps 2/3 remain separate follow-up work.

45. **Item-43 step 2 executed after user go-ahead (2026-10-19).**
    Validation-only RF+SMOTE reliability ablation, same RF/SMOTE2250/seeds
    42/43/44 and original 45 train positives. For <=3 external transactions,
    mask seven format_share columns, new_counterparty_rate and three
    inter-arrival columns before train-only imputation/scaling. Primary arm:
    masked (67 columns); secondary: masked + indicator (68). All 9 fits done.
    Original AP/hits100/sparseFP100/sparseTP100 = .096537/12/57/3;
    masked = .039662/11/79/2; indicator = .041928/10/81/2.
    Both reduce AP in every seed and fail all predeclared success gates.
    Paired 500-draw conditional AP differences: masked -.056875
    [-.133903,-.010361], indicator -.054608 [-.131451,-.002594]. Sparse FP
    differences +22 [14,31] and +24 [17,32]. Both candidates are rejected.
    Reference inputs reproduce NPZ and scores match step 1 within 1.11e-16.
    This does not prove the original hypothesized causal mechanism. SMOTE
    may interpolate the indicator to fractional synthetic values. CLI:
    python -m src.models.rf_sparse_features; config/report with same basename;
    notebook 09. Outputs in data/processed/rf_sparse_features. Full suite:
    65 passed (three existing SHAP warnings). Test not loaded, core feature
    extraction/main-model/app unchanged, no train-2 or new dataset. Next
    planned experiment is train-2, with a separately fixed validation-only
    evaluation. User commits changes themselves.

46. **User requested a single HI-Medium experiment notebook and supplied files
    (2026-10-19).** Created notebooks/10_hi_medium_experiment.ipynb as a single
    repo entry point (depends on src/). Fixed a leading Thai character in the
    raw Patterns filename only. Real-data profile executed: 31,898,238 rows,
    2,076,999 account numbers, 2,756 attempts, 24 ambiguous account numbers.
    Same original train/validation windows and Option E: train 562,984 rows,
    247 positive /562,737 negative; validation 327,935 rows,203/327,732.
    Sparse train18 positive/51,398 negative; validation24/6,956. More positives,
    still severe imbalance; no evidence yet of ranking improvement. Daily
    activity collapses after Sep16, with a tail through Sep28; early windows
    avoid the tail. Source hashes/catalog recorded. MODE='profile' is default;
    MODE='experiment' runs original67 features, RF baseline/positive bootstrap/
    SMOTE/class-weight5, seeds42/43/44, paired500 draws within Medium and
    descriptive Small comparisons (Top100 and equal review fraction). No
    paired cross-dataset inference or reuse of Small's absolute success gates.
    Real Medium feature/model run NOT started; full workflow tested with
    synthetic fixtures. Medium human audit/dataset gate pending. Actual profile
    outputs: data/processed/hi_medium_experiment/20261019_003446_661159.
    Profile streams the source but feature stage materializes a window (9.15M
    raw train transactions), so RAM remains a material limitation. Tests cover
    streamed label agreement, future cutoffs, train-only medians and independent
    comparison populations. No test scoring, main-model change or commit.
    This Medium task supersedes the previous train-2-first ordering for current
    work; train-2 remains unimplemented. See reports/hi_medium_profile.md.

47. **User completed real HI-Medium notebook run; outputs reviewed (2026-10-19).**
    Run data/processed/hi_medium_experiment/20261019_004438_990243: manifest
    experiment_complete, no Test. Verified saved IDs/labels, all 12 per-seed
    and 4 ensemble metrics, and 2,000 bootstrap rows preserving 203/327935.
    Baseline/bootstrap2250/SMOTE2250/CW5 AP .091263/.072105/.111098/.087994;
    hits100 26/23/30/22; sparseFP100 32/26/48/21; sparseTP100 7/5/9/5.
    SMOTE improves AP in all seeds but paired difference +.019835
    [-.005669,+.047788] crosses zero; sparseFP vs baseline +16 [3,24]. CW5
    reduces sparseFP but loses4 hits. Bootstrap AP difference -.019158
    [-.031889,-.005015]. Cross-dataset comparisons descriptive, not causal:
    Small SMOTE12/52Top100 vs Medium30/203; equal0.1%review Small12/83
    (recall23.08%) vs Medium41/328 (20.20%). Sparse errors are not solved.
    Report reports/hi_medium_experiment.md. Main model/Test unchanged; Medium
    audit pending. Next useful analysis: Medium sparse FP/TP cases and seed
    stability before further experiments. One fit has elapsed-time outlier
    2623s; no diagnosis or new fitting during this review. Preserve user's
    notebook outputs/edits; no commits.

48. **User requested the HI-Large experiment notebook (2026-10-19).** Created
    notebooks/11_hi_large_experiment.ipynb, preserving notebook10 and its saved
    outputs. Local Large files exist: Trans17,052,760,651 bytes, Patterns
    13,994,808, accounts147,691,860 (optional). Header/sample rows checked only;
    NO real full-source Large profile, FX/features or model run executed.
    Default MODE='profile'; experiment mode uses original67 E3, same RF/seeds,
    baseline/bootstrap2250/SMOTE2250/CW5, 500 paired draws within Large. New
    output root data/processed/hi_large_experiment. Large has August rows but
    Sep1-4/labelSep6 and Sep3-6/labelSep8 are retained for calendar alignment;
    this is a phase/population confound, not a causal training-size experiment.
    Full-source hashes/coverage/positives are computed only when run. CSV
    chunks bound input batches, not the retained account-bank set or feature
    stage RAM. Small results are read only; newest compatible complete Medium
    reference auto-selected (currently20261019_004438_990243), with optional
    MEDIUM_REFERENCE_DIR override, configuration checks and score/hash checks.
    Synthetic end-to-end tests cover all arms, train-only medians, exclusion of
    August from observation features, reference preservation/selection and no
    test outputs. Main model/Test remain unchanged; no commits.

49. **User completed real HI-Large run; saved outputs verified (2026-10-19).**
    Run data/processed/hi_large_experiment/20261019_031756_011235 is complete,
    12 fits/4 ensembles/500paired draws per arm, no Test. Independently checked
    finite67-column inputs, IDs/labels, all per-seed/ensemble metrics and2000
    bootstrap rows; Medium reference hashes unchanged. Raw179,702,229 rows,
    2,099,541 IDs,16,467 attempts,16,496 ambiguous IDs excluded (audit this
    much higher count vs Medium24). Train407,676/222 positives; val297,155/209;
    sparse train10pos/34,492neg; val6pos/6,865neg. Baseline/bootstrap/SMOTE/CW5
    AP .169319/.148564/.179409/.171163; hits100 36/34/38/36; sparseFP1/2/5/2.
    SparseTP100=0 in ALL arms (missed all6); lower sparse FP is not proof that
    sparse detection is solved. SMOTE AP gain+.010090[-.009371,+.028675], all
    seeds positive but interval crosses0. Bootstrap degrades AP. Equal0.1%
    SMOTE Small12/83 recall23.08%, Medium41/328 20.20%, Large45/298 21.53%.
    Large highest point AP/precision, but fewer real train positives than Medium
    (222 vs247), different populations/calendar phase and resampling ratios.
    Do not claim source size caused gains or replace used Small Test. Report:
    reports/hi_large_experiment.md. Next read-only work: six missed sparse
    positives and ambiguous-ID exclusions; human gate audit still pending.
    No fitting, Test evaluation, notebook edits or commits during review.

50. **Large pass criteria and work split drafted (2026-10-19, draft, not agreed).**
    `docs/large_pass_criteria.md` holds the draft; read it there, do not treat
    it as decided. Summary: Gate 1 (data) before any Large test: human audit of
    40 Large attempts, check of the 16,496 excluded ambiguous account numbers
    (positives lost), test dates fixed beforehand. Gate 2 (frozen Large RF +
    SMOTE 2,250, scored once on a new Large test): primary metric AP with a 95%
    class-stratified bootstrap interval; pass = paired AP difference vs rule B
    entirely above zero; a crossing interval is reported as "no evidence of a
    gain". Precision@100, Lift@100 and per-seed AP are supporting, with no
    minimum numbers; sparse-positive recall and sparse FP are reported as
    limitations, with no thresholds (only 6 sparse validation positives).
    "AP improves in every seed" was dropped as a pass condition (it was our own
    reading of PLAN's "consistently"). Small's 57 FP / 12 hits are not used for
    Large. Sources: Dwork et al. arXiv:1506.02629 (fix analysis before the holdout,
    score once); web docs for stratified bootstrap; two AML arXiv papers
    (2604.23494, 2608.15447) found by search and NOT read in full, so confirm
    before citing. No source sets a minimum hits, K or sparse-recall target;
    those are team decisions. Rule B and random baselines for Large do not exist
    yet. Work split: the friend (holds raw Large) checks the 6 missed sparse
    positives, the 16,496 exclusions and seed stability, builds the Large audit
    pack, computes rule B/random on validation and sends the small result files;
    a team member reviews the audit pack by eye. Medium is out of scope for this
    plan. The sign-off table in the doc is empty; advisor not yet consulted.
    No code run, no Test scored, nothing committed.

51. **Team sync check, HI-Large human audit and Gate 1 status (2026-10-25).**
    Commit ccd3ef3 (teammate, 2026-10-20) added the independent August Large run,
    the review pack ZIP, `app/large_dashboard.py` and the calendar protocol; see the
    two sections at the end of this file. `reports/small_md5_check.md` (commit
    468a40c, not yet pushed at time of writing): the Small all-feature CSVs on the
    user's machine match the 2026-10-16 MD5 values; the teammate's Mac copies
    (mtime Oct 12) do not, cause unverified (probably an older run).
    `reports/advisor_summary.md` was deleted at the user's request (a copy was kept
    only in a session scratchpad, not in the repo).
    - **Large human audit done.** Romnalin reviewed all 40 attempts on 2026-10-25
      from the pack extracted to gitignored `data/interim/hi_large_audit/human_audit/`:
      40 agree, 0 disagree, 0 corrections. Signed copy
      `reports/hi_large_human_audit_sample.csv` (first seven columns byte-identical
      to the pack). Recorded in a new HI-Large section of `reports/dataset_gate.md`
      (item 10 only; items 1-9 were not run on Large with `validate.py`).
    - **Audit observations (no Option-B decision changed):** 10/40 attempts have a
      single transaction, so their typology shape is not visible (attempts 1599
      SCATTER-GATHER and 13744 RANDOM are the same account pair); FAN-IN/FAN-OUT
      reds may qualify via an outflow in another attempt, sometimes back to the
      original sender (rows 11, 16); accounts recur across attempts (800ED43D0,
      804682F80, 824BF4150 in 3335/6444/6709/6810/8970); multi-transaction RANDOM
      attempts are linear forwarding chains (21 middle accounts not positive from
      them); amount outliers 3,975,323,527.53 EUR (attempt 8375) and
      83,202,529.38 USD (attempt 15984). Option B does not test amount or delay.
    - **Reviewer traps:** the CSV must not be saved from Excel without care (Excel
      turned `2026-10-25` into `/` dates and can turn IDs into `8.22E+08`; final
      file verified clean); a file open in Excel is locked on Windows.
    - **`docs/large_pass_criteria.md` updated** (still DRAFT): Gate 1 status table
      (audit done; ambiguous-account check done for August only; test dates not
      fixed) and work-split progress.
    - **Team decision pending** (message drafted, see "Large test plan: team
      decision pending" below). Nothing about the Large test was run.

52. [The Streamlit app reviewed here is superseded 2026-11-01.] **Small dashboard review and ideas for friends/teammates (2026-10-29,
    nothing implemented, nothing committed).** `app/streamlit_app.py` (Small,
    validation only) was run locally and its top-10 queue read back from
    `dashboard_data.alert_queue()`.
    - **Layout:** six tabs: Alert queue (slider K, default 100; table with
      rank, account_id, score, proxy_label (evaluation only), inbound/outbound
      counts, totals, unique counterparties), Account profile (sidebar Account
      ID, SHAP button), Network explorer (one-hop ego graph), Transaction
      timeline, Portfolio monitoring, Limitations. The proxy_label column is
      for checking only; a real investigator would not have it.
    - **Real top 10 (validation):** label 0 at ranks 1, 2, 3, 8, 10, each with
      1-2 inbound and 1 outbound transaction; label 1 at ranks 4, 5, 6, 7, 9,
      mostly 22-27 transactions, except rank 6 (1 in / 1 out). Same finding as
      item 43. Counts are already visible in the queue table, so a reviewer can
      see which accounts have little data.
    - **Why label-0 accounts rank 1-3:** the model never sees labels. It scores
      only the 4-day observation window. Ranks 1-3 look like the early stage of
      a pass-through account (ACH share 1.0, recent inbound, all-new
      counterparties, gap features from 1-2 gaps). Label 1 depends on what
      happens after the cutoff (e.g. rank 6 forwards on Sep 8), which the model
      cannot see. About 1,657 sparse normal accounts vs 3 sparse positives in
      validation, so 2-3 transactions cannot separate them.
    - **Dashboard to-do:** (a) OBSOLETE (the Streamlit app is superseded):
      `hide_index=True` at `app/streamlit_app.py:67`. (b) A "low data" flag is NOT a to-do: the user
      rejected it as a band-aid (item 43); the counts are already shown.
    - **Fix options for sparse false positives** (tried: class weight 5, partly
      helps, items 44; masking 11 columns, worse, item 45). Not yet tried, in
      suggested order: multi-hop / neighbor features (compensates for thin own
      data, also targets STACK/CYCLE; label-adjacent, report with and without);
      train-2 (about 85 positives; validation-only supplementary experiment
      since test is used); longer observation window (fewer snapshots, full
      rerun); or accept and document as a limitation. Bigger data alone is not
      expected to fix it: Large September misses all sparse positives in
      Top 100 in every arm.
    - **Network explorer idea (not implemented):** today it is an Account-only,
      one-hop graph, not the typed Entity -> Account -> Bank graph in PLAN §6.1.
      Options, easiest first: (1) add Entity and Bank nodes with different
      shapes/colors (data exists from `kg_tables`); (2) two hops, time-respecting,
      observation window only, with a node limit; (3) color roles from
      observed behavior (receives only / receives then forwards / sends only),
      computed from pre-cutoff data and described as an approximation that is
      unreliable for sparse accounts; (4) interactive graph (pyvis or
      streamlit-agraph, new dependency); (5) an evaluation-only overlay of true
      roles from Patterns.txt, clearly labeled like proxy_label and never a
      feature. **The dataset has no "victim" concept**; do not draw or name
      victims. Use "upstream sender" / "downstream recipient". Entity ownership
      may look better than real data (simulator artifact, item 38). Suggested
      start: 1 + 2 + 3. Awaiting the user's go-ahead.

## Wording for the course report (วข314), agreed 2026-10-29

Applies **only** when writing or discussing the course report
(`reports/Template_รายงานฉบับสมบูรณ์_วข314_Full.docx`, chapters 4-7, and its
appendices) or documents for the teacher/advisor. Code, tests, reports in
`reports/*.md`, this file and team chat keep the internal names (rule B, Option
B/E, E0-E6), because the whole repo uses them. In the course report, teachers
cannot decode them, so use plain Thai and explain jargon once where it first
appears.

| Internal name | Write in the course report |
|---|---|
| rule B (E1) | วิธีที่ไม่ใช้โมเดล (จัดอันดับตามจำนวนคู่ค้าของบัญชี) |
| Option B / Option E / Option A | เงื่อนไขกำหนด label (บัญชีที่รับเงินแล้วส่งต่อให้บัญชีอื่น) |
| E0 | การสุ่มจัดอันดับ |
| E2 / E3 | features ธุรกรรมอย่างเดียว / เพิ่มจังหวะเวลาและพฤติกรรมการโอน |
| E4a / E4b | เพิ่มเครือข่ายการโอนระหว่างบัญชี / เพิ่มข้อมูลเจ้าของบัญชีและธนาคาร |
| E5 / E6 | ตัด features ที่ใกล้นิยาม label / เปลี่ยนนิยาม label |
| SMOTE / class weight | สร้างตัวอย่างบวกสังเคราะห์ / ให้น้ำหนักตัวอย่างบวกมากขึ้น |
| AP | ความแม่นยำเฉลี่ยของการจัดอันดับ (ยิ่งสูงยิ่งดี) |
| Hits@100 / Lift | จำนวนบัญชีที่เจอใน 100 อันดับแรก / เจอมากกว่าการสุ่มกี่เท่า |
| bootstrap interval | ช่วงความไม่แน่นอนของผล |
| cutoff / leakage | จุดตัดเวลา / ข้อมูลอนาคตหลุดเข้าโมเดล |
| sparse account | บัญชีที่มีธุรกรรมน้อยมาก (2-3 รายการ) |
| STACK / CYCLE | เงินไหลต่อเป็นทอด / เงินวนกลับที่เดิม |
| mule | ห้ามใช้ ให้เขียน "พฤติกรรมคล้ายตัวกลางฟอกเงิน" |

Keep "label" and "positive" as the team's chosen words. Always say
proxy-positive, never "confirmed mule" (see top of this file).

## Current status (2026-10-19)

**Best test result (one shot, 41 positives): E3 RF + SMOTE 2,250, AP 0.052, 8 of 41
positives in Top 100 (19.5% recall); rule B 0.0013. Validation ablation: Account graph
adds AP, Entity/Bank KG adds nothing over it. The test set is now used: do not re-score
after changing config, features or training data. Low class weight is the default for
LR; SMOTE 2,250 is the comparison arm. Teammate results merged: E0/E1 baselines (item 38)
match ours; learning curve (item 39) shows AP rising with real positives up to 45.**

**Latest supplemental runs (items 46-49): Medium and Large validation experiments
are complete. Large has highest point AP/precision, but misses all six sparse
positives in Top100. See reports/hi_large_experiment.md. Main result remains the
original Small Test; these are descriptive cross-dataset experiments.**

**Original Small problem (items 43-45): sparse-account false positives.** Normal
accounts with only 2-3 window transactions are ranked above real positives (16 of 17
false positives in the validation Top 25, 57 of 88 in Top 100; ranks 1-3 are examples).
Working hypothesis (not established causally): share/rate features become extreme
(0 or 100%) for sparse accounts, and the pattern may be learned from only 7 sparse
train positives, multiplied by SMOTE. The signal is real but
weak (sparse positives exist, e.g. rank 6, STACK), so sparse accounts must not be dropped.
Fix step 1 completed: class weight 5 reduces sparse FP 57 -> 50 with 12 hits,
but no AP improvement/evidence; full success rule not met (item 44). Step 2 is now
complete: masking 11 share/rate/gap columns, with/without indicator, worsens AP,
sparse FP and hits; reject both (item 45, reports/rf_sparse_features.md). Earlier
proposed step3 train-2 remains unimplemented; user pursued Medium/Large instead.
For the original Small follow-up only, success =
sparse false positives in validation Top 100 below 57, hits@100 not below 12, bootstrap AP
rule; validation-only, test not re-scored. Dataset stays HI-Small.

| Feature set | Numeric inputs | Status |
|---|---:|---|
| Transaction | 33 | Implemented and run on all snapshots |
| Transaction + six Account graph features | 39 | Implemented and run |
| Transaction + temporal/behavioral (E3 baseline) | 67 | Implemented and run |
| Transaction + temporal/behavioral + Account graph (initial E4a) | 73 | Implemented and run |
| Transaction + temporal/behavioral + Account graph + Entity/Bank KG (E4b) | 81 | Implemented; validation only |

Snapshot rows / positives: train 141,366 / 45; validation 82,412 / 52;
test 82,257 / 41. Option E and the dates in `configs/data.yml` are unchanged.
Preprocessing selects explicit feature columns, separates account IDs/labels,
and fits median imputation + StandardScaler on train only. Validation/test
use transform only. Saved matrices were read back and are finite.

Evidence:
- `reports/transaction_feature_summary.md`
- `reports/graph_feature_summary.md`
- `reports/model_input_summary.md`
- `reports/temporal_behavior_summary.md`

Reproduce from repo root with project `.venv` and local HI-Small raw files:
run `notebooks/03_features.ipynb` in order, steps 1–10. It generates snapshot
CSV tables, four feature-set NPZs per split (12 total), four train-fitted
preprocessing pipelines and the example ego graph PNG. NPZ files contain
X, y, account_ids and feature_names; read with `allow_pickle=False`.
Load preprocessing pickle files only from trusted local runs.
Validate with `.venv/Scripts/python -m pytest -q` (Windows) or
`.venv/bin/python -m pytest -q`; latest completed result is 55 passed, 1 skipped
(2026-10-18, after merging the learning-curve and baseline modules with the tree/KG work).

Model stages, after notebook 03 (all validation only unless noted; outputs are gitignored):

```
python -m src.features.kg_tables            # E4b Entity/Bank KG features + 81-input NPZs (~1 min)
python -m src.models.tree_baselines         # E0/E1 + RF/LightGBM grid (~7 min)
python -m src.models.tree_uncertainty       # paired bootstrap of the best arms (~2 min)
python -m src.models.tree_ablation --stage ablation   # E2/E3/E4a/E4b/E5 (~10 min)
python -m src.models.tree_ablation --stage tuning     # hyperparameter grid
python -m src.models.e6_label_robustness    # Option A labels (~6 min)
python -m src.models.explain_and_errors     # error analysis, SHAP, label shuffle (~4 min)
# streamlit run app/streamlit_app.py       # SUPERSEDED, do not use
python -m src.visualization.investigation_server   # primary dashboard: React workspace on http://127.0.0.1:8765
python -m src.models.tree_test_eval         # ONE-SHOT test scoring; already used, do not rerun
```

Where results live: `reports/tree_baselines.md`, `tree_ablation.md`,
`explain_and_robustness.md`, `final_report.md`; settings in `configs/tree_baselines.yml`.
Dashboard/explanations use the final model E3 RF + SMOTE 2,250, frozen before the test run.

## Open decisions and limitations

- **E1 rule (decided 2026-10-16):** B, `unique_all_counterparties`, primary; A
  (`forwarded_within_24h`) only as a flagged reference; C (`abs_total_flow`) was
  deliberately not run, to avoid choosing a rule from results. Results are in
  `reports/baselines.md` and item 38. Done; do not re-open without a reason.
- **Advisor confirmation:** the repository does not yet record an answer
  to the planned 2026-10-07 discussion. E is adopted, not blocked pending
  approval. Do not invent advisor sign-off or silently change the rule.
- **Second train snapshot (MAIN NEXT STEP, NOT implemented; a teammate will
  build it, 2026-10-16). Supported by the learning curve (item 39): AP and
  hits@100 rise at every step from 15 to 45 positives.** Idea: add a train-2 snapshot (observation Sep 2-5,
  embargo Sep 6, label Sep 7) so training has ~85 real positive rows (82
  accounts) instead of 45. SMOTE/class weight add no real data; this is the only
  way to add real positives inside Sep 1-10 without changing label rules or
  dataset. The user and the advisor both consider 45 positives too few.
  Current state verified: `configs/data.yml` has one train snapshot; train
  tables are 141,366 rows / 45 positives.

  **Update 2026-10-18 (conflict between plans, needs a team decision):** the RF/LightGBM
  models (E2/E3/E4a/E4b/E5) were trained on the 45-positive train set and the test set was
  scored once (item 40). Adding train-2 now means refitting everything and re-scoring
  test, so the current test result could no longer be reported as a clean single
  evaluation; a fresh evaluation plan (for example refit on train + validation, or a new
  held-out snapshot decided before looking at results) must be agreed first. Plan and
  pass criteria below still apply.

  ```
  Sep          1   2   3   4   5   6   7   8   9   10
  Train        [obs x4     ]  emb lab
  Train 2          [obs x4     ]  emb lab
  Validation           [obs x4     ]  emb lab
  Test                         [obs x4     ]  emb lab
  ```

  | | Current train | With train 2 |
  |---|---:|---:|
  | Positive rows | 45 | ~85 (82 accounts) |
  | Label 0 rows | 141,321 | ~254,023 |

  **What it does and does not fix.** It fixes the *training* sample size. It
  does NOT fix the small validation/test samples (52 and 41 positives), so a
  small improvement may not be distinguishable from noise. Honest expectation:
  the likely outcome is "inconclusive", not a clear win. This is why pass
  criteria must be fixed before running (below). The snapshot is worth doing
  regardless of the verdict: the final model should be trained on as many real
  positives as possible. The criteria decide only whether a gain may be *claimed*.

  **Pass criteria (decided by the user 2026-10-16; taken from PLAN §7 and §10,
  which already require PR-AUC with bootstrap 95% confidence intervals and forbid
  claiming a gain unless the frozen metrics improve consistently). Apply the same
  rule to every comparison (train-2, RF/LightGBM vs LR, E3 -> E4a -> E4b).**
  - Layer 1, data must be correct (all required): (1) train-2 yields about 40
    positives (expected 85 rows total; investigate any big difference); (2)
    validation and test feature tables unchanged. MD5 of the files before any
    change (2026-10-16), in `data/processed/`:
    `HI-Small_train_all_features.csv` `1c3277f2052497a69a60527e1fcca5c4`,
    `HI-Small_validation_all_features.csv` `93c3222a8f259e3444c76209b4b08098`,
    `HI-Small_test_all_features.csv` `1ebf20bfb9f33aa56b8729c751075505`;
    (3) no account is both label 1 and 0 within a snapshot, features use only
    pre-cutoff data, preprocessing is fit on the combined train only; (4) the
    full test suite passes plus a new split test for `train_2`; (5) label-shuffle
    AP stays below real-label AP.
  - Layer 2, model result, compared on the same validation with the fixed
    setting E5 48 inputs, L1, C=0.01, SMOTE 2,250, seeds 42/43/44. Reference:
    mean AP 0.088936, seed SD 0.014074, Hits@100 = 11 in every seed.
    Compute the paired, class-stratified validation-account bootstrap (500
    draws) of the AP difference, new minus old, with the existing
    `src/evaluation/uncertainty.py` (as in `reports/robustness.md`).
    *Helps:* the 95% interval of the AP difference is entirely above zero AND
    AP improves in every seed. *No evidence of a gain:* the interval crosses zero
    (report it this way; it is a valid result, not a failure). *Worse:* the
    interval is entirely below zero. Always also report the Top-100 hits.
    "Every seed" is the assistant's reading of PLAN's "consistently"; PLAN does not
    define it further.
  - Withdrawn: an earlier draft used "mean AP up by more than ~0.014 (the seed
    SD)". It had no source and ignored validation-sampling noise. Do not use it.
  - Known limit: the bootstrap resamples validation accounts only and does not
    refit models, so it excludes training variability; the every-seed condition
    covers that roughly. With 52 validation positives, a small gain will most
    likely read "no evidence of a gain". That alone does not justify Medium; see
    the Medium bullet below.
  - If the AP does not move or gets worse with correct data, the bottleneck is
    probably features or the proxy label, not sample size: go to E4b Entity/Bank
    features or revisit the label rule. Medium would not help in that case.

  **Known caveat (the earlier "no leakage" statement was too generous).**
  Train-2's label day (Sep 7) is after validation's observation end (Sep 6), so
  training labels would include information that was not yet known at the
  validation cutoff: a 1-day look-ahead that slightly favors validation results.
  For test it is causal (test observation Sep 5-8 contains Sep 7). Record this in
  any report. Also: 3 positive accounts appear in both train snapshots (correlated
  rows); validation/test rows stay unchanged so comparisons remain valid.

  **What was tried and reverted (reuse it, do not redo the analysis).**
  1. `configs/data.yml`: append under `temporal_design.snapshots` a `train_2`
     with observation 2022-09-02 00:00:00 to 2022-09-05 23:59:59, embargo_date
     2022-09-06, label 2022-09-07 00:00:00 to 23:59:59. The generic tests in
     `tests/test_splits.py` already loop over every snapshot; add a test that
     train_2's label end precedes validation's label start and lies inside the
     test observation window.
  2. `src/models/preprocessing.py::prepare_model_inputs` rejects duplicate
     `account_id` in train, so it must change: add `train_names=("train",)`,
     check uniqueness *within* each train snapshot *before* concatenating, then
     concatenate and fit the imputer/scaler on the combined table (the first
     attempt checked after concatenating and failed one test). Add tests for
     stacking and for duplicates within one snapshot.
  3. `notebooks/03_features.ipynb` loops over `snapshots`, so train_2 tables are
     built automatically (FX rates stay fitted on the *train* observation end).
     Add a final step that writes the combined-train model inputs and the new
     preprocessing pickles to a *separate* folder (for example
     `data/processed/train_plus/`) with the same file names, so the existing
     45-positive results stay reproducible and downstream modules (they take an
     `input_dir`) can be pointed at it. Many modules hard-code the `HI-Small_`
     file prefix, which is fine here.
  4. `nbconvert` is not installed in `.venv`; run the notebook cells by executing
     the code cells in order with Python (or install nbconvert/jupyter if
     allowed), then verify the MD5 values above.
  5. Rerun only what decides the question (fixed E5 setting, three seeds, plus
     label shuffle), not every earlier experiment.
  Time estimate (not measured): code changes under an hour; notebook 03 ~20-30
  min (a bit more with one more snapshot); fixed comparison a few minutes; full
  test suite ~3.5 min. An earlier "several hours" claim was an over-estimate.

  **Related options discussed (decisions, not tasks):**
  - *Replace HI with LI-Small? No.* LI has fewer laundering patterns (117 attempts
    vs 370; 3,565 vs 5,177 laundering transactions), so it would likely give fewer
    positives, and the paper says LI is harder. Use LI only as a robustness check
    if at all. Switching needs a single `variant` setting because the
    `HI-Small` file names are hard-coded in several modules, configs and
    notebooks.
  - *Medium (HI-Medium, ~31M rows)?* Only if, after train-2, results are still
    inconclusive because of the small samples. It likely has several times more
    laundering transactions but spans only about 16 days (check). Cost: a large
    CSV in pandas (the Small notebook already peaks around 2.4 GiB RAM), rerun of
    everything, re-check of label rules and of the Sep 1 / tail issues. Cheap first
    step: download only `HI-Medium_Patterns.txt` and count attempts. Trigger
    (PLAN §3, "pull on demand if Small-scale results warrant it"): one interval
    crossing zero is not enough; consider Medium when the bootstrap intervals are
    so wide that most research questions in PLAN §2 cannot be answered on Small.
    Decide with the user/advisor, since it changes scope and schedule.
  - *Drop validation and use train + test only? No.* Validation is for choosing
    settings; choosing on test makes test results optimistic. Better: choose on
    validation, then refit on train + validation (positives 45 -> 97, or ~137 with
    train-2) and score test exactly once after freezing choices.
  - *Cross-validation?* Random stratified k-fold inside train is optimistic
    (same time window, graph neighbors) and gives ~9 positives per fold. Use it
    only to supplement hyperparameter selection (SMOTE/preprocessing must be
    inside each fold); keep the temporal validation/test as the main results.
  - *Learning curve:* done (item 39, `reports/learning_curve.md`).
  - *Option A for the label (E6, already pre-registered as a sensitivity run)*
    would add positives by counting non-intermediary endpoints, but changes the
    meaning of the label.

- **Small positive sample:** ranking metrics will be noisy; report uncertainty
  and preserve validation/test prevalence. No benefit from graph or temporal
  features has been established before model comparisons.
- **FIFO is a proxy:** opening balance/provenance are unknown, matching is
  censored at cutoff, and same-time outflows precede inflows. Duration/forwarding
  thresholds and split/dormancy indicators are design hypotheses. Behavioral
  features overlap structural label rules and need the documented E5 ablation.
  `pass_through_ratio` duplicates `forwarded_within_24h`; account for this when
  selecting features and interpreting importance.
- **Remaining FE:** additional planned centrality, community and neighborhood
  features are not implemented (Entity/Bank KG features exist, E4b). No GNN or graph
  database is required for the current baseline.
- **Slides:** check for stale EDA figures/claims. Current full-period medians
  are 7 vs 6 counterparties and 29 vs 34 transactions; the previous
  "positives are more active/move more money" claim was an artifact.
  Concrete checklist (Canva deck "Project Project DSI314", design ID `DAHWTZQ9u0A`;
  page numbers from 2026-10-05, not re-checked since):
  - p.11 account aggregation shows 735 / 399,454 / 112,456 / 2,435; current full-period
    values after Option E are 735 positives, 164,923 negative/unknown, 346,987
    insufficiently observed (`reports/proxy_label_summary.md`).
  - p.12 suspicious vs normal: "counterparties 7 vs 4" -> 7 vs 6; drop "positives are more
    active"; replace `account_activity_by_label.png` and `amount_distribution.png` with
    the regenerated files in `reports/figures/`.
  - p.10 says HI-Small and LI-Small both pass 10/10; LI-Small item 10 (human audit) was
    never done (known, user chose not to fix yet).
  - The deck predates all model results (built before 2026-10-12); it likely lacks the
    test result, baselines comparison, E4a/E4b finding and limitations. Not verified.
- **Teammate commits carry `Co-Authored-By: Claude` lines** (items 40-42), against this
  repo's convention. Do not rewrite history; just mention it for future commits.

- **Synthetic-data caveats from the dataset paper (2026-10-16):** `Is Laundering`
  is transitive and includes some "natural" laundering; laundering entities
  own/control all accounts of a pattern, so Entity-based E4b features may be
  inflated by a simulator artifact (say so when reporting E4b); small parameter
  changes can change the laundering rate a lot; self-transfers, Reinvestment, the
  Sep 1 spike and the tail after Sep 10 are not explained by the paper.
- **Questions for the advisor (still unanswered):** is 45 train positives enough
  or should train-2 be added; confirm Option E (self-transfers); is the 1-day
  look-ahead of train-2 on validation acceptable.

## Handoff notes for the next person (2026-10-16)

- **Why this section exists:** the previous maintainer asked that everything be
  written down because their computer might fail. Treat it as the current to-do
  list and as a list of traps.
- **Working agreements with the user:** the user makes their own git commits (do
  not commit or push; hand over a message; no Claude Co-Authored-By line); do not
  start implementing after a discussion or advisor feedback until the user
  explicitly says to go ahead; answers to the user are in short Thai, one step at
  a time, with counts checked before claims.
- **Commit state (2026-10-16):** E0/E1 baselines and the first handoff update
  were committed by the user (`bf573bd`, `d0abd56`). Uncommitted at time of
  writing: `src/models/learning_curve.py`, `configs/learning_curve.yml`,
  `tests/test_learning_curve.py`, `reports/learning_curve.md` and this
  `CLAUDE.md` edit. The kernel-metadata-only change in
  `notebooks/03_features.ipynb` (Python 3.12.4 -> 3.13.11) was not committed;
  it carries no content.
- **Data files:** raw and processed data are gitignored. If the machine is
  replaced, re-download HI-Small/LI-Small (README quickstart), run
  `notebooks/03_features.ipynb` steps 1-10, then notebooks 05-07 or the module
  entry points named in `reports/*.md`. Load pickles from trusted local runs only.
- **Traps found so far:** Top-K metrics must use expected hits within ties
  (`src/evaluation/metrics.py`; label-sorted inputs once inflated results); many L1
  fits time out at the configured budget, so compare only settings that converge
  for every seed; Windows tool calls time out at 120 s, so run long jobs in the
  background; `pass_through_ratio` duplicates `forwarded_within_24h`,
  `txn_per_hour` = `txn_per_day / 24`, and `format_share_reinvestment` is constant
  in train.

## Next session — start here

1. All planned core work is done on the 45-positive training set (E0-E6, RF/LightGBM, SHAP,
   dashboard, final report). Review `reports/final_report.md`, `reports/baselines.md`,
   `reports/learning_curve.md` and the result reports for wording before submission.
2. Team decision: build the second train snapshot (the teammate's plan; see "Open decisions"
   for steps, MD5 checks and pass criteria)? It is the most likely way to add real positives, but
   the test set is already used, so agree a fresh evaluation plan first and rerun everything
   (features, models, bootstrap, E6). Apply the PLAN §7/§10 bootstrap pass rule and report the
   result honestly, including "no evidence of a gain".
3. Optional: richer graph features for STACK/CYCLE, a label definition that differs more from
   Option B, human review of SHAP top cases, slide updates (stale EDA numbers).
4. Only if train-2 results are indistinguishable from noise: consider HI-Medium (count attempts
   in its Patterns file first).

Current problem list agreed with the user on 2026-10-18 (see item 43), most important first
(this list supersedes items 2-4 above where they differ):
1. **Sparse-account false positives (main problem).** Step 1 (same-RF class weights) was
   explicitly authorized and completed; see item 44 and reports/rf_sparse_balance.md.
   It does not pass the full success rule. Step 2 was subsequently authorized and
   completed (item 45): masking 11 columns with/without indicator worsens ranking;
   reject both arms. Train-2 remains the next planned experiment. A dashboard warning
   flag was rejected as the main fix. Keep the main model and used test result unchanged.
2. **Train-2.** Earlier the assistant recommended not doing it (test already used). It is now
   fix step 3 with a concrete goal (fewer sparse false positives), so decide it together with
   problem 1. If done: validation-only supplementary experiment; current test stays the main
   result; test is not re-scored.
3. Advisor questions still unasked: is 45 enough; confirm Option E; (train-2 look-ahead only if
   train-2 is done). Worth showing the advisor the sparse false-positive finding as well.
4. Fix stale slide numbers (checklist under "Open decisions" -> Slides) and add model results to
   the deck.
5. Add the item-43 findings to `reports/final_report.md` / error analysis (sparse accounts are
   16/17 false positives in Top 25 and 57/88 in Top 100; capacity curve plateaus after K=50).
6. Keep multi-hop money-path features as future work (deferred by the user).

No feature inputs may include Patterns, typology, attempt membership,
Is Laundering, proxy labels, raw identifiers or transactions after the
observation cutoff. IDs are join keys only. A still covers Feature Engineer B
(vacant); C owns modeling/evaluation, D explainability/product per PLAN §17.

## Independent August HI-Large reference (2026-10-20, completed validation run)

The user explicitly authorized downloading and running Large locally. Separate entry point:
`python -m src.models.hi_large_experiment --stage audit|prepare|features|evaluate`
(run each stage in order, not the literal pipe-delimited string). Config:
`configs/hi_large_experiment.yml`; outputs: `data/processed/hi_large_experiment/`;
bounded-memory partitions, feature pickles and logs: `data/interim/hi_large_experiment/`.
Do not start a second prepare process over incomplete partitions. Prepare follows the Kaggle
download and verifies its exact byte count before writing `prepared.json`.
Run `python -m src.evaluation.hi_large_review` afterward to verify saved scores/SHAP,
independently check six low-activity ledgers, and build the report/ZIP without refitting.

This is an independent validation-only experiment, not a new score on the used Small test.
Frozen before fitting: train observation Aug 1-4, label Aug 6; validation observation Aug 3-6,
label Aug 8, 2022; E3 67 inputs, RF/SMOTE 2,250, seeds 42/43/44. Sparse means at most four
external observation transactions, an operational definition rather than a label rule.
Large's longer calendar is not fully used for training in this first comparison.

Verified: 179,702,229 transaction rows, no missing cells, valid timestamps and finite/nonnegative
amounts; local SHA256 and exact byte sizes in `docs/data_catalog.yml`. 16,467 patterns;
16,496 account numbers shared across banks in BOTH ownership and transactions; 63 ever
qualify under Option B, none on the selected train/validation label days. Train is 403,658
rows / 34 positives; validation 404,185 / 33. Ambiguity drops 10,876 otherwise-eligible train
rows and 856 validation rows, zero positives; 12/8 dropped account numbers have aggregate
flow >= included-population P99 (ambiguous merged totals, not a single bank-account balance).
Another 16 train / 11 validation horizon-qualified accounts are unlabeled due to insufficient
external in/out observation; these are NOT losses caused by ambiguity.

Validation AP: rule B 0.000239773; random mean 0.000113026 (200 draws, seed 0); RF seeds
42/43/44: 0.000303588 / 0.000359382 / 0.000393952; seed-mean score AP 0.000353420.
All model seeds AND their score mean have 0/33 hits@100. Top-100 overlaps are 57/58/65,
Spearman about 0.87–0.88. No gain claim or Large test scoring. The old "six sparse misses"
was NOT reproduced: <=4 external transactions identifies one positive, 82F84EDC0 (score 0,
tied ranks 374,719–404,185). A separate six-lowest-activity table is explicitly descriptive,
not the original six IDs. Do not change the sparse threshold to force a count of six.

The unsigned human-audit pack is complete (40 attempts, five per typology, 40 PNGs, sampled
transaction and cross-attempt outflow evidence). Any nonempty human review field prevents
audit regeneration. Report: `reports/hi_large_august_validation.md`; small files and both ZIPs:
`data/processed/hi_large_experiment/`. Scores NPZ is pickle-free; large partitions, feature
pickles and raw data are excluded from the review ZIP. Human sign-off and training on the
longer calendar have NOT been done. Bootstrap/label-shuffle were completed below. Core Small results
and configs are unchanged; do not turn this into a claim that more real training positives
have been tested (Large run has 34, versus 45 in Small).

Latest local suite: 59 passed, 1 skipped, 5 font/platform warnings (2026-10-20).
The three local Small all-feature CSVs still have Oct 12 mtimes; their MD5 values
do NOT match the historical Oct 16 reference checksums above, even after LF/CRLF
normalization. Local train/validation/test MD5: `fbb3b49633aa5bc66d4d714de28922a6`,
`facc5a1da8d382fc638549c7b8791efd`, `ed8ddf6256e7467391891702358fe54b`.
This task did not regenerate them, and their exact equivalence to the historical
reference artifacts was not established. Do not assert a historical checksum match.

**Large follow-up (2026-10-20):** `python -m src.evaluation.hi_large_diagnostics`
adds a 500-draw paired, class-stratified validation-account bootstrap, seed 42, using
frozen E3 seed-mean vs Rule B scores. AP difference +0.000113647, conditional 95% CI
[-0.000174602, +0.000612411]: no evidence of an AP gain. Hits@100 difference CI is [0,0],
a conditional fixed-score result, not certainty about future recall. Intervals exclude
training/selection uncertainty, prevalence uncertainty, and temporal/network dependence.

Five train-label permutations (1001–1005), fixed RF/SMOTE seed 42, keep 34 positives.
Actual seed-42 AP 0.000303588 exceeds all five shuffle APs (0.000065216–0.000123249).
This passes the negative-control sanity check but does not prove no leakage or establish
gain vs Rule B. Every shuffle also has 0 hits@100. CSV/NPZ scores, bootstrap draws/CIs and
diagnostic metadata are in the same output directory; regenerate the verified report and
ZIP with `python -m src.evaluation.hi_large_review`. No test evaluation or retuning.


## Team sync and dashboard (2026-10-20)

> **Superseded 2026-11-01:** `app/large_dashboard.py` and the Streamlit tunnel described here are no longer used (see "Dashboard decision"). The team-sync facts below stay valid as history.

User explicitly authorized pull, commit and push this turn, overriding the earlier
no-commit agreement for this handoff. Pulled six team commits through 6e7f6b9.
Keep the team's reports/hi_large_experiment.md (September, 209 positives, six sparse
cases, <=3 threshold) separate from reports/hi_large_august_validation.md
(August, 33 positives, <=4 threshold). The earlier failure to reproduce six was a
window mismatch, not evidence against the team's six cases. Their exact audit is pending.
Local Patterns converted to CRLF and with the final CRLF removed exactly reproduces
the team's fbe0425b5fc48a6cb27d93d5efeca25df3c9a79a6f4e2b450b43c7dc8b19b203 hash.

app/large_dashboard.py reads small saved artifacts only, with metrics, uncertainty,
ranked accounts, exclusions, unsigned 40-attempt audit and downloads. On a fresh
clone unpack the tracked review ZIP (README commands) before launching Streamlit.
Local port 8501; temporary Cloudflare quick tunnel verified via health and browser.
URLs depend on running local processes and are not persistent deployments.
Calendar preparation completed for configs/hi_large_calendar.yml; features/fits
have not run. The protocol is exploratory and does not override the team's draft
Large pass criteria or authorize test evaluation. No Large test has been scored.

Post-sync verification: 76 passed, 1 skipped, 5 dependency/platform warnings.
Notebook 11 now defaults to profile as its instructions and workflow test require;
existing experiment outputs are unchanged. The compact ZIP has 78 verified entries
including 40 audit PNGs and pickle-free score NPZs. Raw/interim remain ignored.

## Large test plan: team decision pending (2026-10-25)

Gate 1 of `docs/large_pass_criteria.md` is blocked on choosing the Large test
design before any result is seen. The August design (A) was dropped by the user
(34/33 positives, 0 hits@100). Remaining options:

| | B. September (teammate run, `reports/hi_large_experiment.md`) | C. Four snapshots (`reports/hi_large_calendar_protocol.md`, `configs/hi_large_calendar.yml`) |
|---|---|---|
| Train / validation | label Sep 6 / Sep 8 (same dates as Small) | labels Sep 5/12/19/26 / Oct 10 |
| Test | not fixed; proposed obs Sep 5-8, label Sep 10 (as Small) | reserved obs Oct 30 - Nov 2, label Nov 4 |
| Status | validation done (SMOTE 38/209 hits@100) | prepare done; features/fits not run |
| Pros | ready; directly comparable with Small | more training data; test far from train (closer to deployment); dates fixed before results; answers "do more real training positives help" |
| Cons | test adjacent to train; test dates not pre-registered yet | full rerun on the raw-data machine; unmeasured, roughly half to one day of compute; may score lower |

Neither design's result is predictable; choose on time and research question, not on
expected score. Ambiguous account numbers (Gate 1 item 2), two options proposed:
(a) keep excluding them and run a worst/best-case bounds check (lost positives all
missed vs all found; "material" only if the conclusion versus rule B changes; no
refit, minutes); (b) key labels by (bank, account) as real banking systems do, so
nothing is dropped, at the cost of changing label code and rerunning. Features and
rule B are already bank/account-keyed; only the label is account-number-keyed (item 24).
No source sets a numeric "material" threshold; the earlier 5% idea was dropped.

Message drafted for the user to send to the team (Thai; sending not confirmed):

> **B. ช่วงกันยายน** / **C. 4 snapshot** (pros/cons as above), then:
> 1. ทุกคนโอเคกับ B หรือ C?
> 2. รอบสิงหาคมใช้เวลาสร้าง feature กับ fit อย่างละประมาณเท่าไร และถ้าเลือก C ใครว่างรันบ้าง
> 3. ถ้าเลือก B ต้องกำหนดวัน test ก่อนรัน เสนอให้ใช้แบบเดียวกับ test ของ Small
>    คือดูธุรกรรม 5–8 ก.ย. แล้วเฉลยวันที่ 10 ก.ย. โอเคไหม
> 4. Large มีเลขบัญชีซ้ำข้ามธนาคาร 16,496 เลข ตอนนี้เราตัดทิ้งหมด ถ้าในนั้นมีบัญชีตัวกลาง
>    test จะวัดไม่ครบ มี 2 ทาง: ก. ตัดทิ้งเหมือนเดิม แล้วเช็กว่าผลสรุปยังเหมือนเดิมไหม
>    ถ้าบัญชีที่หายไปหาเจอทั้งหมดหรือหาไม่เจอเลย (ไม่ต้อง fit ใหม่); ข. ระบุบัญชีด้วย
>    ธนาคาร + เลขบัญชีแทน จะไม่ต้องตัดอะไรทิ้ง แต่ต้องแก้โค้ดสร้าง label แล้วรันใหม่
>
> The message also summarised the audit result and observations (item 51) and asked
> the team to decide on time and research question, not on expected score.

Next: wait for the team's answers; then fix test dates in `docs/large_pass_criteria.md`
Section 5, rerun the ambiguity check (or relabel) for the chosen window, compute rule
B/random on that validation, sign off, and score the Large test once. Other open items:
rebuild an advisor summary if needed, add sparse-FP and Large results to
`reports/final_report.md`, refresh stale slides.

## September Plan B execution (2026-10-27)

Poom instructed completing B first, then reconsidering C separately. This
supersedes the pending B/C selection above; no broader team/advisor approval
is inferred. Frozen design: `configs/hi_large_september.yml`; runbook:
`docs/hi_large_september_runbook.md`. Test observation Sep 5-8, embargo Sep 9,
label Sep 10 (2022), selected after September validation and before test scores.
Keep ambiguous-account exclusion, sparse <=3, train-only preprocessing/FX,
RF 300 trees / leaf 5 / sqrt, SMOTE 2,250 and seeds 42/43/44. Original September
reference and the user's existing notebook edits must remain intact.

Separate module `src.models.hi_large_september` supplies prepare/audit/validation/
test-features/test/report stages. Full-source preparation uses installed PyArrow;
verified partitions live under `data/interim/hi_large_september/arrow_prepare/`.
Incomplete original/64MB preparation files are retained separately and not reused.
All six reconstructed validation score vectors have matched the saved reference
within 1e-12. Audit must check September train/validation/test separately;
any excluded eligible proxy positive blocks automatic test scoring pending review.
This conservative gate is an execution default, not a universal materiality rule.
Test is protected by an exclusive marker; never remove it to rerun or retune.
Report/bootstrap can be regenerated from completed frozen scores. C remains
unexecuted and the November test reserved. Do not claim B complete until its
report/score artifacts confirm completion; do not commit/push automatically.

### B completion (2026-10-27)

B is now complete. Report: `reports/hi_large_september_completion.md`; pre-test
review: `reports/hi_large_september_pretest.md`. September exclusion audit:
train/validation/test drop 849/395/424 eligible negative/unknown rows, zero
eligible positives in every split, with high-flow flags 5/2/3. All six model/seed
validation vectors reproduced within 1e-12; original reference hashes retained.
Test: 296,450 accounts, 189 positives, 10 sparse positives. RF+SMOTE seed mean
AP 0.11382573 / 20 hits@100; RF baseline 0.12683272 / 28; Rule B 0.00235541 / 0.
SMOTE minus Rule B AP +0.11147032 [0.07091877, 0.16185337], meeting the frozen
criterion. SMOTE minus RF -0.01300698 [-0.03537000, 0.00463456]; no gain over RF
established. Both learned arms retrieve zero sparse test positives.
Scores are sealed in `data/processed/hi_large_september/test_scores.npz` and
`test_scored.json`; `test_started.txt` exists. Do not score or tune this test again.
Use only `--stage report` for saved-score diagnostics. C was not run. Small and
original Large artifacts, and the user's notebook edits, were retained. Targeted
checks: 21 passed (3 existing SHAP deprecation warnings). No commit or push.
The audit stage's historical failure was Markdown formatting only; saved data
checks/gate had passed and `review` recovered the report without refit/rescoring.

## Plan C validation completed (2026-10-28)

Poom explicitly asked to proceed with C after committing B (4fca440). Keep the
October 20 config/protocol: one vs four train snapshots, common Oct 10 validation,
seeds 42/43/44, SMOTE 2,250, sparse <=4, 500 paired draws and all-seed improvement
criterion, five train-label shuffles 1001-1005 with RF seed 42. Reserved Nov 4
test must have no feature table, label-count inspection, or scores in this run.

Data CLI: `python -m src.models.hi_large_calendar_data --stage prepare|features`
(stages separately); model CLI: `python -m src.models.hi_large_calendar --stage
evaluate|diagnostics|report` or `--stage all`. New runbook:
`docs/hi_large_calendar_runbook.md`. Data/cache: `data/interim/hi_large_calendar/`;
outputs: `data/processed/hi_large_calendar/`. Preparation completed: 39,734,654
observation rows, first-train-only FX, no reserved-test extraction. A measured
feature profile peaked at 0.647 GB; all 64 feature partitions completed using four
workers. Five final tables and hashes are saved in features_complete.json. Do not
launch competing data/fit processes. It uses the verified native exact-date extractor from B with
separate C paths and only C train/validation snapshots.

Model stage `--stage all` completed successfully: all six real fits, bootstrap
and all five train-label shuffles finished. No model process remains active.
Single seed APs:
0.10487253 / 0.10534466 / 0.10160602; four: 0.14575550 / 0.14150631 / 0.14274652.
Seed-mean AP single 0.106495, four 0.147170; AP delta +0.04067438 with conditional
95% CI [0.01928401, 0.06397361], all seeds improve, frozen primary criterion met.
Hits@100 27 -> 34, delta CI [1,14]. Sparse TP@100 2/13 -> 4/13, sparse FP 32 -> 12.
Train single:
501,690 rows / 214 positives. Four: 1,645,982 rows / 829 positive rows / 759 unique
positive accounts / 623,916 unique accounts / 1,022,066 repeated account-time rows.
Validation: 372,099 accounts / 232 positives / 13 sparse positives. Exclusion loses
zero eligible positives in every snapshot. Data prep ~2513s; feature profile ~227s;
feature pool/aggregation ~1422s. Shuffle AP range 0.00110163-0.00133487;
actual four seed-42 AP exceeds all five controls. This is a diagnostic, not a
formal significance test or proof of no leakage.

After fitting completed, `--stage report` regenerated the narrow report and
reports/hi_large_calendar_evidence/ (small CSV/JSON only; no NPZ/models/raw).
Saved-score readback verified all 11 fit checkpoints, IDs/labels, AP/hits,
original/resampled populations, all five feature hashes and protected references.
Earlier readback verified nine real score vectors, exact seed means and all
1,500 bootstrap rows/paired intervals. Verification is exported in
verification_real_scores.json. Integration test covers 11 fit checkpoints,
500x3 bootstrap rows, evidence export and resume without refitting. Calendar
dashboard smoke check passed (5 tabs, no exceptions); audit tab now supports the
signed checklist even when original diagrams have not been unpacked.

`calendar_training.py` uses disk-backed float64 median/scaling and exact SMOTE
synthetics followed by every original row; no negative subsampling. Tests compare
preprocessing to sklearn and bit-for-bit SMOTE output for all three seeds. A full
synthetic lifecycle test covers evaluate/bootstrap/five shuffles/checkpoint reuse
without refitting. RF uses at most eight jobs, four if available RAM is <2 GB or
resource telemetry is absent. Feature workers default to two. Never change frozen
dates/hyperparameters based on emerging counts/scores. If frozen SMOTE is invalid
or resources fail, retain checkpoints and report the actual issue.

`protected_reference_hashes.json` records unchanged C config, B scores/metadata,
Small feature files, September manifest and signed human audit; all reverified.
November reserved test has no feature artifact, label-count inspection or scores.
README and final_report Section 13 now summarize C. Latest C-specific tests:
9 passed, 1 skipped (optional unpacked August dashboard artifacts absent), three
existing SHAP warnings. The broader targeted suite previously passed 16 with one
skip. Next work is a separately frozen November evaluation plan and remaining
Dataset Gate checks; do not automatically score November or tune on B test.
Human-audit status text updated to acknowledge the signed 40/40 review without
altering the numerical protocol. Notebook 03 kernel-crash output, .vscode and
output/ remain the user's pre-existing changes. No automatic commit/push.

## Local dashboard usability and Large code tests (2026-10-29)

> **Superseded 2026-11-01:** the Streamlit usability work below is no longer used (see "Dashboard decision"). The Large code-test results stay valid.

The user requested two tasks: improve the localhost dashboard's usability and
run Large tests. They explicitly clarified that "test" means the code test suite,
not a new held-out model evaluation.

### Dashboard usability

- `app/streamlit_app.py`: Thai sidebar navigation across six investigation pages,
  summary cards, Thai queue column labels, queue CSV download, and partial/exact
  account-ID search. The account selector shows the first 100 matches in risk
  order rather than sending all 82,412 IDs to the browser. Only the selected
  investigation page executes its rendering path.
- `app/ui.py` and `.streamlit/config.toml`: shared light theme, readable cards,
  spacing, and an expandable explanation retaining the original disclaimer.
- `app/large_dashboard.py`: Thai navigation/cards and an overview comparison of
  seed-mean models. Calendar is the default experiment. If local Calendar
  metadata is absent, read the tracked `reports/hi_large_calendar_evidence/`
  summary artifacts. Missing outputs are no longer described as a running job;
  missing per-account score NPZ is explicitly reported instead of showing a
  blank queue. Summary availability does not establish local score availability.
- Local servers were launched and both pages visually checked in Chrome:
  investigation at `http://127.0.0.1:8501`, Large at `http://127.0.0.1:8502`.
  These are process-dependent local URLs, not persistent deployments. README
  records launch commands; run each server in a separate terminal.
- Streamlit AppTest checked all six investigation pages, exact account search,
  empty search results and account details. SHAP fitting, network rendering and
  transaction-load buttons were not triggered in this UI verification.

### Fresh Large code-test execution

Ran the following on this machine on 2026-10-29:

```bash
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m pytest -q tests/test_hi_large_experiment.py tests/test_hi_large_calendar.py tests/test_hi_large_calendar_data.py tests/test_hi_large_calendar_execution.py tests/test_hi_large_september.py tests/test_hi_large_notebook.py tests/test_calendar_training.py
```

Result: **24 passed in 23.55 seconds**, four existing warnings (three SHAP
deprecations and one joblib CPU-core detection fallback). This covers code paths
including the fixture-scale calendar lifecycle, diagnostics, checkpoint resume,
preprocessing and SMOTE equivalence; it is not a fresh full-data Large run.
Additional regression `tests/test_dashboard_ui.py`: **1 passed in 0.92 seconds**,
covering Calendar summary availability without local per-account scores.
Evidence and limitations: `reports/large_code_tests_2026-10-29.md`.

No new research model fit or held-out test scoring was requested or performed;
test fixtures may fit small models as part of code verification. September test
remains sealed and November test remains reserved. No commit or push performed.

## Typed KG explorer for advisor review (2026-10-30)

> **Superseded 2026-11-01:** this Streamlit KG explorer is replaced by the React workspace (Neo4j graph, 3D bank-centred node view). Kept as history.

The user requested a clearly visible KG in the localhost UI. Replaced the
Account-only static network image in `app/streamlit_app.py`'s เครือข่ายบัญชี
page with an offline interactive SVG/HTML explorer, implemented in
`src/visualization/knowledge_graph.py`. Uses installed NetworkX and Streamlit;
no new dependency or external JavaScript/CDN. Current scope is **HI-Small
validation**, not Large. The Large dashboard still displays experiment results.

- Typed `Entity-OWNS->Account`, `Account-HELD_AT->Bank` and
  `Account-TRANSFERRED_TO->Account` relations, distinct node colors/shapes,
  full IDs, directional edges, transfer counts and sender-paid USD. Dark outline
  identifies the selected account, not risk. Entity and Bank names appear on
  node selection; keyboard Enter/Space also selects a node.
- Uses the existing observation-window graph and train-frozen FX. Ownership is
  static synthetic source context, included only for observed displayed
  accounts. No Patterns, labels, inferred victims, devices or branches enter
  this graph. Account identity retains bank plus account number; bank IDs are
  normalized consistently with the existing KG feature loader.
- One-hop induced graph, default at most 8 accounts including focal, adjustable
  3–30. Rank direct neighbors by total bidirectional observed USD flow; report
  displayed/available/omitted counts. This display selection is not risk ranking
  and is not a complete graph of the entity's accounts. Shared owners/banks are
  deduplicated. Self-transfers remain excluded by the existing graph builder.
- Zoom in/out/reset, scroll, node details, relation CSV and standalone HTML
  downloads. Summary cards are hidden on the KG page to leave more graph space.
  Uses `st.iframe` rather than deprecated `components.v1.html`.
- Verified real accounts `805D13150` and `812A09D40` through AppTest. Chrome
  verified the first account's graph, Entity and Bank detail clicks, zoom to
  125% and back to 100%. First account has 3 observed accounts, 9 typed nodes
  and 8 relations. Standalone example:
  `output/ui-review/knowledge_graph_805D13150.html` (local output, not source).
- Targeted tests: **6 passed in 1.36s** across `test_knowledge_graph.py`,
  `test_network_view.py`, `test_kg_features.py`, `test_dashboard_ui.py`. New tests
  cover typed edges, bank-aware repeated account IDs, display filtering, missing
  owners, source immutability and HTML/script escaping. This does not constitute
  a full-model or full-Large-data evaluation. No commit/push performed.

## React + Cytoscape workspace prototype (2026-10-30)

User explicitly requested trying React + Cytoscape as an alternative to Streamlit; since 2026-11-01 it is the only dashboard in use.
New frontend: `app/web/` (React, Cytoscape.js, Lucide icons, Vite; npm lockfile).
New read-only API/static server: `src/visualization/investigation_server.py`,
Python standard-library HTTP server bound to 127.0.0.1:8765. Run from repo root:
`.venv/bin/python -m src.visualization.investigation_server`. Build frontend with
`npm ci` and `npm run build` inside `app/web`. Vite development proxy is configured
for `/api`; production build is served by Python at the same localhost origin.
node_modules and frontend dist are ignored; no extra Python dependency.

Features: left searchable queue (60 matches, total counts), central draggable KG,
right node/edge inspector, zoom/fit/reset highlighting, typed/organic/circle/tree
layouts, Entity/Bank visibility controls, focal-account refocusing, observed
transaction activity table and JSON export. Typed KG is the default for clarity.
Sidebar node selector provides an alternative to clicking the graph canvas.
About dialog preserves the full original disclaimer, source/cutoff constraints
and known local Small artifact mismatch. Colors encode node types, not guilt.
Scores remain ranking scores, never calibrated probabilities. Graph API does
not expose proxy labels as node roles or features.

Scope: local **HI-Small validation only**; existing raw ledger, accounts and saved
scores/features. Uses the existing cutoff-safe helpers and typed KG builder;
does not fit models, load Large or score/reopen any test. Graph limited to 3–30
direct accounts; available/omitted counts disclosed. Explore-neighbor action
refocuses a one-hop graph; it does not merge a multi-hop graph. Activity shows
latest 100 transactions plus total count, in sender payment currency; graph
flow labels use train-frozen USD. Ledger is loaded lazily and cached; graph
payload LRU bounded to 24. Requests validate IDs, limits and search length.
Static paths are confined to the built dist folder. Cold first load takes
longer; frontend displays loading, empty-search and API error states. Fetches
abort on changed account/search to avoid stale responses replacing new ones.

Verified: production `npm run build` passes (app ~250 KB, graph ~443 KB minified;
chunks split without size warnings). Full pytest: **96 passed, 1 skipped,
5 existing dependency/font/platform warnings in 36.26s**. New API tests cover
invalid requests before data loading, typed serialization and cutoff exclusion.
Chrome checked real default account 812A09D40 (8 nodes, 3 transfer links,
22 activity rows), clicking and dragging an Entity with source-name details,
layout changes, empty search and exact-ID queue search. No automatic commit/push.

### Banking-tool visual direction (2026-10-30)

User chose a plain, serious banking-tool interface. React workspace now uses
white/gray/navy, system sans-serif fonts, compact headers, small corner radii,
flat panels and clearer table text. Removed Trace branding, editorial taglines,
cream/green styling, serif fonts, gradients, dotted canvas and decorative avatar.
Product title is now `AML | ตรวจสอบบัญชี`; main controls use Thai labels.
Transfer edges and their legend are blue; node types still have distinct colors.
Reduced header heights to provide more graph space. No new data/model behavior.

`npm --prefix app/web run build` passed in 1.21s; `git diff --check` passed.
HTTP readback confirmed localhost serves the new title and current JS/CSS assets.
Browser automation host was unavailable and native refresh verification was
interrupted/timed out, so the latest visual render was not verified this round.
Do not reuse the earlier screenshot as evidence for this new theme. No new
full pytest run for this presentation-only change; prior 96-pass run predates it.
No commit/push performed.

## Complete source-node system overview and multi-dataset explorer (2026-10-30)

User requested all datasets and a home page covering every node, rather than
only the scored Small account queue. Latest scope supersedes the earlier
HI-Small-only React notes above.

- Home: `app/web/src/SystemOverview.jsx`. Exact inventory totals, availability
  cards for all six IBM variants, a grouped system graph (dataset -> node-type
  groups), expandable dataset/bank overview, and a searchable registry of every
  Account/Entity/Bank with pagination, bank and entity filters. Groups represent
  all nodes; the browser does not render millions of individual nodes at once.
  Dataset bank graphs display the largest 60 banks and disclose the total;
  every remaining bank is searchable/browsable in the registry.
- Source index: `src/visualization/system_catalog.py`; gitignored SQLite at
  `data/processed/investigation_catalog/catalog.sqlite`. Entire ownership CSVs
  are indexed, including unobserved and unscored accounts. Identity is
  (dataset, bank, account); Entity/Bank IDs are also dataset-scoped. Ownership
  inventory is static/full-file context, not a cutoff-safe model feature set.
- Available exact counts (Account / Entity / Bank): HI-Small
  518,581 / 166,207 / 30,470; LI-Small 712,688 / 224,931 / 41,815;
  HI-Large 2,126,855 / 670,231 / 122,333. **4,614,111 total typed nodes**.
  All account counts were independently checked against source CSV row counts.
  HI/LI-Medium and LI-Large have no local source files and are explicitly
  unavailable. Do not invent their node data or reuse scores across datasets.
- Indexed observation transfers: Small and LI-Small Sep 3-6, 2022:
  1,379,551 and 1,880,369 rows. Large Aug 3-6: 7,705,416 rows, independently
  matched to the original saved daily-activity counts. Large reuses the frozen
  August prepared partitions; each transaction is taken only from its sender
  hash bucket to avoid duplication across sender/receiver partitions, while
  preserving distinct transactions with identical contents. Small raw slash
  timestamps are explicitly normalized before time filtering.
- Saved scores: Small 82,412 accounts; Large **August** 404,185 accounts, from
  existing seed-mean vectors. LI-Small and other unscored accounts display no
  score. Large September and Calendar results are not substituted. No new
  training, test-label inspection/counting or held-out scoring. Original source
  data, model artifacts and protected test references are unchanged.
- APIs `/api/catalog`, `/api/nodes`, `/api/network`; dataset-aware `/api/queue`.
  Explorer refocuses by both bank and account, retains one-hop display cap,
  and supports ownership-only views when no observation transfers exist.
  Main React route now opens the system overview by default, with a home action
  from the explorer. Explanations distinguish grouping links from real transfers.
  Existing read-only server remains localhost:8765. README has build/run steps.
- Important SQLite lessons: score updates explicitly use `account_lookup`.
  Bank account/entity totals use a single `GROUP BY dataset,bank` primary scan;
  correlated per-bank DISTINCT subqueries chose a dataset-only entity index and
  were extremely slow. Regression checks cover both query-plan boundaries.
  Two initial generated partial indexes were archived after stopping builds;
  these `.interrupted-*` files are not usable catalogs. The final data/index
  build's slow counting statement was stopped, `PRAGMA quick_check` returned
  `ok`, bank totals were recomputed and reconciled to the account total, and
  only then was the finished database atomically published. Do not expose
  `.building` or interrupted files as finished data. They remain gitignored.
- Verification: full pytest **102 passed, 1 skipped, 5 existing warnings in
  38.91s**; Vite production build passed in 1.34s. Real direct readback covered
  account graphs in all three datasets. HTTP catalog, Large account KG and
  LI-Small second-page registry checks passed; LI rows have null scores.
  Browser automation host is still unavailable; native Chrome showed user
  activity, so no new UI interaction/visual verification was completed.
  Build/API checks are not a claim of rendered screenshot verification.
- No auth/deployment, model retraining, test re-evaluation, commit or push.

### Homepage correction: every individual node (2026-10-30)

- User explicitly wants every node on the FIRST page. The primary canvas now
  draws all 4,614,111 indexed Account/Entity/Bank nodes from HI-Small, LI-Small
  and HI-Large using native WebGL 2, one source ordinal per vertex, no sampling
  or aggregate replacement. Group navigation remains supplementary below it.
- `AllNodesCanvas.jsx` and `allNodeLayout.js` use stable dataset/kind/source
  ordinals. GPU picking calls `/api/node-at` to read the exact primary-key row,
  retaining dataset and bank namespace. Details load on selection.
- Coordinates distribute the inventory; they are NOT graph communities or
  risk geometry. Global edges are not rendered; real relationships remain in
  the selected-account explorer. Zoomed-out points overlap; WebGL 2 required.
  Picking currently supports at most 16,777,214 nodes; larger inventories need
  a wider picking ID before use. Missing source datasets remain unavailable.
- Verification: 103 pytest passed, 1 skipped, 4 warnings (35.79s); two Node
  ordinal mapping tests passed; production build passed. HTTP last Large Bank
  ordinal returned 200. Native Chrome visibly rendered the complete canvas;
  clicking a point resolved HI-Large Account 81D950120 / Bank 72269 and filtered
  its registry to the exact row. Zoom button changed 100% to 180%. Other GPU
  devices and context-loss recovery were not tested. No held-out evaluation.

### Dedicated KG tooling: Neo4j (2026-10-30)

- User authorized implementation without further discretionary confirmation.
  Neo4j Community 5.26.32 runs in Docker container `money-mule-kg`; image digest
  pinned in `scripts/start_kg.py`. Browser at localhost:7474/browser; Bolt7687;
  both ports bound 127.0.0.1. This is Neo4j Browser, NOT Bloom Enterprise.
- `neo4j_catalog.py` streams SQLite inventory into native import CSVs. Native
  strict import completed in 1m37.827s: **4,614,111 nodes, 17,681,584 edges**,
  **85,221,654 properties**; no bad-entry skipping. Nodes: Account3,358,124,
  Entity1,061,369, Bank194,618. Edges: OWNS3,358,124, HELD_AT3,358,124,
  TRANSFERRED_TO10,965,336. All counts reconciled via live Neo4j queries.
- Source identity includes dataset and bank for accounts; typed ID spaces avoid
  entity/bank collisions. Individual duplicate source transfers remain distinct.
  Ownership is complete; transfer windows remain Small Sep3-6 / Large Aug3-6.
  No held-out test access, scoring or retraining.
- `neo4j_service.py` provides fixed parameterized read queries via
  `/api/kg-preview`. `KnowledgeGraphPanel.jsx` displays actual Neo4j topology
  on the homepage using existing Cytoscape, and links to the official Browser
  with a prepared exploration query. Preview caps adjacent accounts at20;
  complete WebGL source-node canvas remains on the same page below it.
- Live previews passed for HI-Small (17nodes/18edges), LI-Small(40/43),
  HI-Large(21/21). Live cross-dataset transfer check returned0. HTTP preview
  and Neo4j Browser HTML returned200. Full tests105 passed/1 skipped/4 existing
  warnings in64.27s; Node tests2 passed; frontend build passed1.72s.
- Latest GUI verification blocked: native Chrome actions timed out twice and
  browser access host is unavailable. Do not claim latest panel screenshot or
  Browser login verified. Prior all-node canvas visual verification still stands.
- Bootstrap credentials are random, mode0600, gitignored in
  data/processed/neo4j/connection.env; never output their contents. Browser is
  an admin console with write capability; dashboard uses fixed read queries.
  Native import success marker is required before reuse; directory existence
  alone is NOT evidence of a completed import. One initial empty store/container
  is retained stopped as `money-mule-kg-empty`; active store is `store-full`.
  Startup never overwrites an existing/incomplete store. See docs/local_knowledge_graph.md.

### Neo4j offline recovery (2026-10-30)

- User saw generic500 on KG panel. Docker daemon socket was absent and
  Docker Desktop was stopped. Opened Docker Desktop; existing Neo4j restarted
  via its unless-stopped policy, preserving the imported graph. Restarted the
  Python server. HI-Small preview returned HTTP200 with35 graph elements.
- Neo4j transport failures now raise an actionable ConnectionError and the
  API returns503 instead of the generic data500. Message names Docker Desktop
  and the startup command; no credentials included. Tests cover offline
  transport and HTTP503 mapping. Docker Desktop must remain running for KG.

### Coolify deployment preparation (2026-10-30; remote still blocked)

- User asked to deploy this project to homelab through Coolify. No Coolify
  connector is available. Existing SSH alias targets100.112.153.4; two bounded
  SSH attempts timed out, as did Tailscale ping. Tailscale reported ReceiveIPv4
  stopped/relay unavailable; a socket rebind did not restore SSH. Asked for a
  reachable LAN IP or Coolify URL asynchronously. No remote resource created.
- Dockerfile, minimal runtime dependencies and Coolify Compose stack prepared.
  Image `money-mule-web:20261030` builds successfully as nonroot uid10001.
  HOST/PORT and Neo4j URL/auth/browser-link are configurable; no hardcoded
  browser localhost link when deployed. Database ports remain internal; web
  bind defaults127.0.0.1 and can explicitly use the server's Tailscale IP.
- Portable allowlisted bundle1.19GB at
  data/processed/homelab-deploy/money-mule-coolify-20261030.tar.gz; SHA256
  b2afa825bfc80125a5b8cffcce7be221c8cb66fe91125caf2c2406b89a8b7a4c.
  Includes full SQLite inventory and native Neo4j CSVs; excludes raw data,
  held-out test artifacts, credentials and live store files. Native architecture
  image build and fresh-store import happen on target via prepare-server.sh.
- Local image passed complete4,614,111-node inventory, real Neo4j preview and
  selected Large account network readback. Targeted13 tests and frontend build
  passed; Compose config and shell syntax validated. See deploy/README.md for
  pending actual Coolify creation, initialization, remote checks and rollback.
- This is prepared, NOT a completed homelab deployment; do not claim a live URL.

### Team handoff / push preparation (2026-10-30)

- User explicitly requested committing/pushing all ready work and a team update.
  Team-facing summary: reports/team_update_2026-10-30.md, linked from README.
- Latest full pytest108 passed,1 skipped,4 existing warnings in36.17s; Node2
  tests passed; frontend production build passed1.32s. Chrome now visibly
  renders the Neo4j panel without the offline error. This supersedes earlier
  local panel GUI-unverified notes; Browser admin login remains unverified.
- Remote main gained capacity-curve assets/script and chapter draft ignore
  commits. Preserve them while integrating this change. Data, credentials,
  generated database stores, dependencies and deployment bundle remain ignored.
  Homelab deployment is still blocked; no new held-out evaluation performed.

### Small sparse diagnosis continuation (2026-10-30)

- User asked for analysis through possible remedies, not dashboard label filtering.
  New report: reports/small_sparse_review_2026-10-30.md with7-case features,
  ensemble SHAP, seed scores, population/metrics and provenance in sibling folder.
  Repro CLI: python -m src.evaluation.small_sparse_review --output-dir <newdir>.
- Read/refit only train and validation. Current local CSVs have the known Mac
  MD5s fbb3b496... / facc5a1d..., NOT team reference1c3277f2.../93c3222a...;
  train-fitted preprocessing reproduces local frozen NPZ within1.4e-14. Refit
  seeds42/43/44 ensemble reproduces the actual dashboard scores within1.67e-16.
- Current local baseline AP.097295/hits10012/FP88/sparseFP56/sparseTP3. Do NOT
  mix this with the older controlled-experiment baseline AP.096537/sparseFP57.
  Both can be internally consistent; source fingerprint differences alone do
  not establish the entire cause of score differences.
- Sparse positives in local validation:801DAF060(rank36),8027EC510(rank6),
  811BD8570(rank18). They and the three reviewed FP all have ACH1,new-rate1,
  pass-through0,holding-time missing and out-before-in in the observation window.
  So excluding sparse / requiring observed in-before-out harms known positives.
- Sum of three gap-feature ensemble SHAP contributions: FP1/2/3 +.0527/.1503/
  .0955; sparse TP801DAF060/8027EC510/811BD8570 -.0060/+.0296/+.0227.
  Hypothesis: test gap-only reliability representation before repeating an
  eleven-feature mask. Alternative: new cutoff-safe neighbor/2-hop evidence.
  SHAP describes the model, not causal proof; no remedy candidate was fitted.
- Train-2 labelSep7 is after validation cutoffSep6. Do not recommend it as a
  causal forecast fix at the same cutoff; new time design/history is needed.
- At fixed K100, reducing totalFP requires hits>12. Reducing sparseFP alone
  with12hits is a composition change. Preserve/report sparseTP3/3; sample3 is
  too small to claim reliable subgroup generalization. Old Test remains used
  and was not accessed or scored again. New temporal-evidence tests3 passed.
- Main artifacts/config/scores unchanged; this continuation has not been pushed.

## CLOSED HANDOFF — sparse false positives (closed 2026-10-30 at the user's request)

**Status: CLOSED, documented as a limitation. Do not start new sparse-FP experiments unless the user reopens it.**
Closure follows the teammate's original work: `reports/rf_sparse_balance.md` (class weight 5 lowers sparse FP
57 -> 50, AP unchanged, full success rule not met) and `reports/rf_sparse_features.md` (masking rejected).
**Reference baseline = the teammate's controlled runs: AP 0.0965, hits@100 12, sparse FP 57.** The local
re-runs on this Mac (AP 0.0973, sparse FP 56, from Oct 12 feature files whose MD5 differ from the reference)
and the 7 extra experiments on branch `exp/neighbor-features` are supplementary, comparable only to each other,
and must not be mixed with the controlled-run numbers. Summary: `reports/sparse_fp_limitation.md`.
The original handoff below is kept for history.

## (History) ACTIVE HANDOFF — unresolved sparse false positives (2026-10-30)

ผู้ใช้ขอให้บันทึกปัญหาไว้ให้อีก agent ทำต่อ เป้าหมายคือแก้คุณภาพการจัดอันดับ
ของโมเดลจริง ไม่ใช่ซ่อน label0 บน dashboard หรือเพิ่มเพียงคำเตือนข้อมูลน้อย
**ยังไม่มีวิธีแก้ที่ผ่านการยืนยัน และห้ามรับประกันว่าแก้ได้เด็ดขาด**

### ปัญหาและ baseline ที่ต้องใช้ให้ถูกชุด

- HI-Small: บัญชี805D13150 /809EC36F0 /80FDBF100 เป็น proxy label0
  แต่ได้อันดับ1/2/3 มีเพียง3/2/2 external transactions ใน observation window
- Local validationปัจจุบันมี82,412บัญชี/52positives; Top100ได้12positives
  และ88false positives โดย56เป็น sparseFP; sparseTPทั้ง3อยู่ในTop100
  (sparse<=3 external incoming+outgoing transactions)
- รายงาน controlled experiments เดิมใช้ sparseFP57/AP0.096537 แต่ local
  dashboardใช้56/AP0.097295 ต้อง freeze hashes/reference ก่อนเทียบ candidate
  ดู reports/small_md5_check.md และ metadataของ diagnosis ห้ามปนผลสองชุด
- 3 sparseTP:8027EC510(rank6),811BD8570(rank18),801DAF060(rank36)
  ลักษณะร่วมกับ3FPคือ ACH100%,new-counterparty100%,pass-through0,
  holding time missing และเงินออกก่อนเงินเข้าใน window จึงห้ามตัดกลุ่มนี้ทิ้ง

### หลักฐานที่ทำแล้ว / สิ่งที่ยังเป็น hypothesis

- Refitted frozen RF+SMOTE2250 seeds42/43/44 เพื่ออธิบายเท่านั้น คะแนน
  ensembleตรงกับหน้าเว็บทั้ง82,412บัญชีภายใน1.67e-16; ตรวจ preprocessing
  parity,ledger counts และSHAP additivityแล้ว
- Gap(mean/median/min inter-arrival) มีผลรวมSHAPของ3FP +.0527/+.1503/+.0955
  แต่3 sparseTPอยู่ระหว่าง-.0060ถึง+.0296 เป็นเหตุให้ควรแยกทดลอง reliability
  ของgap ไม่ใช่หลักฐานเชิงสาเหตุว่าลบgapแล้วจะดีขึ้น
- ข้อมูลต่อบัญชีน้อยและ trainมีเพียง45positives(7 sparse) เป็นข้อจำกัด
  แต่ยังไม่ได้แยกพิสูจน์ causal contribution ของแต่ละปัจจัยหรือSMOTE
- โมเดลทำนาย labelของวันที่8ก.ย.จาก observation3–6ก.ย.; พฤติกรรมส่งต่อ
  หลังcutoffจึงยังไม่ปรากฏในfeaturesโดยตั้งใจ ไม่ใช่เหตุให้ใส่อนาคตเข้าโมเดล

### วิธีที่ลองแล้ว อย่าทำซ้ำแล้วอ้างว่าเป็นวิธีใหม่

- Same-RF class weight5: sparseFP57→50 แต่hits12/totalFP88เท่าเดิม
  APไม่ได้ดีขึ้นอย่างมีหลักฐาน เป็นผลบางส่วน ไม่ใช่แก้false alarmsทั้งหมด
- Mask11features: sparseFP79,hits11,sparseTP2/3; mask+indicator:
  sparseFP81,hits10,sparseTP2/3 ปฏิเสธทั้งคู่
- รายงาน: reports/rf_sparse_balance.md, reports/rf_sparse_features.md
- Entity/Bank KG features เคยมีablationแล้ว incremental gainยังไม่ชัด
  การเพิ่มNeo4jหรือเปลี่ยนเป็นGNNอย่างเดียวไม่ได้รับประกันว่าคะแนนดีขึ้น

### แนวทางทำต่อที่เสนอ ยังไม่ได้รัน candidate

1. ตรวจ/freeze input family และทำ baseline reproduction ก่อน เลือกว่าจะใช้
   referenceของทีม หรือlocal supplementary run แยกกันอย่างชัดเจน
2. เริ่มการทดลองแคบ: reliabilityของgapสามคอลัมน์เท่านั้น เช่น shrinkใน
   log-spaceเข้าหา train-derived prior ตามจำนวนgap โดยคง ACH/recency/
   new-counterpartyและบัญชีทุกตัวไว้ กำหนดสูตร/strengthก่อนดูผล ไม่ไล่จูน
   validationเดิมจนผ่าน นี่เป็นการเปลี่ยนrepresentation ไม่ใช่ข้อมูลใหม่
3. ทางเพิ่มข้อมูลใหม่: cutoff-safe neighbor activity และtime-respecting
   2-hop context ที่ยังไม่มีใน6Account graph features ห้ามใช้labelsของคู่ค้า
   Patterns,typology,Is Launderingหรือธุรกรรมหลังcutoff; ทำE5 ablation
   สำหรับfeatureที่ใกล้กฎlabelด้วย
4. เพิ่มpositiveจริงจากอดีตหลายsnapshot/เพิ่มประวัติรายบัญชีได้ แต่ต้อง
   training label end<=validation scoring cutoff; นับunique accountsด้วย
   **Train-2เดิม label7ก.ย.อยู่หลังcutoff6ก.ย. จึงมีlook-ahead**
   ถ้าจะใช้ต้องจัดtime designใหม่ ไม่ใช่พิสูจน์ผลที่cutoffเดิม

### เกณฑ์วัดและขอบเขตงาน

- เป้าหมายลดtotalFPที่งบ100ต้องhits>12; sparseFPลดแต่hits12เท่าเดิม
  คือสลับองค์ประกอบFP ต้องรายงานแยก ไม่เรียกว่าแก้ปัญหาสำเร็จ
- รักษา/รายงาน sparseTP3/3 ควบคู่กับ AP,hits@25/50/100,totalFP,sparseFP
  ทุกseedและensemble; sample3ไม่พอรับรองsubgroup recallในข้อมูลใหม่
- ใช้ paired bootstrap/per-seed evidence ตามกติกาเดิม และระบุข้อจำกัด
  training/selection/network/time dependence ของ conditional bootstrap
- Validationเดิมถูกใช้หลายรอบแล้ว ต้องแยก exploratory gain จากการยืนยัน
  ด้วยช่วงเวลาใหม่ ห้ามนำSmallTestที่เคยใช้แล้วกลับมาจูนหรือscoreซ้ำ
- ห้ามเรียงคิวด้วยproxy_label,กรองlabel0ทิ้ง,ตัด sparseทั้งหมด หรือใช้
  threshold/calibrationอย่างเดียวแล้วอ้างว่าเรียนรู้การจัดอันดับดีขึ้น
- รอบนี้ไม่มีcandidateแก้ปัญหาใหม่ ไม่มีการเปลี่ยนโมเดลหลัก/config/คะแนน
  ไม่ได้เปิดหรือscoreTest และยังไม่ได้pushงานdiagnosisต่อเนื่องนี้

### ไฟล์รับงานต่อ

- อ่านก่อน: reports/small_sparse_review_2026-10-30.md
- หลักฐาน7cases/469SHAP rows/seed scores/metrics/hashes:
  reports/small_sparse_review_2026-10-30/
- รูป: reports/figures/small_sparse_gap_shap_2026-10-30.png
- ทำซ้ำ diagnosis: src/evaluation/small_sparse_review.py
  `MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.small_sparse_review --output-dir data/processed/small_sparse_review_repeat`
  ต้องใช้output directoryใหม่; คำสั่งนี้refitโมเดลเดิม ไม่ได้ทดลองวิธีแก้
- Tests: tests/test_small_sparse_review.py —3passed; real-data reproduction
  และadditivityผ่านแล้ว ไฟล์diagnosis/report/testsยังอยู่local/uncommitted

## Sparse-FP experiments on branch `exp/neighbor-features` (2026-10-30)

Follow-up to the ACTIVE HANDOFF above. Work is isolated on the branch (`main` stays at
`00ef0c1`; nothing committed yet). Full tables and reasoning: `reports/sparse_fp_limitation.md`.
All runs: HI-Small validation only, Small test not loaded, designs and criteria fixed in
`docs/*_design.md` before results, outputs in separate `data/processed/rf_*` folders.
Baseline here is the local reproduction (AP 0.0973, hits@100 12, sparse FP 56, sparse TP 3);
do not mix it with the controlled-run baseline (0.0965 / 57).

| Experiment (module) | Result |
|---|---|
| Shrink 3 gap columns, k=5 (`rf_sparse_features --config configs/rf_sparse_gap.yml`) | AP 0.0654, sparse FP 73: worse |
| One-hop neighbor features, 5 and 4 columns (`rf_neighbor`) | AP 0.107/0.109, intervals cross 0, not every seed; sparse FP 62/54 |
| SMOTE target 900/450/135 (`rf_smote_level`) | AP up, intervals cross 0; sparse FP rose (64/63/66): multiplier is not the main cause |
| LightGBM binary / lambdarank (`rf_ranking`) | sparse FP 37/44 but hits 10/11 and AP lower: composition shift |
| Time-respecting 2-hop, `hop2` / `hop3` (`rf_two_hop`) | hop2 no gain; hop3 AP 0.1367 (+0.0394 [+0.0037, +0.0746], all seeds) but sparse FP 64 |

- **No arm met all pre-registered criteria.** Sparse positives (3) stay found; ranks 1-3
  false positives stay in the top 7 in every arm.
- **hop3 signal is narrow and label-adjacent:** `timed_reciprocal_partners` > 0 for 8/52
  positives (overlapping typologies/BIPARTITE) vs 0.8% of negatives, all already in the Top
  100 (same 12 hits; they moved up). The 40 missed positives (STACK 23, pure CYCLE 15) do
  not move. Report only with and without that column; do not claim a new capability.
- **Why Small cannot add real positives:** data starts Sep 1 and train label Sep 6 is the
  latest day not after validation's cutoff, so any extra snapshot has look-ahead. A longer
  window or Large reruns were judged infeasible on this machine (13 GiB disk, 16 GB RAM).
- **Large Calendar is supporting evidence only:** 4 train snapshots cut sparse FP@100 32 ->
  12 and raised hits 27 -> 34, but total FP fell only 73 -> 66 (composition shift) and
  training population, SMOTE multiplier (x10.5 vs x2.7) and calendar coverage changed
  together. Confirmation needs a new pre-registered period.
- **Decision (agreed with the user):** document as a limitation, not fixed. Untried: longer
  observation window, more history with a no-look-ahead time design.
- **Working-tree notes:** `src/models/rf_sparse_features.py` is the only existing file
  edited (added the `gap_shrunk` variant; undo with `git checkout main -- <file>`). The
  user commits themselves; no Co-Authored-By line (their rule), despite the harness hint.

## UI redesign on branch `ui/command-center` (2026-10-30, not committed)

Dark command-center theme for the whole React app (`app/web/src/style.css`, `theme.js`), glowing Cytoscape
graphs with animated transfer edges, hero home page. "โหนดทั้งหมดในระบบ" (`AllNodesCanvas.jsx`) is now a 3D
WebGL view you can rotate on X/Y/Z (drag = X/Y, Shift+drag = Z, Alt+drag = pan, sliders, presets).
- **Layout (option 1, bank-centred):** each bank is a clump; its accounts fill the clump (real membership),
  the bank node is the centre, an entity sits in a shell around its *primary* bank (the bank holding most of
  its accounts; 32-38% of entities hold accounts at several banks, so one placement per entity). Datasets are
  separate balls along X. Where a clump sits inside its ball is a stable pseudo-random position, NOT graph
  structure. Colour = node type only (blue Account, violet Entity, green Bank), never risk.
- **Feed:** `GET /api/layout?dataset=` (binary int32, `bank_layout_bytes` in `system_catalog.py`). Account
  ordinals are ordered by (bank, account), so accounts of bank k are one contiguous run; payload =
  accounts per bank + primary bank per entity (0.8 / 1.0 / 3.1 MB). Verified: 0 mismatches in 360 random
  accounts and 360 entities across HI-Small, LI-Small, HI-Large; counts reconcile to catalog totals.
- Tests: `tests/test_bank_layout.py`, `app/web/src/allNodeLayout.test.js` (7). Restart the server after pulling
  (`python -m src.visualization.investigation_server`) and `npm run build` in `app/web`; `dist` is gitignored.
- Not verified: mobile, Shift/Alt drag, auto-spin on weak GPUs (off by default).
