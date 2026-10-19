# สรุปเปรียบเทียบ HI-Small / HI-Medium / HI-Large — 19 ตุลาคม 2026

**HI-Large + E3 67 features + RF + SMOTE 2,250 เป็นตัวเลือกนำไปพัฒนาต่อสำหรับ
งานจัดอันดับตรวจ 100 บัญชี:** ให้ AP และ Precision@100 สูงที่สุดในรอบนี้ แต่ยัง
ไม่ใช่โมเดลสุดท้าย และยังพลาด sparse positives ทั้ง 6 บัญชีใน Top 100
ควรเก็บ Large RF baseline เป็นตัวเปรียบเทียบหลัก และยืนยันด้วย Test ใหม่หลังตรึงตัวเลือก

## ขอบเขตที่เปรียบเทียบ

ผลในตารางเป็น **Validation** ของ E3 67 features และ Random Forest 300 trees,
min_samples_leaf=5, max_features=sqrt, seeds 42/43/44 ใช้ค่าเฉลี่ย prediction score
ข้ามสาม seed ก่อนคำนวณ metrics. ไม่ใช่ค่าเฉลี่ย AP ของแต่ละ seed.
Top-K ใช้ expected counts เมื่อมีคะแนนเสมอที่ขอบเขต.

ทุกชุดใช้ Option E, observation 4 วัน / embargo 1 วัน / label 1 วัน และวันเดียวกัน:
Train สังเกต Sep1–4, label Sep6; Validation สังเกต Sep3–6, label Sep8.
FX/imputation/scaling/resampling fit เฉพาะ Train. Positive คือ proxy label จาก
ข้อมูลสังเคราะห์ ไม่ใช่บัญชีม้าที่ได้รับการยืนยัน.

## 1. ขนาดข้อมูลจริงที่ใช้

| ชุดข้อมูล | ธุรกรรมดิบทั้งหมด | บัญชี Train | Positive Train | บัญชี Validation | Positive Validation |
|---|---:|---:|---:|---:|---:|
| Small | 5,078,345 | 141,366 | 45 | 82,412 | 52 |
| Medium | 31,898,238 | 562,984 | 247 | 327,935 | 203 |
| Large | 179,702,229 | 407,676 | 222 | 297,155 | 209 |

จำนวน positive ใน Train คิดเป็นประมาณ 0.0318%, 0.0439%, 0.0545% ตามลำดับ:
ทุกชุดยัง imbalance มาก. Large มีไฟล์ใหญ่ที่สุดแต่ positive Train น้อยกว่า Medium
เพราะไม่ได้รวมทั้งประวัติข้อมูลมาฝึก และประชากรในหน้าต่างเวลาที่เลือกต่างกัน.

Large มีข้อมูลตั้งแต่ August: September จึงอยู่คนละระยะของการจำลองกับ Small/Medium.
Large ยังตัด account number ที่ใช้หลายธนาคาร 16,496 หมายเลข เทียบ Medium24
(Small8 ตามการตรวจเดิม); ต้องตรวจความถูกต้องและผลกระทบของการตัดออกเพิ่มเติม.

## 2. ผล RF ทุกวิธีในรอบเปรียบเทียบ

Sparse = ธุรกรรมภายนอกเข้า+ออก <=3 รายการใน observation window.
Sparse FP คือ negative ที่ถูกจัดเข้า Top100 และมีธุรกรรมน้อย ไม่ใช่ FP รวม.

