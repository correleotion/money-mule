# HI-Large: independent August validation review (2026-10-20)

Reconciliation after team sync: this uses August windows and sparse <=4. The team
September run in reports/hi_large_experiment.md uses 209 validation positives and
sparse <=3 (six cases). The six-case audit cannot be inferred from this different
cohort. Team September results remain intact; their exact sparse audit is pending.
Patterns source matches the team after CRLF/final-newline normalization.

## ข้อสรุป

**Fact:** E3 RF + SMOTE 2,250 พบ 0/33 positives ใน Top 100 ทุก seed (42/43/44) และเมื่อเฉลี่ยคะแนน จึงยังไม่ตอบโจทย์คิวตรวจ 100 บัญชีของหน้าต่างนี้ แม้ AP จะสูงกว่า baseline แบบ point estimate; bootstrap 95% CI ของ AP difference เทียบ Rule B: [-0.000174602, 0.000612411]; ยังไม่มีหลักฐานยืนยัน AP gain เพราะช่วงคร่อมศูนย์

**ขอบเขต:** อ่าน transactions ครบ 179,702,229 แถว (2022-08-01 ถึง 2023-01-12), ไม่มี missing cells, วันที่ parse ได้ และจำนวนเงิน finite/nonnegative; byte count ตรง Kaggle listing ส่วนโมเดลใช้ train observation Aug 1–4 / label Aug 6 และ validation observation Aug 3–6 / label Aug 8 เท่านั้น ค่าถูกตั้งก่อน fit ไม่มี test scoring และไม่ปรับโมเดลหลังเห็นผล

Large รอบนี้มี train positives 34 และ validation 33; ไม่ใช่การใช้ปฏิทินทั้งหมดเพื่อเพิ่มตัวอย่างฝึก และยังไม่ใช่หลักฐานว่า Large ช่วยเมื่อเพิ่ม real positives

## 1. Baselines และ seed stability

| model | seed | pr_auc_ap | hits_at_100 | recall_at_100 |
| --- | --- | --- | --- | --- |
| rule_B | -1 | 0.000239773 | 0.0 | 0.0 |
| random | 0 | 0.000113026 | 0.01 | 0.0003030303030303 |
| E3_RF_SMOTE2250 | 42 | 0.000303588 | 0.0 | 0.0 |
| E3_RF_SMOTE2250 | 43 | 0.000359382 | 0.0 | 0.0 |
| E3_RF_SMOTE2250 | 44 | 0.000393952 | 0.0 | 0.0 |
| E3_RF_SMOTE2250_seed_mean | -1 | 0.000353420 | 0.0 | 0.0 |

Random คือค่าเฉลี่ย 200 uniform rankings, seed 0; hits@100 จึงเป็นเศษส่วน ค่าเฉลี่ยเชิงทฤษฎีของ random hits@100 = 0.008164578 บัญชี Rule B = unique counterparties แบบ (bank, account), มากขึ้นตรวจสอบก่อน ไม่มี missing rule scores ทุกตัวเทียบบน validation ชุดเดียวกัน

AP ของสาม seeds: mean 0.000352307, sample SD 0.000045595; SD ไม่ใช่ confidence interval คะแนนเฉลี่ยข้าม seeds มี AP ต่างจากค่าเฉลี่ย AP ได้

| seed_a | seed_b | spearman_rank | top100_with_ties_a | top100_with_ties_b | overlap_with_ties | jaccard_with_ties |
| --- | --- | --- | --- | --- | --- | --- |
| 42 | 43 | 0.883937 | 100 | 100 | 57 | 0.398601 |
| 42 | 44 | 0.869394 | 100 | 100 | 58 | 0.408451 |
| 43 | 44 | 0.871253 | 100 | 100 | 65 | 0.481481 |

**Analysis:** Top-100 overlap เพียง 57–65 บัญชีจาก 100 แม้ rank correlation ทั้งประชากรประมาณ 0.87–0.88 การพลาด positives ทุกตัวเกิดซ้ำทุก seed ไม่ได้หมายความว่ารายชื่อคิวคงที่ ขอบ Top 100 ไม่มี tied-boundary ambiguity ในสาม seeds นี้ Top-K metrics รองรับ ties ด้วย expected hits; rank_min/rank_max แสดงช่วงอันดับที่เสมอกัน

## 1.1 Bootstrap และ label-shuffle (ทำต่อ 2026-10-20)

500 paired, class-stratified validation-account draws, seed 42; candidate คือคะแนนเฉลี่ยสาม seeds เทียบ Rule B:

| variant | reference | metric | estimate | lower_95 | upper_95 |
| --- | --- | --- | --- | --- | --- |
| E3_RF_seed_mean | E1_ruleB | pr_auc_ap | 0.000113647 | -0.000174602 | 0.000612411 |
| E3_RF_seed_mean | E1_ruleB | hits_at_100 | 0.0 | 0.0 | 0.0 |
| E3_RF_seed_mean | E1_ruleB | recall_at_100 | 0.0 | 0.0 | 0.0 |

