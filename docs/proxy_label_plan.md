# แผนสร้าง Proxy Labels — ระบบจัดลำดับการตรวจสอบบัญชีที่เสี่ยงต่อการฟอกเงิน (AML Investigation Prioritization System)

เอกสารนี้อธิบายขั้นตอนสร้าง `proxy_intermediary_label` สำหรับจัดอันดับบัญชีที่มีบทบาทคล้ายตัวกลางในเส้นทางฟอกเงินจำลอง โดยยึดกติกาที่เลือกแล้วใน [Labeling Protocol](labeling_protocol.md) และแผนดำเนินงานใน [PLAN.md](../PLAN.md)

Proxy-positive ไม่ได้หมายถึงบัญชีม้าที่ได้รับการยืนยัน และ label 0 ไม่ได้ยืนยันว่าบัญชีปกติ ระบบนี้มีไว้สนับสนุนการจัดลำดับการตรวจสอบโดยคน

## 1. เป้าหมายและข้อมูลต้นทาง

หน่วยวิเคราะห์คือ **บัญชี** ส่วนข้อมูลต้นทางเป็นธุรกรรม:

- `data/raw/HI-Small_Trans.csv`: ธุรกรรมทั้งหมด ใช้ตรวจข้อมูลขาเข้า/ขาออกและช่วงเวลาที่สังเกตได้
- `data/raw/HI-Small_Patterns.txt`: laundering attempts ที่ระบุ typology และธุรกรรมในแต่ละ attempt ใช้เป็นหลักฐานสำหรับสร้าง positive labels
- `*_accounts.csv`: metadata ของบัญชี ใช้ประกอบการตรวจสอบ ไม่ใช้ชื่อหรือรหัสบัญชีเป็น predictive features

หลักการคือ **แยกบทบาทตัวกลางออกจากการมีส่วนร่วมในธุรกรรมฟอกเงิน** บัญชีที่เกี่ยวข้องกับ attempt ไม่จำเป็นต้องเป็น positive ทุกบัญชี

## 2. กติกา Positive — Option B

ทีมเลือก Option B เป็นนิยามหลักแล้วตาม `docs/labeling_protocol.md` ไม่เปลี่ยนกติกาตามผลคะแนนโมเดล

| Typology | บทบาทที่เข้าเกณฑ์ |
|---|---|
| STACK | บัญชีกลางของสายโอนที่รับเงินก่อนส่งต่อ |
| CYCLE | บัญชีที่ไม่ใช่ต้นทางของวง และรับเงินก่อนส่งต่อ |
| GATHER-SCATTER | บัญชีที่รวบรวมเงินแล้วกระจายต่อ |
| SCATTER-GATHER | บัญชีระหว่างต้นทางกับปลายทางที่รับเงินก่อนส่งต่อ |
| FAN-OUT | ผู้รับปลายทางของการกระจายต้องมีหลักฐานส่งเงินต่อใน attempt เดิมหรืออีก attempt; ต้นทางไม่เข้าเกณฑ์จากบทบาทต้นทางเพียงอย่างเดียว |
| FAN-IN | บัญชีที่รวบรวมเงินต้องมีหลักฐานส่งต่อภายหลัง; การเป็นปลายทางรับเงินอย่างเดียวไม่พอ |
| BIPARTITE | ไม่สร้าง positive โดยตรง เนื่องจากบทบาทตัวกลางไม่ชัดเจน |
| RANDOM | ไม่สร้าง positive โดยตรง เนื่องจากโครงสร้างไม่ให้หลักฐานตัวกลางที่ชัดเจน |

ต้องตรวจลำดับเวลาอย่างเคร่งครัด: เงินเข้าต้องเกิด **ก่อน** เงินออก ไม่ใช่เวลาเดียวกัน สำหรับ FAN-IN/FAN-OUT ให้ตรวจหลักฐานข้าม attempts ตามกติกาใน labeling protocol

