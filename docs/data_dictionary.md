# Data Dictionary

Schema of the IBM AMLworld dataset (Kaggle:
`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`), confirmed
against downloaded HI-Small / LI-Small files. See `docs/data_catalog.yml`
for file-level metadata.

## `*_Trans.csv` — Transactions

| Column | Type | Description | Notes |
|--------|------|--------------|-------|
| Timestamp | datetime (`YYYY/MM/DD HH:MM`) | Transaction time | Use as the ordering field for temporal cutoffs |
| From Bank | string/int (bank code) | Sender's bank ID | |
| Account (1st occurrence) | string (hex-like ID) | Sender's account number | Joins to `*_accounts.csv` "Account Number" |
| To Bank | string/int (bank code) | Receiver's bank ID | |
| Account (2nd occurrence) | string (hex-like ID) | Receiver's account number | Column name duplicated in header — disambiguate by position when parsing |
| Amount Received | float | Amount credited to receiver | May differ from Amount Paid under currency conversion |
| Receiving Currency | string | Currency of amount received | |
| Amount Paid | float | Amount debited from sender | |
| Payment Currency | string | Currency of amount paid | |
| Payment Format | string | Payment channel/method (e.g. ACH, Cheque, Reinvestment, Credit Card, Wire) | |
| Is Laundering | int (0/1) | Ground-truth laundering flag | **Label source for `proxy_intermediary_label` construction** — transaction-level, not account-level |

## `*_accounts.csv` — Accounts

| Column | Type | Description | Notes |
|--------|------|--------------|-------|
| Bank Name | string | Bank display name | |
| Bank ID | int | Bank code | Joins to Trans "From Bank"/"To Bank" |
| Account Number | string | Account ID | Joins to Trans "Account" columns |
| Entity ID | string | Owning entity ID | |
| Entity Name | string | Owning entity display name (e.g. "Sole Proprietorship #x", "Corporation #x") | Synthetic; no real-world PII |

## `*_Patterns.txt` — Ground-truth laundering subgraphs

Plain-text file, not CSV. Structure:

```text
BEGIN LAUNDERING ATTEMPT - <TYPOLOGY>:  <free-text pattern params, e.g. "Max 16-degree Fan-Out">
<transaction rows in the same column order as *_Trans.csv, all with Is Laundering = 1>
...
END LAUNDERING ATTEMPT - <TYPOLOGY>
```

Confirmed typologies present in HI-Small / LI-Small (8 total, matching the
source paper): `FAN-OUT`, `FAN-IN`, `GATHER-SCATTER`, `SCATTER-GATHER`,
`CYCLE`, `RANDOM`, `BIPARTITE`, `STACK`.

This file is the **primary input to proxy-label construction**
(`src/labels/build_proxy.py`): it gives, per laundering attempt, the exact
ordered sequence of accounts/transactions and the pattern type, which
determines each account's structural role (source / intermediary /
destination) per `docs/labeling_protocol.md`.

## Dataset variants (Kaggle listing)

| Variant | Trans rows (approx, per source paper) | Laundering rate | Downloaded? |
|---------|-----|------------------|-------------|
| HI-Small | 5M | 1 in 981 | Yes |
| HI-Medium | 32M | 1 in 905 | No |
| HI-Large | 180M | 1 in 807 | Yes (179,702,229 local rows; see data catalog) |
| LI-Small | 7M | 1 in 1,942 | Yes |
| LI-Medium | 31M | 1 in 1,948 | No |
| LI-Large | 176M | 1 in 1,750 | No |

HI = higher illicit ratio, LI = lower illicit ratio. Small variants were
downloaded first per the "scale workable within budget" gate criterion
(`PLAN.md` Section 4, item 8); Medium/Large available on demand.
