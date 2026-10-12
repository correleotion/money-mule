# Labeling Protocol — `proxy_intermediary_label`

Pre-registered target-construction rule. Must be finalized **before**
feature engineering begins, and not revised based on model performance
(to avoid circularity). See `PLAN.md` Section 5.

## 1. Typology definitions

Confirmed from `data/raw/*_Patterns.txt` (ground truth, 8 typologies match
the source paper exactly — see `docs/data_dictionary.md`):

- **Fan-out**: one account sends to many distinct downstream accounts in
  sequence. Source account is not an intermediary; downstream accounts are
  candidate intermediaries only if they also forward funds onward.
- **Fan-in**: many accounts send to one converging account.
- **Gather-scatter**: funds converge from many sources into one account,
  then fan out again shortly after — the converging/scattering account is
  the clearest intermediary role.
- **Scatter-gather**: funds fan out from one source to many accounts, then
  re-converge to a destination — the fan-out/fan-in accounts are candidate
  intermediaries.
- **Cycle**: funds move through a closed loop of accounts (observed up to
  ~10 hops in HI-Small); all non-origin accounts in the loop are candidate
  intermediaries.
- **Bipartite**: dense many-to-many transfers between two account groups.
- **Stack**: sequential chain of transfers, account A -> B -> C -> ... —
  every middle account is a role-clear intermediary by construction.
- **Random**: no strong structural pattern; treat cautiously as a source of
  proxy-positive labels (weakest structural signal of the 8).

Each pattern occurrence in the file is delimited by
`BEGIN LAUNDERING ATTEMPT - <TYPOLOGY>` / `END LAUNDERING ATTEMPT -
<TYPOLOGY>` and lists the exact transaction rows (in `Trans.csv` column
order) belonging to that laundering attempt, in temporal order.

## 2. Positive-label rule — OPTION B SELECTED

**Primary definition selected: Option B (typology-differentiated roles),
on 2026-09-09.** Option A and Option C remain documented below as candidate
alternative definitions for sensitivity analysis (ablation E6). The primary
definition must not be revised afterward based on model performance
(Section 5.2 — that is what ablation E6 is for, not ad-hoc tuning).

An account is evaluated per laundering attempt (one `BEGIN/END LAUNDERING
ATTEMPT` block from `*_Patterns.txt`); an account proxy-positive in *any*
attempt it appears in is proxy-positive overall.

### Option A — Structural role only (loosest)

> An account is proxy-positive if, **within the same attempt**, it has
> both an inbound and an outbound laundering-labeled transaction, with the
> first inbound transaction timestamped before the first outbound one.

- Applies uniformly to all 8 typologies, including RANDOM.
- Pros: simple, easy to implement and audit, maximizes recall of
  candidate intermediaries.
- Cons: doesn't distinguish "real" intermediary structure (STACK, CYCLE)
  from weak/no structure (RANDOM, BIPARTITE) — likely to include accounts
  whose in/out timing is coincidental rather than launder-and-forward
  behavior. This is closest to the automated check already run for the
  Week 1 gate (`src/data/validate.py::check_role_recoverability`) — reusing
  it as the actual label (not just a gate sanity check) risks **Section 7
  circularity** if not handled carefully.

### Option B — Typology-differentiated roles (recommended starting point)