| ชุด | วิธี | AP | Positive@100 | FP รวม@100 | Sparse FP@100 |
|---|---|---:|---:|---:|---:|
| Small | Baseline (weight1) | 0.093536 | 12 | 88 | 64 |
| Small | Class weight5 | 0.096355 | 12 | 88 | 50 |
| Small | Class weight10 | 0.090537 | 11 | 89 | 54 |
| Small | Class weight50 | 0.071018 | 10 | 90 | 54 |
| Small | SMOTE2250 | 0.096537 | 12 | 88 | 57 |
| Medium | Baseline | 0.091263 | 26 | 74 | 32 |
| Medium | Positive bootstrap2250 | 0.072105 | 23 | 77 | 26 |
| Medium | SMOTE2250 | 0.111098 | 30 | 70 | 48 |
| Medium | Class weight5 | 0.087994 | 22 | 78 | 21 |
| Large | Baseline | 0.169319 | 36 | 64 | 1 |
| Large | Positive bootstrap2250 | 0.148564 | 34 | 66 | 2 |
| Large | SMOTE2250 | 0.179409 | 38 | 62 | 5 |
| Large | Class weight5 | 0.171163 | 36 | 64 | 2 |

ยังไม่มี RF + positive bootstrap ของ Small ในรอบเทียบนี้; การทดลอง bootstrap กับ LR
ที่เคยทำไม่ใช่โมเดลเดียวกัน จึงไม่ใส่ปะปนในตาราง. Positive bootstrap คือสุ่มแถวเดิมซ้ำ;
SMOTE สร้างแถวสังเคราะห์; baseline/class weight ไม่เพิ่มแถว.

Small ยังเคยทดลอง mask11 features: AP0.039662, hits11, sparseFP79;
mask+indicator: AP0.041928, hits10, sparseFP81. ทั้งสองแย่กว่า Small SMOTE เดิม
และไม่ได้ถูกใช้ใน Medium/Large.

## 3. RF + SMOTE: ความต่างที่ควรอ่านร่วมกัน

| ชุด | AP | Precision@100 | Recall@100 | Sparse positives ที่พบ@100 |
|---|---:|---:|---:|---|
| Small | 0.096537 | 12% | 23.08% | 3/3 (100%) |
| Medium | 0.111098 | 30% | 14.78% | 9/24 (37.5%) |
| Large | 0.179409 | 38% | 18.18% | 0/6 (0%) |

Small พบ sparse positives ทั้ง3 แต่ติด sparse FP57. Medium เพิ่ม positive ที่พบ
แต่ยังติด sparse FP48. Large มี sparse FP5 แต่พลาด sparse positives ทั้ง6;
การลด FP กลุ่มนี้เพียงอย่างเดียวจึงยังไม่ใช่หลักฐานว่าแก้ปัญหาได้.
กลุ่ม sparse positive มีขนาดเล็กและคนละประชากร อย่าตีความอัตราเหล่านี้เป็นข้อสรุปทั่วไป.

## 4. เมื่อกำหนดสัดส่วนตรวจประมาณ 0.1% เท่ากัน (SMOTE)

| ชุด | ตรวจ K บัญชี | พบ positive | Precision | Recall | Sparse FP |
|---|---:|---:|---:|---:|---:|
| Small | 83 | 12 | 14.46% | 23.08% | 50 |
| Medium | 328 | 41 | 12.50% | 20.20% | 110 |
| Large | 298 | 45 | 15.10% | 21.53% | 12 |

Large มี point precision สูงที่สุด แต่ไม่ได้มี recall สูงที่สุดที่สัดส่วนตรวจเท่ากัน.
Top100 และ Top0.1% ตอบคนละโจทย์: งบตรวจคงที่กับสัดส่วนภาระงานคงที่.

## 5. หลักฐานจาก bootstrap

ใช้ paired class-stratified account bootstrap500รอบภายใน dataset เดียวกัน:

| การเปรียบเทียบ | ผลต่าง AP | ช่วง95% แบบ conditional |
|---|---:|---|
| Small: CW5 ลบ SMOTE | -0.000182 | [-0.058674,+0.052573] |
| Medium: SMOTE ลบ baseline | +0.019835 | [-0.005669,+0.047788] |
| Large: SMOTE ลบ baseline | +0.010090 | [-0.009371,+0.028675] |