**การรวมหลักฐานข้าม attempts:** บัญชีเป็น positive เมื่อเข้าเกณฑ์อย่างน้อยหนึ่ง attempt บทบาทที่ไม่ใช่ตัวกลางในอีก attempt ไม่ลบหลักฐาน positive ที่มีอยู่ บัญชีใน BIPARTITE/RANDOM ยังเป็น positive ได้หากเข้าเกณฑ์จาก attempt อื่น

## 3. กติกา Negative/Unknown และ Unlabeled

บัญชีได้รับ `proxy_intermediary_label = 0` เมื่อครบทั้งสองเงื่อนไข:

1. ไม่ปรากฏใน laundering attempt ใดของไฟล์ patterns ที่ใช้เป็นแหล่ง ground truth
2. มีธุรกรรมขาเข้าอย่างน้อยหนึ่งรายการ และขาออกอย่างน้อยหนึ่งรายการภายใน observation window ของ snapshot นั้น (ไม่ใช้ข้อมูลก่อน observation start หรือหลัง observation end)

เรียกกลุ่มนี้ว่า **negative/unknown** เพราะการไม่พบใน patterns ไม่ใช่หลักฐานยืนยันความปกติ เงื่อนไขการเห็นข้อมูลทั้งสองทิศทางช่วยลด shortcut ที่โมเดลอาจเรียนรู้ว่า “มีทั้งขาเข้าและขาออก = positive”

| สถานะ | Numeric label | การใช้ |
|---|---|---|
| Positive | 1 | มีหลักฐานเข้าเกณฑ์ Option B |
| Negative/unknown | 0 | เข้าเกณฑ์กลุ่มเปรียบเทียบ แต่ไม่ใช่ confirmed negative |
| Laundering non-intermediary | ว่าง | เกี่ยวข้องกับ attempt แต่ไม่เข้าเกณฑ์ตัวกลาง; ไม่นำไปบังคับเป็น 0 |
| Insufficient observability | ว่าง | ไม่มีข้อมูลขาเข้า/ขาออกครบ; ไม่นำไปฝึกแบบ supervised |

สำหรับโมเดล ต้องกำหนดความเพียงพอของข้อมูลจาก observation window ของแต่ละ snapshot ห้ามใช้ธุรกรรมอนาคตมาทำให้บัญชีมีสิทธิ์เข้ากลุ่มเปรียบเทียบย้อนหลัง

## 4. ขั้นตอนสร้าง Labels

1. อ่านและแยก `BEGIN/END LAUNDERING ATTEMPT` ด้วย `src/data/parse_patterns.py`
2. ตรวจ typology บัญชี ทิศทางธุรกรรม และ timestamp ของแต่ละ attempt
3. ใช้ Option B ระบุบัญชีตัวกลาง พร้อมเก็บหลักฐานที่ทำให้เข้าเกณฑ์
4. รวม positive evidence ระดับบัญชีด้วยกติกา “อย่างน้อยหนึ่ง attempt เข้าเกณฑ์”
5. ใช้ธุรกรรมทั้งหมดตรวจ observability แล้วแยก negative/unknown กับกลุ่ม unlabeled
6. บันทึก label table และ qualification events ที่มีเวลา `qualified_at` สำหรับสร้าง labels ตาม future horizon
7. ตรวจคุณภาพข้อมูลและให้คนตรวจความสมเหตุสมผลของบทบาท

ตัวสร้าง labels หลักคือ `src/labels/build_proxy.py` ส่วน metadata เช่น attempt ID, qualifying typologies และจำนวน attempts ที่เข้าเกณฑ์ เก็บไว้เพื่อ audit เท่านั้น

## 5. สถานะที่เอกสารรายงานไว้

ตาม [Proxy Label Summary](../reports/proxy_label_summary.md) และ [EDA Decision Memo](../reports/eda_decisions.md) มีการสร้าง full-period labels รอบแรกแล้ว:

| กลุ่ม | จำนวนบัญชี |
|---|---:|
| Positive | 735 |
| Negative/unknown | 164,923 |
| Insufficient observability | 346,987 |
| Laundering non-intermediary | 2,435 |
| รวม | 515,080 |

