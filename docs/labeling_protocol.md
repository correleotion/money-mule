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

## 2. Positive-label rule — CANDIDATE OPTIONS (team decision needed)

**Not yet decided.** This is a domain/business judgment call for the team,
not something to default on. Three candidates are drafted below, from
loosest to strictest. Whichever is chosen must be written down here
*before* `src/labels/build_proxy.py` is implemented, and not revised
afterward based on model performance (Section 5.2 — that's what
ablation E6 is for, not ad-hoc tuning).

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

### Decision needed from the team

1. Which option (A / B / C)?
2. If C: exact Δt and threshold values.
3. How to treat accounts appearing in multiple attempts with conflicting
   typology roles (e.g. intermediary in one CYCLE attempt, mere FAN-OUT
   recipient with no forward in another) — proxy-positive if *any*
   attempt qualifies it, as stated above, or something stricter?

### Sign-off (fill in before writing `src/labels/build_proxy.py`)

| Field | Value |
|-------|-------|
| Option chosen (A/B/C) | _not yet decided_ |
| Δt / threshold (if C) | _n/a_ |
| Multi-attempt conflict rule | _not yet decided_ |
| Decided by | _unassigned_ |
| Date | _unassigned_ |

**`src/labels/build_proxy.py` must not be written until this table is
filled in.**

## 3. Negative-label rule

TODO (depends on which option above is chosen): accounts that never
appear in any `*_Patterns.txt` attempt are the base negative pool (per
the Week 1 gate's Item 7 evidence: ~99.4-99.8% of accounts qualify). Team
should still decide whether to exclude any of them (e.g. accounts with
too few total transactions to be a meaningful negative) rather than
treating the full ~99% as negatives uncritically.

## 4. Label-only vs. feature-pipeline separation

List every rule component here that also risks appearing as a predictive
feature, and the ablation (E5) used to test it:

| Label-rule component | Overlapping feature? | Tested via |
|-----------------------|------------------------|------------|
| | | E5 |

## 5. Sensitivity / robustness

Alternative label definition used for ablation E6: TODO.