**Analysis:** ยังไม่มีหลักฐานยืนยัน AP gain เพราะช่วงคร่อมศูนย์ ช่วงนี้ conditional ต่อโมเดลที่ freeze และจำนวนแต่ละ class ไม่รวม training/selection uncertainty, prevalence uncertainty หรือ time/network dependence Point estimate ยังไม่มี positive ในคิว Top 100; ช่วง hits@100 ที่ [0,0] เป็นผลจาก fixed-score bootstrap ไม่ได้ยืนยันว่า recall ในอนาคตจะเท่ากับศูนย์แน่นอน

| labels | repeat | permutation_seed | model_seed | pr_auc_ap | hits_at_100 |
| --- | --- | --- | --- | --- | --- |
| actual | 0 | -1 | 42 | 0.000303588 | 0.0 |
| shuffled | 1 | 1001 | 42 | 7.2956e-05 | 0.0 |
| shuffled | 2 | 1002 | 42 | 7.9843e-05 | 0.0 |
| shuffled | 3 | 1003 | 42 | 6.5216e-05 | 0.0 |
| shuffled | 4 | 1004 | 42 | 0.000123249 | 0.0 |
| shuffled | 5 | 1005 | 42 | 7.8319e-05 | 0.0 |

สลับเฉพาะ train labels ห้าครั้งด้วย seeds 1001–1005 โดยคง RF/SMOTE seed 42 และจำนวน positives 34 เท่าเดิม; preprocessing fit บน train เท่านั้น, validation labels ไม่สลับ เทียบ actual seed 42 เพื่อให้ตรง protocol ของ Small ค่าจากห้า shuffles เป็น negative-control diagnostic ไม่ใช่ proof ว่าไม่มี leakage หรือ formal significance test

Actual seed-42 AP 0.000303588 สูงกว่า shuffle 5/5 รอบ; shuffled AP อยู่ในช่วง 0.000065216–0.000123249 จึงผ่าน sanity check นี้ แต่ยังไม่ยืนยัน gain เหนือ Rule B และไม่แก้ผล 0/33 ที่ Top 100

## 2. บัญชีที่มีกิจกรรมน้อยและเหตุผลที่ไม่ติด Top 100

**Fact:** ตัวเลขเดิม “6 sparse positives” ยังไม่ถูก reproduce; ไม่มี original IDs/นิยามเดิม รอบนี้กำหนด sparse ล่วงหน้าเป็น external observation transactions ≤4 พบ 1 จาก 33 positives และพลาดทั้งหมด ตารางต่อไปคือ **6 บัญชีที่มีกิจกรรมน้อยที่สุดในรอบใหม่** ไม่ได้อ้างว่าเป็นหกรายเดิม มีเพียงแถวที่ sparse=True ที่ผ่านนิยาม ≤4

| account_id | external_transaction_count | score | rank_min | rank_max | qualifying_typologies | sparse |
| --- | --- | --- | --- | --- | --- | --- |
| 82F84EDC0 | 2.0 | 0.00000000 | 374719.0 | 404185.0 | CYCLE | True |
| 824C0E180 | 7.0 | 0.07826592 | 8096.0 | 8096.0 | FAN-OUT | False |
| 81E256DC0 | 10.0 | 0.03831396 | 42928.0 | 42928.0 | CYCLE | False |
| 812CBC8D0 | 12.0 | 0.01042344 | 189585.0 | 189585.0 | STACK | False |
| 8030196F0 | 13.0 | 0.00121032 | 336447.0 | 336477.0 | STACK | False |
| 824BF3AF0 | 14.0 | 0.05739101 | 17052.0 | 17052.0 | FAN-OUT | False |

ขอบคะแนน Top 100 ของ seed-mean = 0.226607895; ทุกแถวมี rank_min >100 จึงมีอย่างน้อย 100 บัญชีที่คะแนนสูงกว่า สำหรับอันดับเป็นช่วง ห้ามอ่าน rank_min เป็นอันดับตายตัว

### 82F84EDC0

- Feature หลัก (ค่า raw; SHAP ต่อ model score): mean_inter_arrival=90840; shap=+0.00507673; new_counterparty_rate=1; shap=+0.00410013; median_inter_arrival=90840; shap=+0.00350329
- Feature ที่กดคะแนน: txn_per_day=0.5; shap=-0.00331361; max_txn_10min=1; shap=-0.00325349; txn_per_hour=0.0208333; shap=-0.00321896

### 824C0E180