Positive prevalence ในกลุ่มที่มี numeric label เท่ากับ **0.4437%** ผลลัพธ์อยู่ที่ `data/processed/HI-Small_proxy_labels.csv` ซึ่งเป็นไฟล์ gitignored

อัปเดต 2026-10-06: สร้างใหม่โดยไม่นับการโอนเข้าบัญชีตัวเองเป็นเงินเข้า-ออก (`docs/labeling_protocol.md` §3.1 ข้อ 3) ทำให้ negative/unknown ลดจาก 399,454 เป็น 164,923 ส่วน positive 735 บัญชีเป็นชุดเดิม รายละเอียดอยู่ใน `reports/eda_decisions.md` หัวข้อ "Found after EDA"

ตัวเลขเหล่านี้อ้างจากรายงานที่มีอยู่ ไม่ใช่ผลรันใหม่จากการจัดทำเอกสารนี้ ตารางเต็มช่วงข้อมูลใช้สำหรับ EDA/audit และไม่ควรนำไปใช้เป็น modeling labels โดยตรง

## 6. Human Audit — เสร็จแล้ว

ชุดตรวจ 40 attempts (typology ละ 5 attempts ครบทั้งแปด typologies):

- Checklist: `reports/human_audit_sample.csv`
- กราฟ: `reports/figures/human_audit/`
- วิธีตรวจ: [Human Audit Instructions](../reports/human_audit_instructions.md)

ผู้ตรวจต้องตรวจทิศทางเงิน บทบาทตัวกลาง และลำดับเวลา กรอก agreement/disagreement พร้อมเหตุผล การแก้ไข ชื่อผู้ตรวจ และวันที่ สำหรับ FAN-IN/FAN-OUT อาจต้องเปิดหลักฐานจาก attempt อื่น เพราะกราฟเดียวอาจไม่แสดงเส้นทางส่งต่อทั้งหมด

**ผลการตรวจ:** ผู้ตรวจ Phakpoom ตรวจครบทั้ง 40 attempts ระหว่างวันที่ 27–28 ก.ย. 2026 ผลคือเห็นด้วย 40 ไม่เห็นด้วย 0 และไม่มีการแก้ไข label บันทึกที่ลงนามแล้วอยู่ใน `reports/human_audit_sample.csv` และ dataset gate ข้อ 10 ของ HI-Small เปลี่ยนเป็น complete แล้ว ข้อจำกัดคือผู้ตรวจเป็นสมาชิกทีม ไม่ใช่ผู้ตรวจอิสระ และ LI-Small ไม่ได้อยู่ในชุดตรวจนี้

หากพบข้อผิดพลาดเชิงความหมาย ให้บันทึกและ version การแก้ไข พร้อมสร้าง labels ใหม่ ไม่ปรับนิยามเพื่อให้โมเดลได้คะแนนดีขึ้น

## 7. Labels สำหรับการฝึกและประเมินโมเดล

แยกการใช้งานสองแบบ:

- **Full-period labels:** ใช้สรุปประชากร ตรวจ typology และทำ EDA/audit
- **Snapshot labels:** ใช้ฝึกและประเมิน โดยกำหนด positive จาก `qualified_at` ที่อยู่ใน future label horizon ของ snapshot นั้น

แผน baseline ใน [Leakage Controls](leakage_controls.md) ใช้ observation 4 วัน, embargo 1 วัน และ future label horizon 1 วัน:

| Split | Observation window (2022) | Embargo | Label horizon |
|---|---|---|---|
| Train | 1–4 ก.ย. | 5 ก.ย. | 6 ก.ย. |
| Validation | 3–6 ก.ย. | 7 ก.ย. | 8 ก.ย. |
| Test | 5–8 ก.ย. | 9 ก.ย. | 10 ก.ย. |

ก่อนสร้างชุด modeling ต้องตรวจสัญญาให้ชัดเจนว่า `qualified_at` คือเวลาที่หลักฐานตามกติกาครบ ไม่ใช้เวลาจากหลักฐานที่เกิดภายหลังย้อนกลับไปให้ positive ก่อนเวลา และต้องตรวจ observability ของบัญชีที่ cutoff