ทั้งสามช่วงคร่อมศูนย์: ยังไม่มีหลักฐานว่าตัวเลือกข้างซ้ายดีกว่าตัวอ้างอิงด้าน AP.
SMOTE ของ Medium/Large เพิ่ม AP ทุก seed แต่ยังไม่ผ่านเกณฑ์ขอบล่างช่วงความไม่แน่นอน >0.
Positive bootstrap ของ Medium/Large กลับลด AP และช่วงผลต่าง AP ต่ำกว่าศูนย์ทั้งช่วง.

ช่วงเหล่านี้ยึดโมเดล/คะแนนที่ฝึกเสร็จแล้ว ไม่รวมความไม่แน่นอนจากการฝึก/เลือกโมเดล
หรือความสัมพันธ์บัญชี/เวลา และไม่ได้ปรับ multiple comparisons. ไม่มี paired inference
ระหว่าง Small/Medium/Large เพราะคนละบัญชีและประชากร.
เป้า2250ทำให้ oversampling ประมาณ50x/9.1x/10.1x ตามลำดับ ไม่ใช่ class emphasis
เท่ากันข้ามชุด จึงยังแยกผลของขนาดข้อมูลออกจากปัจจัยอื่นไม่ได้.

## 6. แนวทางต่อไปตามลำดับ

1. **ใช้ Large RF+SMOTE เป็นตัวเลือกหลักสำหรับพัฒนาต่อ และ Large baseline เป็นคู่เทียบ.**
   Point gain คือ AP+.010090 และพบเพิ่ม2บัญชีในTop100 แต่ sparseFPเพิ่ม1→5;
   ยังไม่ประกาศ final winner และไม่แทนผลหลักที่เคยรายงาน.
2. **ตรวจข้อผิดพลาดและข้อมูลก่อนเพิ่มวิธีใหม่.** ตรวจ6 sparse positives ที่พลาด,
   อันดับ/feature/seed stability, Top100 false positives และ audit16,496 ambiguous
   account numbers รวมถึง label/typology ตัวอย่างของ Large.
3. **กำหนดเกณฑ์สำหรับ Large ล่วงหน้า.** ยึดเป้าหมาย AP/PrecisionหรือHits@100 พร้อม
   sparse-positive recall และ sparseFP ไม่ใช้เกณฑ์57FP/12hitsของSmall.
   หากต้องการทดสอบผลของข้อมูลมากขึ้นหรือ resampling ratio ให้แยกเป็นการทดลองควบคุม
   โดยประเมินบน held-out population เดียวกัน และกำหนดวิธีก่อนดูผล.
4. **ตรึงตัวเลือกและจัด Test ใหม่ของ Large ที่ไม่เคยใช้เลือกโมเดล.** กำหนดเวลาตามลำดับ,
   embargo/label horizon และการใช้ Train/Validation ล่วงหน้า แล้วประเมินครั้งเดียว
   หลังตรวจ gate และแก้ปัญหาที่จำเป็น. หากใช้ Test เลือกผู้ชนะระหว่างหลายโมเดล
   ชุดนั้นต้องถือเป็น selection set และต้องมี final holdout อีกชุด.
5. **รายงานผลเดิมกับผลเสริมให้ชัด.** Small Test ที่ประเมินแล้ว AP~0.052,
   พบ8/41ในTop100ยังเป็นผลเดิม; ตารางนี้เป็น Validation จึงห้ามเทียบตรงกับค่าTestนั้น.
   ไม่ย้อนปรับแล้ว rerun Small Test.

แหล่งข้อมูล: `reports/rf_sparse_balance.md`, `reports/rf_sparse_features.md`,
`reports/hi_medium_experiment.md`, `reports/hi_large_experiment.md` และ saved CSVs
ใน run ที่บันทึกในรายงานเหล่านั้น. การสรุปรอบนี้ไม่มีการฝึกหรือประเมิน Test ใหม่.
