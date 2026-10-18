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

38. **E0/E1 baselines, RF/LightGBM, bootstrap and one-shot test evaluation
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

39. **E4a/E4b/E5 ablation and tree tuning completed on validation (2026-10-17).**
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

40. **E6, label-shuffle, error analysis, SHAP, dashboard and final report completed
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

## Current status (2026-10-17)

**Best test result (one shot, 41 positives): E3 RF + SMOTE 2,250, AP 0.052, 8 of 41
positives in Top 100 (19.5% recall); rule B 0.0013. Validation ablation: Account graph
adds AP, Entity/Bank KG adds nothing over it. The test set is now used: do not re-score
after changing config, features or training data. Low class weight is the default for
LR; SMOTE 2,250 is the comparison arm.**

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
`.venv/bin/python -m pytest -q`; latest completed result is 50 passed, 1 skipped.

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

- **E1 rule (decided 2026-10-17):** rule B, `unique_all_counterparties`, primary; rule A
  (`forwarded_within_24h`) reported as a flagged reference. Fixed before results.
- **Advisor confirmation:** the repository does not yet record an answer
  to the planned 2026-10-07 discussion. E is adopted, not blocked pending
  approval. Do not invent advisor sign-off or silently change the rule.
- **Second train snapshot:** adding Sep 2–5 observation → Sep 7 label remains
  undecided and was NOT added, because the test set has now been scored once
  (adding it would require rerunning and re-scoring test); proposed result is 85 positive rows / 82 accounts. No config
  change has been made. Current training still has 45 positives.
  Rechecked 2026-10-15: `configs/data.yml` has one train snapshot and train
  NPZ is 141,366 rows / 45 positives. SMOTE/class weight add no real data;
  this snapshot is the only way to add real positives within Sep 1–10.

  ```
  Sep          1   2   3   4   5   6   7   8   9   10
  Train        [obs x4     ]  emb lab
  Train 2          [obs x4     ]  emb lab
  Validation           [obs x4     ]  emb lab
  Test                         [obs x4     ]  emb lab
  ```

  | | Current train | With train 2 |
  |---|---:|---:|
  | Positive rows | 45 | 85 (82 accounts) |
  | Label 0 rows | 141,321 | ~254,023 |

  No leakage: train-2 label day (Sep 7) precedes validation's (Sep 8);
  validation/test rows are unchanged, so results stay comparable. Caveats:
  3 positive accounts appear in both train snapshots (correlated rows);
  preprocessing must be fit on both train snapshots combined; notebook 03
  (~20–30 min) and all model experiments must be rerun, so report numbers
  change. Files: `configs/data.yml` (add `train_2`), `tests/test_splits.py`,
  notebook 03 (build and concatenate train_2), then rerun balance comparison
  to test whether real extra positives help. Directly addresses the advisor's
  "~2,000 rows not enough" point with real rather than synthetic positives.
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

## Next session — start here

1. All planned core work is done (E0-E6, SHAP, dashboard, final report). Review
   `reports/final_report.md` and the two result reports for wording before submission.
2. Open decision for the team: add the second train snapshot (85 positives instead of 45)?
   It is the only way to add real positives, but needs rerunning everything and a fresh
   evaluation plan, since the current test result is used.
3. Optional: richer graph features for STACK/CYCLE, a label definition that differs more from
   Option B, human review of SHAP top cases, slide updates (check stale EDA figures).

No feature inputs may include Patterns, typology, attempt membership,
Is Laundering, proxy labels, raw identifiers or transactions after the
observation cutoff. IDs are join keys only. A still covers Feature Engineer B
(vacant); C owns modeling/evaluation, D explainability/product per PLAN §17.