- Feature หลัก (ค่า raw; SHAP ต่อ model score): recent_vs_earlier_window_change=1.25; shap=+0.0277997; format_share_ach=0.857143; shap=+0.0165593; inbound_max=18818.7; shap=+0.0145036
- Feature ที่กดคะแนน: inbound_std=0; shap=-0.0041045; in_out_amount_ratio=0.354238; shap=-0.00390206; net_flow=-34307.7; shap=-0.00359068

### 81E256DC0

- Feature หลัก (ค่า raw; SHAP ต่อ model score): new_counterparty_rate=0.5; shap=+0.0125334; retained_amount_share=1; shap=-0.00615106; mean_inter_arrival=33006.7; shap=+0.0059469
- Feature ที่กดคะแนน: retained_amount_share=1; shap=-0.00615106; median_inter_arrival=960; shap=-0.00418625; txn_per_day=2.5; shap=-0.00310629

### 812CBC8D0

- Feature หลัก (ค่า raw; SHAP ต่อ model score): new_counterparty_rate=0.333333; shap=+0.0059542; mean_inter_arrival=20334.5; shap=+0.00466557; counterparty_churn=0.333333; shap=+0.00276489
- Feature ที่กดคะแนน: txn_per_day=3; shap=-0.00244176; txn_per_hour=0.125; shap=-0.00195093; median_inter_arrival=480; shap=-0.00153503

### 8030196F0

- Feature หลัก (ค่า raw; SHAP ต่อ model score): mean_inter_arrival=24880; shap=+0.00484693; format_share_ach=0.384615; shap=+0.00430954; txn_per_day=3.25; shap=-0.00319794
- Feature ที่กดคะแนน: txn_per_day=3.25; shap=-0.00319794; recent_vs_earlier_window_change=0.875; shap=-0.00259226; txn_per_hour=0.135417; shap=-0.00213589

### 824BF3AF0

- Feature หลัก (ค่า raw; SHAP ต่อ model score): recent_vs_earlier_window_change=1.28571; shap=+0.0271627; inbound_max=19961.1; shap=+0.0104142; format_share_ach=0.357143; shap=+0.00958836
- Feature ที่กดคะแนน: median_inter_arrival=1380; shap=-0.00730131; outbound_max=1155.41; shap=-0.00397708; recency_inbound=92339; shap=-0.00269922

**Analysis:** SHAP แยกส่วนที่ดัน/กด model score และตรวจ additivity กับคะแนนที่บันทึกแล้ว ไม่ใช่เหตุเชิงสาเหตุหรือความน่าจะเป็น money mule ที่ calibrate แล้ว Sparse account ที่มีเพียง 2 ธุรกรรมมี score 0 และเสมอที่อันดับ 374,719–404,185; จึงไม่มีหลักฐานพอจะโยนสาเหตุทั้งหมดให้ feature เดียว ในบางบัญชี feature หลักดันคะแนนแล้ว แต่คะแนนยังต่ำกว่า Top-100 threshold

ตรวจ ledger ของทั้งหกรายอย่างอิสระ: inbound/outbound count และยอด USD ตรงกับตาราง feature ทุกตัว ดู low_activity_ledger_checks.csv ดูรายละเอียดครบทั้ง 33 positives และทุก seed ใน positive_error_analysis.csv และ positive_seed_stability.csv

**Hypothesis:** จำนวนตัวอย่างฝึกบวกน้อยและ feature/behavior ที่ต่างระหว่าง snapshots อาจจำกัดการจัดอันดับ แต่การทดลองนี้ไม่ได้แยกพิสูจน์สาเหตุ จึงไม่สรุปว่า sparse เป็นสาเหตุของทุกกรณี

## 3. การตัด 16,496 account numbers

พบซ้ำข้ามธนาคารทั้ง ownership และ transactions ตรงกัน 16,496 ตัว จาก ownership 2,126,855 แถว มี 240 ตัวอยู่ใน attempt ใด ๆ และ 63 ตัวเคย qualify Option B ตลอด 165 วัน ตัวเลข 63 ไม่ใช่จำนวน positive ที่หายจาก train/validation

| snapshot | rows | positives | ambiguous_account_numbers | excluded_eligible_rows | excluded_eligible_positives | excluded_high_flow_accounts | excluded_horizon_qualified |
| --- | --- | --- | --- | --- | --- | --- | --- |
| train | 403658 | 34 | 16496 | 10876 | 0 | 12 | 0 |
| validation | 404185 | 33 | 16496 | 856 | 0 | 8 | 0 |

**Fact:** ตัดแล้วเสีย eligible rows 10,876 ใน train และ 856 ใน validation; ไม่มี positive เสียจาก ambiguity ในสอง label days นี้ บัญชีที่ไม่เข้า eligibility ตั้งแต่แรกไม่ถูกนับเป็นแถวที่เสียเพราะ ambiguity