> Apply typology-specific rules instead of one blanket rule:
> - **STACK, CYCLE, GATHER-SCATTER, SCATTER-GATHER**: middle accounts
>   (inbound before outbound, per Option A's condition) are proxy-positive
>   — these typologies are intermediary-shaped by construction.
> - **FAN-OUT**: the fan-out source is **not** proxy-positive (it's the
>   origin, not an intermediary). Downstream recipients are proxy-positive
>   only if they *also* forward funds onward in the same or another
>   attempt (i.e. Option A's condition still applies to them).
> - **FAN-IN**: symmetric to FAN-OUT — the converging sink is not
>   proxy-positive unless it also forwards funds onward elsewhere.
> - **BIPARTITE**: treat as ambiguous — exclude from positive labeling by
>   default (dense many-to-many transfers don't cleanly imply an
>   intermediary role); revisit only if manual review of sample attempts
>   suggests otherwise.
> - **RANDOM**: exclude from positive labeling entirely — weakest
>   structural signal of the 8 (per `docs/labeling_protocol.md` Section 1).
>   Accounts here can still become proxy-positive via *other* attempts
>   they participate in.

- Pros: matches the actual semantics of each typology (Section 1) instead
  of treating them as interchangeable; reduces false positives from
  FAN-IN/FAN-OUT endpoints and RANDOM noise.
- Cons: more implementation surface, more decisions to document and
  defend (this is the option most likely to need the sensitivity/
  ablation work in Section 5).

### Option C — Option B + quantitative pass-through threshold (strictest)

> Same typology rules as Option B, plus a **pass-through ratio
> requirement**: an account only qualifies if
> `amount forwarded within Δt / amount received >= threshold`
> (suggested starting point: Δt = 24 hours, threshold = 0.8 — both **TODO,
> confirm with team before implementation**).

- Pros: closest to the actual definition of "money mule" behavior in
  `CONCEPT.md` Section 4.3 (flow_similarity / pass-through) — filters out
  accounts that technically had inflow-then-outflow but kept most of the
  money or forwarded it much later.
- Cons: Δt and the ratio threshold are exactly the kind of features listed
  in `docs/feature_dictionary.md` Section 3 (`pass_through_ratio`,
  `forwarded_within_24h`) — **using them to define the label makes them
  unusable, or only cautiously usable, as predictive features** without
  triggering Section 7 circularity. If Option C is chosen, `holding_time`
  / `pass_through_ratio` / `forwarded_within_*` features must be flagged
  in Section 4's table below and tested via ablation E5.

### Cross-attempt aggregation — selected rule

An account is proxy-positive if **any one attempt** qualifies it under
Option B. A non-intermediary role in another attempt does not cancel positive
evidence. For auditability, the label output records the number of qualifying
attempts and their typologies. These ground-truth-derived fields are label
metadata and must never be predictive features.

### Sign-off (fill in before writing `src/labels/build_proxy.py`)

| Field | Value |
|-------|-------|
| Option chosen (A/B/C) | **B — typology-differentiated roles (primary)** |
| Δt / threshold (if C) | _n/a_ |
| Multi-attempt conflict rule | **Positive if any attempt qualifies** |
| Decided by | Project team (user-confirmed) |
| Date | 2026-09-09 |

**`src/labels/build_proxy.py` must not be written until this table is
filled in.**

## 3. Negative/unknown-label rule — selected

An account receives label 0 (`negative_unknown`) only when both conditions
hold:

1. It never appears in any supplied `*_Patterns.txt` laundering attempt.
2. At or before the prediction cutoff, it has at least one inbound and at
   least one outbound transaction.

The observability rule gives positive and negative/unknown accounts the same
minimum opportunity to act as an intermediary, reducing the risk that a model
learns the shortcut "has both directions = positive." Accounts in a laundering
attempt that do not qualify as Option-B intermediaries are **unlabeled**, not
negative. Accounts without both transaction directions are also excluded from
model training. Because absence from the synthetic ground truth does not prove
legitimacy, label 0 is always described as negative/unknown, never confirmed
negative.

Robustness analysis will compare this primary pool with (a) non-attempt
accounts having at least two transactions in either direction and (b) a
minimum-five-transaction pool if EDA shows enough support. Negative
downsampling or class weighting may be used only in training; validation and
test sets must preserve the evaluation population's prevalence.

### 3.1 Snapshot (modeling) labels — decided 2026-10-05, amended 2026-10-06

Full-period labels are EDA/audit metadata only. Modeling labels are built per
snapshot in `configs/data.yml` (train/validation/test label days Sep 6/8/10)
by `src/labels/snapshot.py`:

| Status | Rule |
|---|---|
| Positive (1) | Has an Option-B `qualified_at` event inside the snapshot's label horizon **and** has at least one inbound transaction from another account and one outbound transaction to another account inside the snapshot's observation window. Accounts that also qualified before the horizon remain positive. |
| Negative/unknown (0) | Never appears in any laundering attempt **and** has at least one inbound transaction from another account and one outbound transaction to another account inside the snapshot's observation window. |
| Unlabeled | Every other account, including accounts that qualified before the horizon but not inside it, laundering non-intermediaries, accounts without both directions inside the observation window, and account numbers that occur at more than one bank. |

Self-transfers (sender = receiver) never count as inbound or outbound
evidence, and they are ignored when deciding whether an account forwarded
laundering funds (Option-B `qualified_at`). Membership in a laundering
attempt is still checked against the full attempt, so an attempt account
never becomes label 0.

Current counts (label 1 / label 0): train 45 / 141,321, validation
52 / 82,360, test 41 / 82,216.

Decisions and reasons:

1. **Repeat qualifiers stay positive.** An account that qualified earlier and
   qualifies again inside the horizon is a true positive for that horizon.
   Labels come only from the horizon and no label enters the features, so this
   is not leakage. Excluding them would have removed 7/8/4 positives
   (7.7%/7.3%/4.3%).
2. **The observability check uses only the observation window**, the same
   window the features use, for both classes and all snapshots. The rejected
   alternative (inbound and outbound anywhere from the data start to the
   observation end) gave more positives (83/106/88 vs 83/55/41), but in
   validation and test about 41% of negatives had zero transactions in the
   window versus 13–14% of positives, and training had none. That would let the
   model learn "inactive = negative" and would make training differ from
   evaluation.
3. **Self-transfers are excluded (amended 2026-10-06).**
   - Reason: a self-transfer does not move money to or from another
     account, so it is not evidence of receiving or forwarding funds. The
     FBI money-mule definition is "receive funds and then forward all or a
     portion of the funds on to another individual" (`docs/references.md`,
     R2).
   - The rule was not changed to improve model scores. The code had counted
     a self-transfer as both inbound and outbound, which was not a team
     decision. As a result, 99% of 129,781 train label-0 accounts active
     only on Sep 1 (the simulator's start-up day) passed the check through a
     self-transfer alone.
   - Self-transfers are 11.6% of transactions but only 11 of the 5,177
     laundering transactions.
   - Effect: label 1 goes from 83 / 55 / 41 to 45 / 52 / 41. The 37 train
     positives that drop out are real intermediaries without a transfer to
     or from another account in the window. They become unlabeled, not
     label 0.
   - Alternatives are in `reports/proxy_label_summary.md` ("Open issue").
     The earlier rule remains available as `count_self_transfers=True` for
     robustness checks.
   - Pending advisor confirmation; reversible in one line.
4. **Account numbers shared by banks are unlabeled.** Labels are keyed by
   account number. 8 numbers occur at more than one bank (none is in a
   laundering attempt), so they would merge different accounts.

Known limitation: with one-day horizons, positives per snapshot are small
(45/52/41), so test metrics such as Precision@K will be noisy.
Larger positive counts are a robustness item (LI-Small, longer horizons), not a
change to the primary rule.

## 4. Label-only vs. feature-pipeline separation

List every rule component here that also risks appearing as a predictive
feature, and the ablation (E5) used to test it:

| Label-rule component | Overlapping feature? | Tested via |
|-----------------------|------------------------|------------|
| Inbound-before-outbound structural role | Temporal sequencing features | E5 |
| Strict inflow-before-outflow intermediary role | FIFO pass-through/forwarding, holding-time quantiles, retained share, fan/split/consolidation indicators; observation ledger only, no attempt metadata | Exclude the full behavioral group in E5; thresholds remain design choices |
| At least one inbound and one outbound for negative eligibility | Transaction counts/degrees | Apply to both classes; verify via E5 |
| Laundering-attempt membership and qualifying typology metadata | Forbidden as predictive inputs | Feature-lineage check + E5 |

## 5. Sensitivity / robustness

The pre-registered E6 alternative is **Option A (structural role only)**:
within any of the eight typologies, an account is positive when it has both an
inbound and outbound laundering transaction in the same attempt and its first
inbound strictly precedes its first outbound. E6 retains the primary
negative/unknown observability rule from Section 3 so the ablation changes the
positive definition rather than the evaluation population at the same time.

Option C is deferred to a secondary robustness check because its quantitative
pass-through threshold directly overlaps planned behavioral features. If it is
run, all threshold-adjacent features must be excluded and reported under E5.
