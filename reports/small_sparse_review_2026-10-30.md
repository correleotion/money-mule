# วิเคราะห์ sparse false positives และแนวทางแก้ — 30 ตุลาคม 2026

**ข้อสรุป:** โมเดลให้น้ำหนักกับรูปแบบ “ACH + เงินเข้าไม่นาน + คู่ค้าใหม่” ซึ่งพบทั้งใน
false positives และ sparse positives จริงในชุด proxy labels นี้ ส่วน gap features
ดันคะแนน 3 false positives มากกว่ากลุ่ม positive ที่เทียบอย่างชัดเจน นี่เป็นจุดที่ควร
แยกทดลองแก้ ไม่ใช่เหตุให้ตัด sparse accounts ออกหรือแก้ลำดับด้วยคำตอบ label

การวิเคราะห์นี้เป็น post-hoc diagnosis ของ **local HI-Small validation** เท่านั้น
refit โมเดลเดิมเพื่ออธิบาย ไม่ได้ลอง candidate แก้ปัญหาใหม่ ไม่เปลี่ยนโมเดลหลัก
ไม่เปิดข้อมูล Test และไม่ score Test ซ้ำ

## 1. ตรวจให้แน่ใจก่อนว่ากำลังอธิบายคะแนนชุดเดียวกัน

ใช้ E3 Random Forest 300 trees / min_samples_leaf5 / max_features sqrt,
SMOTE2,250, seeds42/43/44 ตาม config เดิม ทั้ง features และ labels แยกกัน
IDs ใช้ join เท่านั้น ไม่เข้าโมเดล

- Raw CSV train/validation เมื่อ fit preprocessing เฉพาะ train ให้ค่าเท่ากับ NPZ เดิม
  คลาดเคลื่อนสูงสุดประมาณ1.4e-14 ไม่มี cell ต่างเกิน1e-10
- Refitทั้ง3seeds แล้วเฉลี่ยคะแนนครบ82,412บัญชี ต่างจากคะแนนที่หน้าเว็บใช้สูงสุด
  **1.67e-16** จึงอธิบาย ensemble ตัวที่ใช้อยู่ได้ ไม่ใช่ SHAP ของคนละรอบ
- ตรวจ additivity ทุก case/seed: SHAP base + contributions เท่ากับ prediction
  และค่าเฉลี่ย SHAP + base0.015672 เท่ากับคะแนน ensemble ของทุก case
- Train141,366บัญชี/45positives มี sparse7positives/12,873negatives
  Validation82,412/52positives มี sparse3positives/1,657negatives

**ต้องแยกจากรายงานเดิม:** local queue นี้ AP0.097295, hits@10012,
sparseFP@100**56**, totalFP88 ขณะที่ controlled experiments เดิมใช้ baseline
AP0.096537/sparseFP57 ไฟล์ train/validation ในเครื่องมี MD5 ไม่ตรงชุดอ้างอิงของทีม
แต่ CSV/NPZ ภายใน local run สอดคล้องกัน การวิเคราะห์นี้ไม่ได้พิสูจน์ว่า checksum
เป็นสาเหตุทั้งหมดของความต่างคะแนน และไม่ได้แปลว่าผลเดิมผิด

ห้ามนำ candidate ของไฟล์ชุดหนึ่งไปเทียบ baseline ของอีกชุด ก่อนทดลองรอบใหม่ให้เลือก
reference bundle ที่มี hashes ตรงกัน หรือประกาศ local run เป็น supplementary run แยก
ดู [MD5 reference](small_md5_check.md) และ [metadata ของรอบนี้](small_sparse_review_2026-10-30/metadata.json)

## 2. สิ่งที่เห็นใน 3 FP และ sparse positives ทั้งหมด

Sparse หมายถึง external incoming+outgoing transactions <=3 ในช่วงสังเกต
3–6กันยายน2022; label อ้างถึง horizon8กันยายน2022 ไม่มีธุรกรรมหลัง cutoff
เข้ามาเป็น features ในการตรวจนี้

| Account | Proxy label | Rank | Score | จำนวนธุรกรรม | ACH share | คู่ค้าใหม่ | เคยมีเงินเข้าก่อนเงินออกใน window |
|---|---:|---:|---:|---:|---:|---:|---|
| 805D13150 | 0 | 1 | .6798 | 3 | 1.00 | 1.00 | ไม่มี |
| 809EC36F0 | 0 | 2 | .5767 | 2 | 1.00 | 1.00 | ไม่มี |
| 80FDBF100 | 0 | 3 | .5288 | 2 | 1.00 | 1.00 | ไม่มี |
| 8027EC510 | 1 | 6 | .5121 | 2 | 1.00 | 1.00 | ไม่มี |
| 811BD8570 | 1 | 18 | .3570 | 2 | 1.00 | 1.00 | ไม่มี |
| 801DAF060 | 1 | 36 | .3000 | 3 | 1.00 | 1.00 | ไม่มี |
| 812A09D40 (active control) | 1 | 4 | .5236 | 22 | .818 | .50 | มี |

