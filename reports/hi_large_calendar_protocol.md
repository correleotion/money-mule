# HI-Large calendar extension — frozen 2026-10-20

This protocol is written before computing features, label counts or model scores for
the new snapshots. It is a new validation experiment; no claim is based on comparing
AP from October directly with the earlier August validation.

- Source: the same verified 179,702,229-row HI-Large file. Daily activity is stable
  through Nov 5; the sharp drop from Nov 6 excludes the later tail from this design.
- Four weekly Monday label days: Sep 5/12/19/26. Each observation uses the preceding
  Wednesday–Saturday, Sunday embargo, Monday label. Validation: Oct 5–8 observation,
  Oct 9 embargo, Oct 10 label. All training labels precede validation observation.
- Reserve Oct 30–Nov 2 observation / Nov 3 embargo / Nov 4 label as a test. Do not
  build its feature table, inspect its label counts, or score it in this experiment.
- Existing Option B + E eligibility and account-number ambiguity exclusion remain.
  Each training snapshot must have unique IDs and no conflicting labels. Repeated
  accounts across training snapshots remain separate account-time rows and are counted
  explicitly; they are not claimed to be independent new accounts.
- Primary comparison: E3 RF/SMOTE 2,250 trained on the first snapshot vs the same
  model trained on all four. Use all eligible negatives, same validation accounts,
  seeds 42/43/44, existing 300 trees / leaf 5 / sqrt features. No tuning/grid search.
  Fit preprocessing within each training arm only. Freeze FX at the first train
  observation window for every snapshot. No validation/test resampling.
- Primary endpoint: AP difference (four minus one), 500 paired class-stratified
  validation-account bootstraps, seed 42. Apply the existing project rule: claim an
  AP gain only if the conditional 95% interval is entirely above zero AND AP improves
  in every seed. A crossing interval means no evidence of a gain. Always report
  hits/precision/recall/lift@25/50/100 and changes even if AP improves.
- Rule B and 200-draw random baselines use this same validation. Five train-label
  permutations (1001–1005; RF/SMOTE seed 42) are a negative-control diagnostic for
  the four-snapshot arm, not proof of no leakage or a formal significance test.
- Account bootstrap excludes training/selection uncertainty and graph/time dependence.
  Repeated training accounts introduce further dependence. Interpret results as a
  controlled addition-of-snapshots comparison, not causal isolation of positive count.
- Keep the earlier August experiment, Small artifacts, signed/unsigned human review
  records and original configs intact. New outputs: `data/processed/hi_large_calendar/`;
  cache/logs: `data/interim/hi_large_calendar/`. Do not commit or push automatically.

The human audit remains unsigned; this experiment cannot supply human sign-off or
claim a completed Dataset Gate. If resource or data validation fails, retain stage
logs/checkpoints and report the actual failure rather than silently subsampling.
