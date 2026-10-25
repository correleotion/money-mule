# HI-Large pass criteria and work split (DRAFT, 2026-10-19)

**Status: draft written by the assistant. Not yet agreed by the team or the
advisor. Do not treat as decided.** Fill in the sign-off table at the end before
any Large test evaluation.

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
   *Source: our own design. "Material" is not yet defined; the team must set it.*
3. Test dates are fixed and written down before any result is seen.
   *Source: general practice, see references.*

### Gate 1 status (2026-10-25)

| Item | Status | Evidence |
|---|---|---|
| 1. Human audit | ☑ Done | Romnalin reviewed all 40 attempts on 2026-10-25: 40 agreements, 0 disagreements, 0 corrections. `reports/hi_large_human_audit_sample.csv`; summary and observations in `reports/dataset_gate.md` (HI-Large section). |
| 2. Ambiguous account numbers | ◐ Partly | Checked for the August windows only (`reports/hi_large_august_validation.md` Section 3): 10,876 train / 856 validation eligible rows excluded, 0 positives lost on those label days. Must be repeated for the chosen test window; "material" is still undefined. |
| 3. Test dates fixed | ☐ Not yet | `reports/hi_large_calendar_protocol.md` reserves observation Oct 30 - Nov 2 / label Nov 4 as a test, but the team has not chosen between that design and the September design in `reports/hi_large_experiment.md`. |

Gate 1 is therefore not complete; do not evaluate the Large test.

## 2. Gate 2: model result on the new Large test (frozen model, scored once)

Frozen model: Large RF + SMOTE 2,250 (E3, 67 features). Large RF baseline is the
comparison arm.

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

Progress (2026-10-25): item 2 is done (pack built in the August run,
`hi_large_review_pack.zip`, and reviewed, see Gate 1 status). Item 3 is done for
the August validation only (`reports/hi_large_august_validation.md` Section 1).
Item 1 is partly done for August: the six missed sparse positives from the
September run were not reproduced there because the window differs; their exact
review is still pending.

**Not yet:** do not run the Large test until Gate 1 is complete and Section 5 is
signed.

## 5. Sign-off (fill in before scoring the Large test)

| Item | Value |
|---|---|
| Criteria agreed by | |
| Date | |
| Large test dates | |
| "Material" label loss threshold (Gate 1, item 2) | |
| Advisor consulted | |

## 6. Message sent to the friend (draft)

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