ทั้ง6บัญชี sparse ส่งเงินออกก่อนแล้วเงินจึงเข้าภายหลังใน window นี้ มี
`pass_through_ratio=0`, `forwarded_within_24h=0`, holding time เป็นmissingเหมือนกัน
เงินเข้าล่าสุดก่อน cutoffประมาณ6–12ชั่วโมง ทั้งนี้ไม่ได้เหมือนกันครบทั้ง67features
และไม่ได้พิสูจน์ว่าแยกไม่ได้ในหลักการ

กลุ่มที่กำหนดภายหลังจากลักษณะร่วมเหล่านี้ (sparse, ACH1, new-counterparty1,
pass-through0, inboundrecency<=12h) มี27บัญชี/3positivesใน validation นี้
เป็นตัวอย่างว่าลักษณะดังกล่าวยังมีทั้งสอง label ไม่ใช่กฎที่ผ่านการยืนยันหรือเสนอให้
นำไปใช้กรองคิว ตัวเลขนี้มาจาก post-hoc selection และ sample เล็กมาก

**ความหมายต่อโจทย์:** เรากำลังจัดลำดับความเสี่ยงของเหตุการณ์ในอนาคต ไม่ใช่จำแนก
เฉพาะการส่งต่อที่เกิดขึ้นแล้ว ถ้าบังคับว่าต้องเห็น in→out ภายใน window ก่อนจึงได้
คะแนนสูง จะทำให้ sparse positives ทั้ง3ถูกเสียเปรียบด้วย

## 3. SHAP ที่ตรงกับ ensemble ปัจจุบัน

| Account | ACH contribution | Recent inbound | New counterparties | ผลรวม 3 gap contributions |
|---|---:|---:|---:|---:|
| 805D13150 (FP) | +.1053 | +.0883 | +.0593 | **+.0527** |
| 809EC36F0 (FP) | +.0798 | +.0759 | +.0520 | **+.1503** |
| 80FDBF100 (FP) | +.0878 | +.0858 | +.0592 | **+.0955** |
| 8027EC510 (TP) | +.0778 | +.0836 | +.0510 | +.0296 |
| 811BD8570 (TP) | +.0627 | +.0638 | +.0384 | +.0227 |
| 801DAF060 (TP) | +.0748 | +.0528 | +.0267 | -.0060 |
| 812A09D40 (active TP) | +.1720 | +.0573 | +.0013 | +.0141 |

![Gap SHAP comparison](figures/small_sparse_gap_shap_2026-10-30.png)

Gap คือ mean/median/minimum inter-arrival; เมื่อมี2ธุรกรรมทั้งหมดสามค่าอาศัย
gapเดียวกัน ระยะห่างของ FPสองบัญชีที่มี2ธุรกรรมประมาณ76.6–77.2ชั่วโมง แต่ของ
sparseTPสองบัญชีที่มี2ธุรกรรมประมาณ31.6–36.1ชั่วโมง นี่เป็นคำอธิบายที่ชี้เป้า
hypothesisเรื่องความเชื่อมั่นจากข้อมูลน้อย ไม่ใช่หลักฐานว่า long gap ทำให้เกิด FP
เสมอไปหรือว่าการลบ gap จะทำให้โมเดลดีขึ้น

