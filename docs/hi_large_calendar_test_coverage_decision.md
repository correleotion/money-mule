# Calendar Test: coverage decision, 2026-11-15

The original November 14 protocol stopped before scoring because the audit found
one otherwise eligible proxy-positive account number excluded by the unchanged
global ambiguity rule. The original frozen protocol and its hashes remain intact.

On November 15 (Asia/Bangkok), Poom explicitly selected:
“ประเมินต่อและเปิดเผยข้อจำกัด (แนะนำ)” in response to the question specifying
397,717 retained rows / 197 positives, and one positive lost from 198 before
exclusion. No November model score, AP or Top-K result had been computed.

Proceed only with that retained population and the original six saved models,
67 features, per-arm train-only preprocessing, FX, seeds and statistical criteria.
Do not restore/merge the ambiguous account, relabel it or change the cohort rule.
Disclose the 2,127 excluded eligible rows including positive number 81792A440,
shared by banks 125957 and 211096. The no-positive-loss gate **failed** and remains
failed; this decision authorizes evaluation despite that coverage limitation.
No full Large Dataset Gate or all-account coverage claim is permitted.

The machine-readable decision binds the original protocol hash, original runner
hash, amended runner hash, exact population and excluded positive identity. The
only runner change allowed by its original input check is this recorded amendment.
All frozen data/model/preprocessing/Validation hashes must still match. A copy of
the original runner remains under the local processed test directory.

Primary comparison remains four-minus-single AP using seed-averaged scores,
500 paired class-stratified account bootstrap draws, seed 42; a gain requires a
positive lower 95% bound and improvement in every paired seed. This criterion
does not override the failed coverage gate. The November test will be used after
scoring, with no tuning or subsequent model selection on it.
