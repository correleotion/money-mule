# Human Sanity-Audit Instructions

Purpose: independently verify that Option B assigns plausible intermediary
roles in real HI-Small laundering attempts. This review is mandatory because
automated graph rules cannot establish semantic correctness by themselves.

## Review pack

- Checklist: `reports/human_audit_sample.csv`
- Diagrams: `reports/figures/human_audit/`
- Label definition: `docs/labeling_protocol.md`

The sample contains 40 attempts: five from each of the eight typologies.
Attempts were selected deterministically at evenly spaced positions across
each typology's transaction-count distribution, including its smallest and
largest attempts, rather than selecting only the easiest examples.

## What the reviewer must do

For every row:

1. Open the referenced diagram and inspect the corresponding attempt.
2. Confirm the transaction direction and whether the red accounts satisfy the
   Option-B intermediary role.
3. Enter `yes` or `no` under `reviewer_agrees_yes_no`.
4. If `no`, enter the corrected intermediary account IDs and explain why.
5. Fill reviewer name, review date, and notes. Do not leave blanks.

For FAN-IN/FAN-OUT, a red recipient may qualify because it sends a later
laundering outflow in another attempt; verify this against the pattern data if
the reason is not visible inside the displayed subgraph. BIPARTITE and RANDOM
should not directly create Option-B positives.

## Sign-off rule

Item 10 in `reports/dataset_gate.md` can move from provisional to complete
only after all 40 rows have been reviewed by a human team member. Record the
number of agreements, disagreements, corrections, reviewer, and date in the
gate report. Do not change the primary label definition in response to model
performance; genuine semantic corrections must be versioned and documented.

## Completion record

Human reviewer Phakpoom completed all 40 HI-Small rows across 2026-09-27 and
2026-09-28. Result: 40 agreements, 0 disagreements, and 0 label corrections.
The signed checklist is `reports/human_audit_sample.csv`.
