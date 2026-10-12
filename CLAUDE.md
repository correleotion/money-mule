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
- `tests/` — `tests/test_data_validation.py` is implemented (4 passing
  tests, auto-skip if `data/raw/` isn't populated). The other three
  (leakage/split/label) are still stubs, to be filled in alongside their
  corresponding `src/` modules.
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
this section as work progresses — most recent at the bottom).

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

## Current blockers (as of 2026-10-06; see items 28–32 for newer implementation status)

1. **E adopted, awaiting advisor confirmation (2026-10-07).**
   - E (ignore self-transfers) is now the default in
     `src/labels/snapshot.py` and is recorded in `docs/labeling_protocol.md`
     §3.1 (decision 3).
   - Labels: 45 / 52 / 41 positives. If the advisor disagrees, set
     `count_self_transfers=True` (original rule) or use
     `recent_activity_days=3` (D).
   - `tests/test_snapshot_labels.py` was deleted as agreed.
   - Still open:
     - full-period `build_proxy.py` and EDA fixes are complete (item 26);
     - whether to add a second train snapshot (E + C, 85 positive rows),
       which needs a config change.
2. **Few positives (limitation, not fixable by rule changes).** With 45 / 52
   / 41 positives, validation and test metrics will be noisy. Plan: report
   bootstrap confidence intervals, and use LI-Small or longer horizons as
   robustness checks.
3. **Confirm the teammate has the 2026-10-05 correction.** The in+out rule
   uses the observation window only, not "all data before cutoff". An
   earlier message pointed to `docs/proxy_label_plan.md` line 41; the
   correct reference is the window rule in `labeling_protocol.md` §3.1.

## Next session — start here (updated 2026-10-12)

Transaction, temporal/behavioral, initial Account graph features and model inputs
are complete (items 28–32). Preprocessing is fitted and saved on train only.
Next: compare transaction-only (33), E3 temporal/behavioral (67), and initial
E4a with six Account graph features (73), using the same temporal split.
Extend Entity/Bank relations for E4b afterward. Remaining planned centrality
and community features have not been implemented.
No graph may use
Patterns, typology, Is Laundering, or proxy labels as feature inputs.
The advisor answer and second train snapshot decision below remain open.
Steps 2–5 below are historical and now complete.

Labels are done (option E). The project is in Week 3 (features). Steps in
order:

1. **Record the advisor's answer (2026-10-07).**
   - If the advisor confirms E: mark "confirmed" in
     `docs/labeling_protocol.md` §3.1 decision 3 and in
     `reports/proxy_label_summary.md`.
   - If not: switch `count_self_transfers` in `src/labels/snapshot.py` and
     update the same docs.
   - If the advisor wants more train positives: add a second train
     snapshot to `configs/data.yml` (obs Sep 2–5 → label Sep 7; E gives 85
     positive rows) and update `tests/test_splits.py`.
2. **`notebooks/03_features.ipynb` step 3**: convert amounts to USD with
   `usd_rate`, then split each snapshot's window into inbound, outbound
   (other accounts only), and self-transfers.
3. **Step 4**: compute the 23 transaction features (32 columns) per
   snapshot as defined in `docs/feature_dictionary.md` §1. Check one
   account by hand (e.g. `8001419A0`: in 250.12 USD, out 43,621.27 USD in
   train).
4. **Step 5**: join features with `build_all_snapshot_labels()` to get one
   table per snapshot (rows = labeled accounts).
5. **Port to `src/features/transaction.py`** and implement
   `tests/test_feature_cutoffs.py`: no feature may use data after
   `observation_end`.
6. Then the temporal and behavioral features (`docs/feature_dictionary.md`
   §2–3) and baselines E0–E2 (`PLAN.md` §7).

EDA fixes: all done 2026-10-06 (item #26). Remaining follow-up:
- if the slides (Canva deck) use `account_activity_by_label.png` or
  `amount_distribution.png`, replace them with the regenerated figures.
  Also change any claim that positives are "more active" or "move more
  money".

## Next steps (as of this writing)

Week 1 is done (gate passed). Moving into Week 2 per `PLAN.md` Section 15
and the team plan in Section 17:

- **A (Data & Labeling Lead)**: labels done with option E (item #25); see
  "Next session" above. Plan §10 step 5 (temporal boundaries) is done on
  the label side. Transaction and initial Account graph features are complete;
  temporal/behavioral features are also complete; Entity/Bank KG features remain pending.
- **A also owns features (no B, item #23)**: see "Next session" above.
- **References**: `docs/references.md` maps each design decision to its
  sources, with a "checked" status for each. Open gaps:
  - window lengths;
  - Option-B per-typology rules (team design plus human audit);
  - self-transfer handling;
  - rounded amounts.
  Cite these in the final report's methods section.
- Consider enriching `src/data/run_eda.py::_render_attempt`'s human-audit
  diagrams with Bank ID and per-edge typology labels (advisor feedback
  #16.4) so the review is easier to reason about.
- Implement the documented Knowledge Graph schema in
  `src/features/network.py`: cutoff-safe Account transaction edges plus
  Entity ownership and Bank membership relationships. Add
  `neighborhood_risk_score` to the `docs/labeling_protocol.md` Section 4
  leakage-check table before using it.
- Extend `docs/feature_dictionary.md` with Entity/Bank KG feature definitions
  and lineage, then run E3 -> E4a -> E4b to measure incremental value.
- **B (Feature Engineer)**: role is vacant; A covers it (see above).
- **C (Modeling & Evaluation)**: can start `src/evaluation/metrics.py`
  (PR-AUC, Precision/Recall/Lift@K) independent of data/features.
- **D (Explainability & Product)**: can start the `app/streamlit_app.py`
  layout/skeleton without real data yet.
- Start EDA (`notebooks/02_eda.ipynb`) — currently an empty notebook, but
  `src/data/validate.py`'s output already gives a lot of the numbers an
  EDA notebook would otherwise compute from scratch (node/edge counts,
  typology counts, negative-account ratio, time range).