SHAP อธิบายสิ่งที่โมเดลใช้ ไม่ได้พิสูจน์เหตุเชิงสาเหตุ
([SHAP documentation](https://shap.readthedocs.io/en/latest/example_notebooks/overviews/Be%20careful%20when%20interpreting%20predictive%20models%20in%20search%20of%20causal%20insights.html))
ค่าที่แสดงเป็น model-score units ไม่ใช่ percentage ของโอกาสเป็นบัญชีม้า

## 4. เหตุใดวิธีที่ลองมาแล้วยังไม่แก้ปัญหา

| วิธีที่มีผลทดลองแล้ว (reference run เดิม) | ผล | ข้อสรุปที่รองรับ |
|---|---|---|
| RF class weight5 แทน SMOTE | SparseFP57→50; hits12เท่าเดิม; totalFP88เท่าเดิม; APไม่ดีขึ้น | ย้ายองค์ประกอบ FP บางส่วน แต่ไม่ได้ลด FPทั้งหมด |
| Mask11features | SparseFP79; hits11; sparseTP2/3 | สูญเสียสัญญาณสำคัญ; ไม่ควรใช้แทนโมเดลหลัก |
| Mask+indicator | SparseFP81; hits10; sparseTP2/3 | ไม่ใช่ทางแก้ที่ได้ผลในรอบนั้น |
| เพิ่ม Entity/Bank features จาก E4a ไป E4b | incremental APไม่ชัดเจน; hitsประมาณเดิม | การมี typed KG/database ไม่ได้ทำให้คะแนนดีขึ้นเอง |

ดู [class-weight experiment](rf_sparse_balance.md), [masking experiment](rf_sparse_features.md)
และ [graph ablations](tree_ablation.md) ผลเหล่านี้ไม่ได้แยกพิสูจน์ว่า SMOTE เป็น
สาเหตุเดียว เพราะเปลี่ยนทั้งการกระจายน้ำหนัก/geometry/leaf counts และ masking
เปลี่ยนหลาย feature พร้อมกัน การคูณ7 sparse train positives ด้วย50แล้วกล่าวว่ามี
synthetic sparse rows350แถวพอดีก็ยังไม่ใช่สิ่งที่ตรวจวัดจาก sampler

## 5. แนวทางแก้ที่เสนอ เรียงจากการทดลองแคบไปการเพิ่มข้อมูลใหม่

### A. ทดลอง reliability ของ gap โดยเฉพาะ

เป็น candidate ถัดไปที่ตรงกับ SHAP และเล็กกว่า mask11features:

- คง accounts, labels, ACH/new-counterparty/recency และพารามิเตอร์ RF/SMOTE เดิม
- เปลี่ยนเฉพาะ representation ของ mean/median/minimum gap ให้สะท้อนจำนวน gap
  ที่สังเกตได้ เช่น shrinkค่าในlog-spaceเข้าหา priorของtrainตามจำนวนgap
  และแสดงจำนวน gap ประกอบ โดย fit prior/transformจากtrainเท่านั้น
- จำนวน transaction เดิมมีใน E3อยู่แล้ว ดังนั้นนี่เป็นการเปลี่ยน representation
  ของ reliability ไม่ใช่การเพิ่มหลักฐานใหม่ และอาจไม่ช่วยหรือทำให้แย่ลงได้
- ตกลงสูตรและ shrinkage strength หนึ่งค่าก่อนรัน ไม่เลือกจากผล validation นี้
  เทียบกับ reference ที่ reproduceได้ใน environmentเดียวกันทุกseed
- ห้ามตีความผล masking11columns ว่าตอบคำถามนี้แล้ว เพราะมันลบสัญญาณอื่นพร้อมกัน

นี่เป็น **ข้อเสนอทดลอง ไม่ใช่ผลที่รันสำเร็จแล้ว** หากไม่มี gain ไม่ควรไล่ปรับ strength
หลายรอบบน validation เดิมจนกว่าจะได้ผลที่ต้องการ

### B. เพิ่มหลักฐานจากคู่ค้า/เส้นทางก่อน cutoff

หาก Aไม่พอ ให้ทดสอบ contextที่ยังไม่ได้อยู่ใน6 Account graph featuresปัจจุบัน:
จำนวน sourceของผู้โอนก่อนส่งมาบัญชีเป้าหมาย, จำนวนปลายทางต่อจากผู้รับเงิน,
activityของเพื่อนบ้าน และจำนวนเส้นทาง2-hopที่เคารพลำดับเวลา

ใช้ `(bank,account)` เป็นidentity, windowของแต่ละsnapshot, train-frozen FX;
ไม่ใช้ proxy labels/Patterns/typology/Is Laundering ของคู่ค้า ไม่ใช้ transaction
หลังcutoff แม้ว่าจะอยู่ในNeo4jก็ตาม เส้นทางเป็น observed proxy ไม่ใช่หลักฐานการ
ตามรอยเงินก้อนเดียวกัน Featuresที่คล้ายกฎlabelต้องแยก ablationตามE5ด้วย

การเปลี่ยนไปGNNหรือเพิ่มNeo4jเพียงอย่างเดียวไม่ใช่ข้อเสนอหลัก: ต้องระบุว่า
featureใหม่นำข้อมูลอะไรเข้ามาที่ E3/E4a/E4bยังไม่มี แล้ววัด gainจริง

### C. เพิ่ม positiveจริงจากอดีตและออกแบบยืนยันตามเวลา

ใช้หลายsnapshotที่ **label end ของทุก training snapshot <= เวลา scoring/cutoff
ของ validation** และรายงานจำนวน unique positive accounts ไม่ใช่แค่จำนวนแถว
ซ้ำต่างsnapshot ไม่ถือว่าเป็นข้อมูลอิสระที่เพิ่มขึ้นเท่ากับจำนวนแถว

Train-2 Smallที่เคยเสนอ (observation2–5ก.ย.; label7ก.ย.) ใช้ labelหลังcutoff
validation6ก.ย. จึงไม่ควรใช้พิสูจน์การพยากรณ์ ณ cutoffเดิม ถ้าจะใช้ต้องออกแบบ
validationใหม่ที่อยู่หลัง training labelsพร้อมแล้ว และเก็บผลSmallTestเดิมตามเดิม
ห้ามถือว่า label7ก.ย.ก่อน validation label8ก.ย. แล้วเพียงพอที่จะไม่มีlook-ahead

การเพิ่มdataอาจช่วยแต่ไม่รับประกันว่าจะลด sparseFP หลักฐานจากLargeต่างcohort
และต่าง sparse thresholdจึงไม่ใช่ผลยืนยันว่าแก้Smallได้

## 6. วัดว่าแก้ดีขึ้นจริงอย่างไร

ข้อเสนอต่อไปนี้ใช้กับ **การทดลองใหม่หลังเลือก reference** ไม่ย้อนเปลี่ยนเกณฑ์ของ
รอบเดิม และยังไม่มี candidateผลใหม่ในรายงานนี้:

- ดูทั้ง AP, hits@25/50/100, totalFP, sparseFP และ sparseTP ของทุกseedและensemble
- Local referenceปัจจุบัน: hits@10012, totalFP88, sparseFP56, sparseTP3/3
- ถ้าต้องการลด **totalFP** ภายใต้งบตรวจ100 ต้องได้ hits>12; หากhitsยัง12และ
  sparseFPลดลงอย่างเดียว ถือเป็นผลบางส่วน ไม่ใช่การลด false alarmsทั้งหมด
- ป้องกันการแลกด้วย sparse positives: รายงานและพยายามรักษา3/3เดิม ไม่ตัดกลุ่มทิ้ง
  แต่จำนวน3รายไม่พอจะอ้างว่า recallกลุ่มนี้จะคงเดิมในข้อมูลใหม่
- รายงานpaired bootstrap AP difference และ per-seed gainตามกติกาเดิม พร้อมระบุ
  ว่า conditional account bootstrapไม่รวม training/selection/network/time dependence
- Validationนี้ถูกใช้หลายรอบแล้ว ผลบวกใหม่เป็น exploratory ต้องมีช่วงยืนยัน
  ที่แยกไว้ตามเวลาโดยไม่หยิบ SmallTestที่ใช้แล้วกลับมาจูนหรือ scoreซ้ำ

Calibrationอาจช่วยให้ตีความคะแนนเป็นความน่าจะเป็นได้ดีขึ้นเมื่อมีข้อมูล calibration
ที่เหมาะสม แต่ไม่ได้เพิ่มข้อมูลที่ใช้แยกกลุ่ม; monotonic mapเดียวกันรักษาลำดับเดิม
(อาจสร้างties) จึงไม่ใช่หลักฐานว่าแก้Top-K ranking
([scikit-learn calibration](https://scikit-learn.org/stable/modules/calibration))

## หลักฐานและการทำซ้ำ

[case features](small_sparse_review_2026-10-30/case_features.csv) ·
[SHAPทุกfeature](small_sparse_review_2026-10-30/case_shap.csv) ·
[คะแนนแยกseed](small_sparse_review_2026-10-30/case_seed_scores.csv) ·
[population](small_sparse_review_2026-10-30/population.csv) ·
[local metrics](small_sparse_review_2026-10-30/stored_queue_metrics.csv)

```sh
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.evaluation.small_sparse_review \
  --output-dir data/processed/small_sparse_review_repeat
```

คำสั่งrefitเฉพาะโมเดลเดิมเพื่ออธิบาย train/validation; ไม่บันทึกทับโมเดลหรือคะแนนหลัก
output directoryต้องยังไม่มี เพื่อไม่เขียนทับผลเก่า Testsใหม่3ข้อผ่าน รวม strictเวลา,
self-transfer exclusion, identity และการปฏิเสธธุรกรรมหลังcutoff; real runตรวจ
preprocessing parity, ledger counts, SHAP additivity และ score reproductionครบ
