# HI-Large pass criteria and work split (Plan B selected 2026-10-27)

**Status:** Poom instructed proceeding with September Plan B on 2026-10-27,
then reassessing Plan C separately. The existing model and evaluation criteria
below are retained as execution defaults; no wider team or advisor approval is
claimed. Gate 1 evidence must be complete before any Large test scores are opened.
Executable design: `configs/hi_large_september.yml`.

Context: `reports/dataset_comparison_summary.md` (Section 6) and
`reports/hi_large_experiment.md`. The Small test result is unchanged and is not
re-run. This document covers Large only.

## 1. Gate 1: data must be correct before any test is scored

If any item fails, do not evaluate the Large test.

1. Human audit of 40 Large attempts (5 per typology, same procedure as the Small
   audit in `reports/human_audit_sample.csv`) is complete, with no material label
   errors. *Source: our own design, modelled on dataset gate item 10 for Small.*
2. The 16,496 account numbers excluded as ambiguous (Small: 8) are
   checked: how many positives were lost, and whether important accounts vanish.
   *Source: our own design. The conservative execution rule below requires zero
   excluded eligible proxy positives and disclosure of other coverage losses.*
3. Test dates are fixed and written down before any result is seen.
   *Source: general practice, see references.*

### Gate 1 status (2026-10-27, September checks complete before test scoring)

| Item | Status | Evidence |
|---|---|---|
| 1. Human audit | ☑ Done | Romnalin reviewed all 40 attempts on 2026-10-25: 40 agreements, 0 disagreements, 0 corrections. `reports/hi_large_human_audit_sample.csv`; summary and observations in `reports/dataset_gate.md` (HI-Large section). |
| 2. Ambiguous account numbers | ☑ Done for retained proxy cohort | September train/validation/test lose 849/395/424 eligible negative/unknown rows, respectively, and zero eligible positives in every split. High-flow flags: 5/2/3. Raw labels match the original September train/validation; validation counts and flow match saved features. See reports/hi_large_september_pretest.md and data/processed/hi_large_september/ambiguity_summary.csv. |
| 3. Test dates fixed | ☑ Done | Plan B: observation Sep 5-8, 2022; embargo Sep 9; label Sep 10. Fixed on Oct 27, 2026 after seeing September validation and before test scoring. November remains reserved for a separately considered Plan C. |

Gate 1 is complete for the retained eligible, unambiguous proxy-labeled cohort.
The evidence was saved and checked before opening test scores. Zero
proxy-positive loss is a conservative execution rule, not a sourced universal
threshold or proof of no coverage bias. High-flow amounts of excluded account
numbers may merge banks; inspect and disclose them, without claiming that the
retained cohort represents all bank accounts. Best/worst-case recovered-positive
counts alone do not establish bounds for AP or the AP difference versus Rule B.
The largest excluded test account-number flow is about USD 14.47 billion
(8202671F0, negative/unknown under the supplied patterns). This merged flow is
not a single bank-account balance or evidence of benignness; retain it as an
explicit coverage limitation. No claim of Large Dataset Gate 10/10 is made.

## 2. Gate 2: model result on the new Large test (frozen model, scored once)

Frozen model: Large RF + SMOTE 2,250 (E3, 67 features). Large RF baseline is the
comparison arm.

Use the original September train only, original preprocessing/FX and seeds
42/43/44; do not refit on train plus validation. Verify reconstructed model
validation scores against the saved September scores before scoring test.
Primary estimate uses the mean scores across seeds, with 500 paired,
class-stratified account bootstrap draws (seed 42). Rule B ranks distinct
(bank, account) counterparties; random uses 200 draws (seed 0). Sparse means
at most three external observation transactions, matching the September run.
This is an evaluation of the eligible, unambiguous proxy-labeled cohort.

### Recorded outcome (2026-10-27)

