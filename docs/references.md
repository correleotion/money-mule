# References

Sources behind the project's design decisions, for the final report's
methods section. "Checked" means the source was opened and the cited claim
was read in it (2026-10-06); "not opened" means the citation is standard but
was not re-read here. Dataset-selection sources are in
`docs/dataset_landscape.md`.

## 1. Sources

| ID | Reference | Checked |
|---|---|---|
| R1 | Altman, E., Blanuša, J., von Niederhäusern, L., Egressy, B., Anghel, A., Atasu, K. "Realistic Synthetic Financial Transactions for Anti-Money Laundering Models." NeurIPS 2023 Datasets and Benchmarks Track. [PDF](https://proceedings.neurips.cc/paper_files/paper/2023/file/5f38404edff6f3f642d6fa5892479c42-Paper-Datasets_and_Benchmarks.pdf), arXiv:2306.16424 | Yes |
| R2 | Federal Bureau of Investigation. "Money Mules." Public Service Announcement I-111919-PSA, 19 November 2019. [PDF (Europol copy)](https://www.europol.europa.eu/sites/default/files/documents/emma_psa_fbi.pdf) | Yes |
| R3 | Zhang, Y., et al. (OCBC). "Detection, Attribution, Narration: An End-to-End Pipeline for Explainable Money Mule Identification." KDD 2026 Workshop on Machine Learning in Finance. [arXiv:2607.17586](https://arxiv.org/html/2607.17586v1) | Yes |
| R4 | Kaufman, S., Rosset, S., Perlich, C., Stitelman, O. "Leakage in Data Mining: Formulation, Detection, and Avoidance." ACM Transactions on Knowledge Discovery from Data 6(4), 2012. [doi:10.1145/2382577.2382579](https://doi.org/10.1145/2382577.2382579) | Abstract only |
| R5 | Pendlebury, F., Pierazzi, F., Jordaney, R., Kinder, J., Cavallaro, L. "TESSERACT: Eliminating Experimental Bias in Malware Classification across Space and Time." USENIX Security 2019. [Link](https://usenix.org/conference/usenixsecurity19/presentation/pendlebury) | Abstract only |
| R6 | López de Prado, M. *Advances in Financial Machine Learning.* Wiley, 2018 (purged cross-validation and embargo). | Not opened (secondary summaries only) |
| R7 | Malik, A. "Do Transaction-Level and Actor-Level AML Queues Agree? An Empirical Evaluation of Granularity Effects on the Elliptic++ Graph." 2026. [arXiv:2604.23494](https://arxiv.org/abs/2604.23494) | Abstract only |
| R8 | Manning, C. D., Raghavan, P., Schütze, H. *Introduction to Information Retrieval.* Cambridge University Press, 2008 (Ch. 8, precision at k). | Not opened |
| W1 | Rutu-RD. "aml-transaction-detection" (GitHub project on HI-Small). [Link](https://github.com/Rutu-RD/aml-transaction-detection) | Yes (individual project, weak) |
| W2 | Industry money-mule red-flag write-ups, e.g. [Fluxforce](https://www.fluxforce.ai/typologies/mule-networks), [Trustfull](https://trustfull.com/articles/how-to-spot-money-mule-red-flags-in-banking) | Yes (vendor blogs, weak) |

## 2. Decision → source

| Decision (where) | What the source supports | Sources | Strength |
|---|---|---|---|
| Dataset, 8 typologies, 10-day HI-Small span | Dataset description, Table 4 | R1 | Strong |
| Proxy-positive = intermediary that receives then forwards (`labeling_protocol.md` §2, Option B) | FBI: mules are "asked to receive funds and then forward all or a portion of the funds on to another individual" | R2 | Strong for the idea; the per-typology role rules are the team's own design, checked by the 40/40 human audit |
| In+out observability rule (`labeling_protocol.md` §3) | Same R2 sentence: a mule both receives and forwards. The shortcut-control reasoning is the team's own | R2 (partial) | Medium |
| Do not count self-transfers as in/out evidence (option E, open) | No authoritative source. R1 does not mention self-transfers. One HI-Small project drops them | W1 | Weak; justify with our own data (11 of 5,177 laundering transactions are self-transfers) |
| Temporal split instead of random split (`configs/data.yml`) | Leakage definition and learn–predict separation; temporal bias inflates results; the dataset authors also split by time (60/20/20) | R4, R5, R1 | Strong |
| Embargo day between observation and label (`docs/leakage_controls.md`) | Purging and embargo against serial-correlation leakage | R6 | Medium (book not re-read) |
| 4-day observation, 1-day embargo, 1-day horizon lengths | None. Chosen to fit three snapshots in the 10 usable days | — | Gap |
| Transaction features: in/out counts, amounts, ratios (`feature_dictionary.md` §1) | Account-level mule model uses "transaction count and amount for all (debit and credit), debit, and credit transactions; credit-to-debit ratios" | R3 | Strong |
| Payment-format and currency features | Dataset provides formats (Table 5) and multiple currencies | R1 | Medium (describes the data, not their predictive value) |
| Rounded-amount share | Round amounts listed as a mule red flag | W2 | Weak |
| Capacity-aware metrics: Precision@K, Recall@K (`PLAN.md` §10) | Budgeted investigation metrics (yield@budget) for AML queues; precision at k as a standard ranking metric | R7, R8 | Medium |

## 3. Open gaps

- Window lengths (4 + 1 + 1 days): no source; state them as a design choice
  constrained by the 10-day dataset.
- Option-B per-typology role rules: team design; cite R2 for the concept and
  the human audit for validation.
- Self-transfer handling: no authoritative source; argue from data.
- Rounded amounts: find a regulator or academic source, or drop the claim.