Features และ network edges ต้องมาจาก observation window เท่านั้น โดยมี timestamp ไม่เกิน observation end ส่วนข้อมูลหลัง cutoff ใช้เป็น outcome evidence ได้ตาม horizon ที่กำหนด แต่ห้ามกลับเข้า feature pipeline

EDA พบว่า background activity ลดลงผิดปกติหลัง 10 ก.ย. 2022 จึงตัดช่วง 11–18 ก.ย. ออกจากการประเมินโมเดล เลือกโมเดลและ operating K ด้วย validation แล้วประเมิน frozen test หลังตัดสินใจครบเพียงครั้งเดียว

## 8. ป้องกัน Leakage และ Circularity

ห้ามใช้ข้อมูลต่อไปนี้เป็น predictive features:

- `Is Laundering` และค่าที่แปลงจากมัน
- Attempt ID, typology, membership, role และ `qualified_at`
- `proxy_intermediary_label`, `label_status`, `qualifying_attempt_count`, `qualifying_typologies`
- รหัสหรือชื่อบัญชี/entity ซึ่งใช้เป็น join keys ได้เท่านั้น
- ธุรกรรมหรือ graph statistics ที่ใช้ข้อมูลหลัง observation end

Temporal sequencing และ transaction counts อาจทับซ้อนกับกติกา label/eligibility จึงต้องบันทึก feature lineage และทดสอบด้วย **E5** โดยตัด features ที่ใกล้กติกาสร้าง label ออก

ยังไม่ใช้ Option C เป็นนิยามหลัก เพราะ threshold ของ pass-through ratio และเวลาส่งต่อทับซ้อนกับ behavioral features ที่ตั้งใจใช้ทำนาย

## 9. การตรวจคุณภาพและ Robustness

- ตรวจว่าบัญชีไม่ซ้ำ และ numeric labels มีเพียง 0/1; excluded rows ต้องไม่มี numeric label
- ตรวจ positive evidence กับ typology และลำดับเวลาจริง รวมถึงหลักฐานข้าม attempts
- ตรวจ negative/unknown eligibility และให้ label classes ไม่ทับซ้อนกัน
- ตรวจว่า snapshot labels อยู่ใน horizon ที่กำหนด และ features ไม่เกิน cutoff
- ใช้ **E6: Option A** เป็น alternative definition โดยคงกติกา negative/unknown เดิม เพื่อแยกผลของการเปลี่ยนนิยาม positive
- ใช้ E5 และ label-shuffle test ตรวจความเสี่ยง circularity/leakage ประกอบการตรวจ lineage; ผลทดสอบใดผลหนึ่งไม่ใช่หลักฐานยืนยันว่าไม่มี leakage ทั้งหมด
- เปรียบเทียบกับ LI-Small เมื่อทรัพยากรเอื้อ โดยรายงานประชากรและ prevalence ของแต่ละการประเมิน
- Downsampling หรือ class weighting ใช้เฉพาะ training; validation/test ต้องรักษา prevalence ของประชากรประเมิน

## 10. ลำดับงานถัดไป

1. ~~ให้ทีมตรวจและลงนาม human audit~~ — เสร็จแล้ว (40/40 attempts, ดูหัวข้อ 6)
2. ยืนยันและบันทึก semantics ของ `qualified_at` รวมถึงกติกาหลักฐานข้าม attempts
3. สร้าง snapshot labels สำหรับ train/validation/test ตาม `configs/data.yml`
4. ตรวจจำนวน positives, negative/unknown, exclusions และ prevalence แยกแต่ละ snapshot
5. ตรวจ temporal boundaries และ feature lineage ก่อนเชื่อมกับ feature pipeline
6. รัน baselines และการทดลอง E5/E6 เมื่อ labels และ features พร้อม

**ผลลัพธ์ที่ต้องได้:** labels ที่มีหลักฐานตรวจย้อนกลับได้ แยก EDA ออกจาก modeling ชัดเจน มี human audit และไม่ใช้ข้อมูลอนาคตเป็น predictive inputs