การตัดนี้ใช้กับแถวบัญชีเป้าหมายของโมเดล ส่วน transactions ที่เชื่อมบัญชีเหล่านี้กับบัญชีเป้าหมายที่คงไว้ยังเป็นหลักฐาน inbound/outbound และ counterparty ของบัญชีที่คงไว้

| snapshot | reason | accounts |
| --- | --- | --- |
| train | insufficient external inbound/outbound observation | 16 |
| train | kept | 34 |
| validation | insufficient external inbound/outbound observation | 11 |
| validation | kept | 33 |

**แยกอีกสาเหตุ:** Horizon-qualified accounts ที่ไม่เข้าโมเดลเพราะ observation ไม่มี external inbound และ outbound ครบ = 16 train / 11 validation; ไม่ใช่ผลจากตัด 16,496 ตัว

**มีบัญชีสำคัญหายไหม:** ยังตัดสินความสำคัญทางการตรวจสอบจริงไม่ได้ แต่มี high-flow flags 12 train / 8 validation (≥P99 ของกลุ่มที่คงไว้) ระบุรายชื่อใน excluded_high_flow_accounts.csv ยอดเหล่านี้รวมตาม account number ที่กำกวม จึงอาจรวมหลาย bank identities เป็นเพียง flag ให้ตรวจ ไม่ใช่ยอดของบัญชีธนาคารเดียวหรือหลักฐาน laundering รายชื่อ bank pairs/Entity อยู่ใน ownership_ambiguous_bank_accounts.csv และ excluded_ambiguous_accounts.csv หลักฐาน bank-specific qualifying outflows ของ 63 ตัวอยู่ใน ambiguous_positive_qualification_evidence.csv

## 4. Human audit และไฟล์ส่งต่อ

human_audit/human_audit_sample.csv: 40 attempts, 5 ต่อ typology, เลือกตาม transaction-count quantiles รวม smallest/largest เช่น Small; PNG 40 รูป, sample transaction CSV และ outflow evidence ข้าม attempt ครบ ช่อง reviewer ยังว่าง ไม่ได้ลงชื่อหรือสร้างผลตรวจแทนคน ภาพสองกรณีใหญ่ถูกเปิดตรวจ; โครงสร้างไฟล์/ลิงก์ตรวจครบทั้ง 40 ภาพ ชื่อ node ในภาพย่อเหลือ 8 ตัวท้าย ให้ตรวจ full account/bank IDs ใน CSV

validation_scores.npz อ่านด้วย allow_pickle=False: account_ids, y, rule_B, seed_42/43/44, seed_mean; CSV.gz มีข้อมูลเดียวกัน positive_shap.npz มี contributions 3×33×67 พร้อม expected values ไม่ส่ง raw ledger 17 GB, partitions, feature tables หรือ model pickles ใน ZIP

หลักฐานตรวจ: score NPZ ↔ validation feature IDs/labels ตรงกัน, คำนวณ AP/Top-K กลับจาก NPZ ตรง CSV, SHAP additivity ผ่าน, ledger checks 6 รายผ่าน; pytest: 76 passed, 1 skipped, 5 warnings in 32.72s (skip เพราะ optional full-period label CSV, warnings เรื่อง font/platform)

ข้อจำกัดการอ้างอิง Small: MD5 ใน handoff วันที่ 2026-10-16 ไม่ตรงกับ Small feature CSV บน Mac นี้ซึ่งมี mtime วันที่ 2026-10-12; ลองเทียบรูปแบบ LF/CRLF แล้วยังไม่ตรง จึงยังไม่ยืนยันความเทียบเท่ากับ artifact ชุดอ้างอิงนั้น งานนี้ไม่ได้ regenerate Small และไม่ได้ใช้ Small เป็น input ฝึกโมเดล Large; tests บางส่วนใช้ local Small เป็น fixture เท่านั้น

## ทำซ้ำ

ใช้ project .venv และ Kaggle CLI ดาวน์โหลดไฟล์ HI-Large ทั้งสามจาก dataset ref ใน docs/data_catalog.yml จากนั้นรันตามลำดับ:

```bash
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage audit
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage prepare
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage features
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.models.hi_large_experiment --stage evaluate
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.hi_large_diagnostics
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m pytest -q > data/interim/hi_large_experiment/tests_final.log
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.hi_large_review
```

prepare cache ผูกกับ snapshot config และขนาด raw file; ไม่ reuse ถ้า config เปลี่ยน ห้ามเขียนทับ audit ที่มี reviewer ลงชื่อแล้ว Raw และ interim ถูก gitignore; ผู้ใช้อนุญาตให้ติดตามเฉพาะ ZIP ผลย่อนี้ใน Git เพื่อส่งทีม

ยังไม่ทำ: human sign-off, test evaluation, การฝึกบนปฏิทิน Large ที่ยาวกว่า; ไม่มีการอ้างผ่าน Dataset Gate หรือผลใช้งานจริงจากรอบนี้
