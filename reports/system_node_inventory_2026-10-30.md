# System node inventory — 2026-10-30

Complete static ownership inventory; node identities remain dataset-scoped.

| Dataset | Accounts | Entities | Banks | Observation transfers | Scored accounts |
|---|---:|---:|---:|---:|---:|
| HI-Small | 518,581 | 166,207 | 30,470 | 1,379,551 | 82,412 |
| LI-Small | 712,688 | 224,931 | 41,815 | 1,880,369 | 0 |
| HI-Large | 2,126,855 | 670,231 | 122,333 | 7,705,416 | 404,185 |

Total: **4,614,111 typed nodes**. Account row counts independently match the
source ownership CSVs. Other IBM variants have no local source files.

Ownership is full-file, static context and includes unobserved/unscored accounts.
Transfer observations are Sep 3-6 for Small/LI-Small and Aug 3-6 for Large.
Large transfer count independently matches the original daily-activity output.
Scores are previously saved validation scores (Large August only); scores are
not calibrated probabilities or newly evaluated model results.

The primary home canvas now submits one WebGL point per source node, without
cluster replacement or sampling; the grouped diagram is supplementary. Stable
source-row ordinals map point IDs to real database records. Coordinates are
inventory display positions, not network/semantic communities. Full-system
edges are not drawn; focused account KG supplies relationships. A zoomed-out
view has overlapping points and requires WebGL 2.
Each dataset's bank view shows up to 60 banks with total coverage disclosed.
A paginated registry exposes all individual nodes; graph exploration displays
up to 30 direct accounts and reports omissions. The graph does not imply links
between separate simulated datasets. No new held-out evaluation was performed.

Validation: 103 tests passed, 1 skipped, 4 warnings in 35.79 seconds; two Node
ordinal mapping tests passed.
Production frontend build passed in 1.34 seconds. Real graphs were read back for
all three sources; HTTP catalog, Large KG and LI-Small pagination passed.
Native Chrome visibly rendered all 4,614,111 submitted nodes; GPU picking
resolved HI-Large Account 81D950120 / Bank 72269 and filtered the exact registry
row. Zoom button changed 100% to 180%. Other GPUs/context-loss remain untested.

Entrypoint: `python -m src.visualization.investigation_server`, localhost:8765.
Index rebuild: `python -m src.visualization.system_catalog --build` (see README).
