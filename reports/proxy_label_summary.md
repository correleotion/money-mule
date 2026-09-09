# HI-Small Proxy Label Summary

Primary rule: Option B (typology-differentiated roles), documented in
`docs/labeling_protocol.md`.

Run date: 2026-09-10

Inputs:

- `data/raw/HI-Small_Trans.csv`
- `data/raw/HI-Small_Patterns.txt`

Output: `data/processed/HI-Small_proxy_labels.csv` (gitignored)

## Population summary

| Label status | Accounts |
|---|---:|
| Positive | 735 |
| Negative/unknown | 399,454 |
| Excluded: insufficient observability | 112,456 |
| Excluded: laundering non-intermediary | 2,435 |
| **Total** | **515,080** |

Among the 400,189 labeled accounts, proxy-positive prevalence is 0.1837%.
Across all accounts, proxy-positive prevalence is 0.1427%.

The 735 positives have at least one qualifying attempt. Their mean number of
qualifying attempts is 1.148, the median is 1, and the maximum is 13.

Positive accounts attributed by qualifying typology (an account may appear in
more than one row): SCATTER-GATHER 278, STACK 226, CYCLE 216,
GATHER-SCATTER 46, FAN-OUT 27, and FAN-IN 11.

Automated QA confirms that account IDs are unique, positive accounts have
both transaction directions and qualifying evidence, negative/unknown
accounts meet the observability rule, and excluded rows have no numeric
label. Timestamped qualification events are written by the EDA workflow for
future label-horizon construction.

## Reproducibility

Output MD5: `cf15e844f1b294b2a6dc031f0675a4dd`

Command:

```powershell
python -m src.labels.build_proxy `
  --transactions data/raw/HI-Small_Trans.csv `
  --patterns data/raw/HI-Small_Patterns.txt `
  --output data/processed/HI-Small_proxy_labels.csv
```

This is an account-level proxy label derived from synthetic laundering
patterns. It is not a confirmed money-mule determination.
