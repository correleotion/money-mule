# CLAUDE.md

Context for AI assistants (and human contributors) working in this repo.
Read this first, then `README.md` -> `PLAN.md` -> `CONCEPT.md` as needed.

## What this project is

Money Mule Intelligence: an account-level AML risk-ranking / investigation
prioritization system, not a money-mule identification system. See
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
- `app/streamlit_app.py` — dashboard stub, already carries the required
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

Currently downloaded into `data/raw/` (not committed): **HI-Small** and
**LI-Small** variants only. Medium/Large variants (31M-180M rows,
multi-GB each) are available on Kaggle but not yet pulled — only fetch
them if Small-scale results justify the compute/storage cost.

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
  networkx, shap, streamlit, pyyaml; dev: pytest).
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
    `src/visualization/dashboard_data.py`, a working `app/streamlit_app.py` (validation only;
    disclaimer kept verbatim), `reports/explain_and_robustness.md` and a filled
    `reports/final_report.md`. The test set was not touched again.

## Current status (2026-10-18)

**Best test result (one shot, 41 positives): E3 RF + SMOTE 2,250, AP 0.052, 8 of 41
positives in Top 100 (19.5% recall); rule B 0.0013. Validation ablation: Account graph
adds AP, Entity/Bank KG adds nothing over it. The test set is now used: do not re-score
after changing config, features or training data. Low class weight is the default for
LR; SMOTE 2,250 is the comparison arm. Teammate results merged: E0/E1 baselines (item 38)
match ours; learning curve (item 39) shows AP rising with real positives up to 45.**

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
streamlit run app/streamlit_app.py          # dashboard, validation snapshot only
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

No feature inputs may include Patterns, typology, attempt membership,
Is Laundering, proxy labels, raw identifiers or transactions after the
observation cutoff. IDs are join keys only. A still covers Feature Engineer B
(vacant); C owns modeling/evaluation, D explainability/product per PLAN §17.
