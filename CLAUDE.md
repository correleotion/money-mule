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

## Source of truth for planning

- `CONCEPT.md` — high-level concept explainer (original).
- `PLAN.md` — the authoritative, execution-level plan: dataset strategy,
  Week 1 validation gate, proxy-label typology, feature dictionary
  pointers, E0-E9 ablation matrix, metrics, deliverables, 7-week schedule.
  When in doubt about scope or methodology, defer to `PLAN.md`.

## Repo structure (see README.md for the short version)

- `configs/` — YAML toggles for dataset choice, feature sets, ablations.
- `data/` — raw/interim/processed data. Raw dataset files are **gitignored**
  (see `.gitignore`); only `data/README.md` and `.gitkeep` placeholders are
  tracked. Provenance for whatever is currently in `data/raw/` lives in
  `docs/data_catalog.yml`.
- `docs/` — data dictionary, feature dictionary, labeling protocol, leakage
  controls, model card. Some are filled in with real content already (see
  Progress Log below); others are still templates with `TODO` markers.
- `src/` — pipeline code, one module per `PLAN.md` responsibility
  (data / labels / features / models / evaluation / visualization). As of
  now these are **stubs only** (docstring + `# TODO`), no logic implemented.
- `app/streamlit_app.py` — dashboard stub, already carries the required
  limitations disclaimer text (`PLAN.md` Section 14) — keep that text
  verbatim wherever the dashboard surfaces a risk score.
- `tests/` — leakage/split/label test stubs, to be filled in alongside
  their corresponding `src/` modules.
- `reports/` — `dataset_gate.md` (Week 1 checklist, not yet scored),
  `eda_decisions.md`, `final_report.md`, `experiment_results.csv`.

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
    expanded by an actual human team member (target n=20+) before Week 2
    label construction leans on it. Tests added in
    `tests/test_data_validation.py` (4 tests, all passing, skipped
    automatically if `data/raw/` isn't populated). Installed project deps
    into `.venv` via `pip install -e .` to make this runnable.

## Next steps (as of this writing)

- Run the Week 1 dataset validation gate (`PLAN.md` Section 4) against
  HI-Small/LI-Small and score `reports/dataset_gate.md`.
- Start EDA (`notebooks/02_eda.ipynb`) — currently an empty notebook.
- Finalize the exact proxy-label rule in `docs/labeling_protocol.md`
  Sections 2-3 before writing `src/labels/build_proxy.py`.
