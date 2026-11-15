# HI-Large September reproduction

Completed run: `data/processed/hi_large_experiment/20261102_230157_567798`.
Executed notebook 11 via `scripts/rerun_hi_large.py`, changing only MODE to
`experiment`. Original notebook and earlier outputs were retained. Test was
not evaluated. Local Small/Medium reference artifacts were unavailable, so
the cross-dataset comparison includes Large only.

| Arm | Seed-mean AP | Hits@100 |
|---|---:|---:|
| Baseline | 0.169319 | 36 |
| Positive bootstrap | 0.148564 | 34 |
| SMOTE | 0.179409 | 38 |
| Class weight 5 | 0.171163 | 36 |

These values reproduce the September report to its published precision.
Train has 407,676 accounts / 222 proxy positives; validation has 297,155
accounts / 209 proxy positives. SMOTE's paired AP-difference interval against
baseline still crosses zero. The reason for a reported Mac discrepancy is
unresolved without that run's inputs, configuration and environment.

The compact evidence files include input hashes, settings, package versions,
per-seed metrics and conditional bootstrap summaries. Large features, model
inputs, account scores and interrupted-run files remain local and ignored.

To rerun from the repository root:

```powershell
.venv\Scripts\python.exe -u scripts/rerun_hi_large.py
```

Select the repository `.venv` kernel to execute notebook 11 directly instead.
Every invocation creates a new output folder. A stopped run restarts from
the beginning. Logs and runtime metadata are in `data/processed/hi_large_reruns/`;
successful execution ends with `COMPLETE:` in its log.