The selected test was scored once with the six verified frozen model/seed
instances; scores are sealed in `data/processed/hi_large_september/`.
SMOTE seed-mean AP is 0.11382573 versus Rule B 0.00235541; AP difference
+0.11147032, conditional 95% interval [0.07091877, 0.16185337]. The primary
positive-lower-bound criterion is met. RF baseline AP is 0.12683272; SMOTE
minus RF is -0.01300698 [-0.03537000, 0.00463456], so no SMOTE gain over RF
is established. Hits@100: SMOTE 20/189, RF 28/189, Rule B 0/189. Both learned
arms miss all 10 sparse test positives. Do not tune or re-score this test.
Full per-seed results, precision/recall/lift and uncertainty are in
`reports/hi_large_september_completion.md`. C remains separate and unexecuted.

1. Primary metric: AP with a 95% class-stratified bootstrap interval.
2. Pass = the paired AP difference versus rule B has an interval entirely above
   zero. The rule B and random baselines for Large must be computed first.
3. If the interval crosses zero, report "no evidence of a gain". This is a valid
   result, not a failure.
4. Report Precision@100 and Lift@100 with intervals, and per-seed results, as
   supporting information. No minimum numbers are set.
5. Report sparse-positive recall and sparse false positives as they are, as a
   limitation. No pass/fail threshold, because validation has only 6 sparse
   positives, so any threshold would be noise.
6. Do not use Small's thresholds (sparse FP below 57, at least 12 hits) for Large.

Dropped from the earlier draft: "AP improves in every seed" as a pass condition.
It was the team's reading of "consistently" in `PLAN.md` Section 7, with no
external source found. Per-seed AP is reported instead. The team may add it back
if it wants a stricter rule.

## 3. What is and is not sourced

| Item | Basis |
|---|---|
| Fix criteria before seeing results; score test once | Dwork et al., arXiv:1506.02629, and the Google Research blog on the reusable holdout (pre-registration is named there as the standard alternative; that sentence was truncated in the search snippet, confirm in the full text) |
| Stratified bootstrap interval for PR-type metrics | `precrec::auc_boot` documentation; MetricGate bootstrap documentation (web sources, not peer reviewed) |
| Uncertainty depends on the number of real minority cases, not on oversampling | Towards Data Science article (blog, not academic) |
| Evaluate as Precision@K / yield at a review budget | arXiv:2604.23494 (Elliptic++ queue granularity) and arXiv:2608.15447 (Rwandan mobile money); only search summaries were read, not the full papers |
| Pass = interval above zero | General significance-test logic; also `PLAN.md` Sections 7 and 10 |
| Gate 1 items, no thresholds for sparse metrics | Our own design, no external source |

No source found sets a minimum number of hits, a value of K, or a sparse-positive
recall target. Those are team decisions and must be recorded with a reason.
The arXiv papers above were found by web search and were not opened in full;
check them before citing.

## 4. Work split

**Friend (has the raw Large files):**
1. Review of Large: the 6 missed sparse positives (rank, main features, why not in
   Top 100), the excluded 16,496 account numbers (positives lost), seed stability.
2. Build the Large human audit pack (40 attempts, CSV and images) and send it.
3. Compute rule B and random baselines for Large on validation.
4. Send the small result files from `data/processed/hi_large_experiment/`.

Historical progress (2026-10-25): item 2 was done (pack built in the August run,
`hi_large_review_pack.zip`, and reviewed, see Gate 1 status). Item 3 is done for
the August validation only (`reports/hi_large_august_validation.md` Section 1).
Item 1 is partly done for August: the six missed sparse positives from the
September run were not reproduced there because the window differs; their exact
review was still pending at that date, and is now completed below.

**Update 2026-10-27:** September validation follow-up is complete: Rule B AP
0.00222423 and 0 hits@100; random (200 draws) AP 0.00075453 and 0.095 hits@100.
All six original sparse positives were identified, with per-seed/mean ranks,
raw feature evidence and SHAP additivity checks. All six baseline/SMOTE model-seed
validation score vectors reproduced within 1e-12. Gate 1 is complete for the
stated cohort; the selected one-shot test may proceed under Section 5.

