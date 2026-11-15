# HI-Large Calendar November holdout evaluation

Authorized by Poom in this conversation on 2026-11-14, before extracting the
reserved test features or inspecting its label counts/scores. This is a separate
evaluation following the completed Calendar validation, not a change to that run.

- Observation: October 30-November 2, 2022; embargo November 3; labels November 4.
- Compare the existing single- and four-snapshot RF/SMOTE models, seeds 42/43/44.
  No refitting, train+validation pooling, tuning, new features or resampling test.
- Retain the original 67-column order, first-training-window FX, each arm's
  saved median/scaling, Option B/E eligibility and global ambiguity exclusion.
- Before test extraction, freeze hashes/runtime and reproduce all six original
  validation score vectors to absolute tolerance 1e-12 with saved models.
- Primary endpoint: four-minus-single AP on seed-averaged account scores;
  500 paired class-stratified account bootstrap draws, seed 42. Use the prior
  Calendar criterion: positive lower 95% bound and improvement in every seed.
- Also report AP, hits/precision/recall/lift at 25/50/100, sparse TP/FP (<=4
  external transactions), Rule B and random (200 rankings, seed 0).
- Report exclusions. Stop before scoring if otherwise eligible positives are
  lost through ambiguous account-number exclusion; do not change the cohort rule.
- Preserve the historical validation, September and Small artifacts. New work:
  data/interim/hi_large_calendar_test/ and data/processed/hi_large_calendar_test/.
  Aggregate evidence/report: reports/hi_large_calendar_test_evidence/ and
  reports/hi_large_calendar_test.md. Completed checkpoints are reused only when
  hashes match, never to select a different model after seeing test results.
- Bootstrap intervals condition on frozen models/class counts; they omit
  training/selection uncertainty and network/time dependence. Synthetic proxy
  labels, full-period pattern membership for negative eligibility, repeated
  accounts and excluded/unlabeled accounts limit conclusions. No complete
  Large dataset-gate claim or real-world probability interpretation is made.

The earlier Calendar protocol's reserved-test restriction applied to its
validation experiment. The user's explicit request now authorizes this separate
holdout evaluation. No commit or push is part of this task.