## 5. Sign-off (fill in before scoring the Large test)

| Item | Value |
|---|---|
| Plan authorized by | Poom, instruction to proceed with B before reconsidering C in this conversation |
| Date | 2026-10-27 (Asia/Bangkok) |
| Large test dates | Observation 2022-09-05 through 2022-09-08; embargo 2022-09-09; label 2022-09-10 |
| Execution criteria | Existing Gate 2 retained, with explicit settings in configs/hi_large_september.yml; no new team-wide approval claimed |
| "Material" label loss threshold (Gate 1, item 2) | Stop automatic scoring if any eligible proxy positive is excluded in any September split; inspect/disclose all exclusion coverage and high-flow flags |
| Advisor consulted | Not recorded; do not infer advisor endorsement |

Plan C remains separate and unexecuted. Do not select or tune C to repair a
disappointing B test result, and do not reuse B test as a validation set.

## 6. Historical message draft (superseded by the 2026-10-27 execution decision)

> สวัสดี อ่านแผนต่อของ Large ในสรุปเปรียบเทียบแล้ว เห็นด้วยกับทั้ง 4 ข้อ
> ขอแบ่งงานดังนี้ เพราะข้อ 2 ต้องใช้ข้อมูลดิบ Large ซึ่งเครื่องเรามีไม่พอ
>
> **ขอให้ช่วยทำ (ใช้ข้อมูลในเครื่องเพื่อน)**
> 1. ตรวจข้อมูลและข้อผิดพลาดของ Large แล้วส่งตารางสรุปมา: 6 sparse positives ที่พลาด
>    (อันดับ, feature หลัก, เหตุผลที่ไม่ติด Top 100), 16,496 account ที่ถูกตัด
>    (มี positive หายไปกี่ตัว), seed stability ของ seed 42/43/44
> 2. สร้าง pack human audit ของ Large 40 attempts (5 ต่อ typology เหมือน Small)
>    เป็น CSV และรูป ส่งมาให้ตรวจ
> 3. คำนวณ rule B และ random ของ Large (บน validation ก่อน) เพื่อใช้เป็นตัวเทียบ
> 4. ส่งไฟล์ผลขนาดเล็กใน `data/processed/hi_large_experiment/`
>    (CSV/NPZ คะแนนและ metrics ไม่ต้องส่งข้อมูลดิบ)
>
> **เกณฑ์ผ่านของ Large (ร่าง ขอให้ช่วยดูว่าเหมาะไหม)**
> - ตั้งล่วงหน้าก่อนดูผล test วัดครั้งเดียว ตรึง Large RF+SMOTE ไม่แก้อีก
> - ตัวชี้วัดหลักคือ AP พร้อมช่วง bootstrap 95% แบบ stratified
> - ผ่านเมื่อช่วงของผลต่าง AP เทียบกับ rule B อยู่เหนือศูนย์ทั้งช่วง
>   ถ้าคร่อมศูนย์ให้รายงานว่า "ไม่มีหลักฐานว่าดีกว่า"
> - Precision@100 และผลรายseed รายงานเป็นข้อมูลประกอบ ไม่ตั้งตัวเลขขั้นต่ำ
> - sparse positive recall และ sparse FP รายงานตามจริงเป็นข้อจำกัด
> - ไม่ใช้เกณฑ์ของ Small (FP ต่ำกว่า 57, อย่างน้อย 12 hits) ตัดสิน Large
>
> **ยังไม่ต้องรัน test ใหม่ของ Large** รอข้อ 1–2 เสร็จและทีมตกลงเกณฑ์ก่อน
> และขอให้กำหนดช่วงวัน test กับวิธีประเมินไว้ล่วงหน้า
